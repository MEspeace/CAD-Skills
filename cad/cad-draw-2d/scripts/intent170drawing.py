"""Original-text to reopened AutoCAD evidence. No dependency on STEP, OCP or the writer."""
import json,re,hashlib,math
from pathlib import Path
from collections import Counter
import ezdxf
from ezdxf.entities.acad_table import read_acad_table_content
import shapely as sh
import numpy as np

TYPES={'corner':'STEP','notch':'EDGE','through':'THRU','blind':'BLIND','counterbore':'CB',
       'slot_x':'S-X','slot_y':'S-Y'}
EPS=.000008

def need(ok,code):
    if not ok:raise ValueError('INTENT170_2D_'+code)

def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def close(a,b,t=EPS):
    return bool(np.max(abs(np.subtract(a,b)))<t)

def xy(point,factor):
    need(abs(point.z)*factor<EPS,'NOT_XY')
    return np.array([point.x,point.y])*factor

def visible(doc,e):
    layer=doc.layers.get(e.dxf.layer)
    return not (layer.is_off() or layer.is_frozen() or not layer.dxf.plot or e.dxf.get('invisible',0) or
                e.dxf.layer.upper()=='DEFPOINTS')

def line(e,scale):
    if e.dxftype()=='LINE':return np.array([xy(e.dxf.start,scale),xy(e.dxf.end,scale)])
    need(e.dxftype()=='LWPOLYLINE' and not e.has_arc and not e.has_width and
         close(e.dxf.extrusion,(0,0,1)) and abs(e.dxf.elevation)<EPS,'UNEXPECTED_PATH')
    a=np.array(e.get_points('xy'))*scale
    if e.closed:a=np.vstack((a,a[0]))
    return a

def rect(w,h):
    return [(0.,0.),(w,0.),(w,h),(0.,h),(0.,0.)]

def united(paths):
    return sh.union_all([sh.LineString(arr) for arr in paths],grid_size=1.e-7)

def compare(actual,expected,reason):
    # Every actual segment must lie on the expected geometry and vice versa.
    lengths=0.
    for a in actual:
        delta=np.abs(np.diff(a,axis=0))
        need(np.all(delta.min(axis=1)<EPS) and np.all(delta.max(axis=1)>1.e-8),'BAD_SEGMENT_'+reason)
        lengths+=sh.LineString(a).length
    drawing=united(actual)
    need(abs(lengths-drawing.length)<EPS*2,'OVERPRINT_'+reason)
    need(drawing.is_empty==expected.is_empty,reason)
    if not drawing.is_empty:
        missing=expected.difference(drawing.buffer(EPS)).length
        added=drawing.difference(expected.buffer(EPS)).length
        need(missing<EPS and added<EPS and abs(drawing.length-expected.length)<.00005,
             reason+'_MISSING_%.6g_ADDED_%.6g'%(missing,added))
    return round(drawing.length,7)

def envelope(row):
    x,y,a,b,t=(row[k] for k in ('x','y','a','b','kind'))
    if t in ('corner','notch'):return x,y,x+a,y+b
    u,v=(a,b) if t=='slot_x' else (b,a) if t=='slot_y' else (b or a,b or a)
    return x-u/2,y-v/2,x+u/2,y+v/2

def side(req,k,old,scale):
    w=req['stock_mm'][k];t=req['stock_mm'][2]
    visible_lines=[rect(w,t)];hidden=[];axes={}
    for r in req['features']:
        shape=r['kind'];bounds=envelope(r)
        low,high=bounds[k],bounds[k+2]
        if shape in ('corner','notch'):
            # A discontinuity at the near edge is visible from +Y or +X.
            near=abs(bounds[3-k]-req['stock_mm'][1-k])<EPS
            for pos in (low,high):
                if EPS<pos<w-EPS:(visible_lines if near else hidden).append([(pos,0.),(pos,t)])
            continue
        depth=r['depth']
        for pos in (low,high):hidden.append([(pos,0.),(pos,depth)])
        if shape in ('blind','counterbore'):hidden.append([(low,depth),(high,depth)])
        station=r['xy'[k]]
        if shape=='counterbore':
            for pos in (station-r['a']/2,station+r['a']/2):
                hidden.append([(pos,depth),(pos,t)])
        if not old and shape in ('through','blind','counterbore'):
            axes[station]=max(axes.get(station,0.),depth if shape=='blind' else t)
    solid=united(visible_lines);dashed=united(hidden)
    if not dashed.is_empty:
        dashed=dashed.difference(solid.buffer(.003) if old else solid)
    centre=[]
    for position,h in axes.items():
        axis=np.array([[position,-1.6*scale],[position,h+1.6*scale]])
        if sh.LineString(axis).intersection(solid.union(dashed)).length>EPS:continue
        centre.append(axis)
    return solid,dashed,centre

def geometry(req,doc,f,scale,origin,old):
    L,W,T=req['stock_mm']
    board=sh.box(0,0,L,W);lines=[];rounds=[];axes=[]
    for r in req['features']:
        k=r['kind'];x,y,a,b=(r[z] for z in ('x','y','a','b'))
        left,bottom,right,top=envelope(r)
        if k in ('corner','notch'):
            board=board.difference(sh.box(left,bottom,right,top));continue
        axes.extend([np.array([[left-1.8*scale,y],[right+1.8*scale,y]])+origin[0],
                     np.array([[x,bottom-1.8*scale],[x,top+1.8*scale]])+origin[0]])
        if k.startswith('slot'):
            radius=b/2
            if k=='slot_x':
                ends=[(left+radius,y,90),(right-radius,y,270)]
                lines.extend([[(left+radius,z),(right-radius,z)] for z in (bottom,top)])
            else:
                ends=[(x,bottom+radius,180),(x,top-radius,0)]
                lines.extend([[(z,bottom+radius),(z,top-radius)] for z in (left,right)])
            rounds.extend([(xx,yy,radius,angle,r['id']) for xx,yy,angle in ends])
        else:
            for d in (a,b):
                if d is not None:rounds.append((x,y,d/2,None,r['id']))
    need(board.geom_type=='Polygon' and board.is_valid,'BOUNDARY')
    lines.append(board.exterior.coords)
    paths={name:[] for name in ('V01','V02','V02-HID','V03','V03-HID')}
    drawn_axes=[];observations=[]
    for e in doc.modelspace():
        raw=e.dxf;layer=raw.layer
        if layer in ('center','short_axis'):
            need(e.dxftype()=='LINE' and raw.color==256 and raw.linetype.upper()=='BYLAYER','CENTRE_ENTITY')
            axis_style=doc.layers.get(layer).dxf.linetype.upper()
            need((layer=='short_axis' and axis_style=='CONTINUOUS' and req['profile']=='CN-M') or
                 (layer=='center' and axis_style in ('CENTER','CN_CENTER')),'CENTRE_LINETYPE')
            drawn_axes.append(line(e,f));continue
        if not layer.startswith('V'):continue
        need(layer in paths and raw.color==256 and raw.linetype.upper()=='BYLAYER','LAYER_OVERRIDE')
        expected='SHORT-HIDDEN' if layer.endswith('HID') else 'CONTINUOUS'
        need(doc.layers.get(layer).dxf.linetype.upper()==expected,'LINETYPE')
        o=origin[int(layer[2])-1]
        if e.dxftype() in ('ARC','CIRCLE'):
            need(layer=='V01' and close(raw.extrusion,(0,0,1)) and raw.radius>0 and abs(raw.thickness)<EPS,'ARC_DIRECTION')
            pt=xy(raw.center,f)-o;dia=2*raw.radius*f
            angle=raw.start_angle%360 if e.dxftype()=='ARC' else None
            if angle is not None:
                need(abs((raw.end_angle-angle)%360-180)<.00001,'HALF_ARC')
            choices=[i for i,(x,y,rad,d,name) in enumerate(rounds) if close(pt,[x,y]) and abs(2*rad-dia)<EPS and
                     ((angle is None and d is None) or
                      (d is not None and angle is not None and abs(math.remainder(angle-d,360))<1.e-5))]
            need(len(choices)==1,'ROUND_POSITION_DIAMETER_OR_QUANTITY')
            name=rounds.pop(choices[0])[-1]
            observations.append(dict(id=name,entity=raw.handle,xy_mm=pt.tolist(),diameter_mm=float(dia),start_deg=angle))
        else:
            coords=line(e,f)-o
            paths[layer].append(coords[:,::-1] if layer.startswith('V03') else coords)
    need(not rounds,'MISSING_ROUNDS')
    lengths={'V01':compare(paths['V01'],united(lines),'FRONT')}
    for k in (0,1):
        v='V0'+str(k+2)
        ink,hidden,centres=side(req,k,old,scale)
        lengths[v]=compare(paths[v],ink,v+'_VISIBLE')
        lengths[v+'-HID']=compare(paths[v+'-HID'],hidden,v+'_HIDDEN')
        axes.extend([(a[:,::-1] if k else a)+origin[k+1] for a in centres])
    # Check exact axis multiplicity, including coincident centre marks on small features.
    for pts in drawn_axes:
        choices=[j for j,expected in enumerate(axes) if close(pts,expected) or close(pts[::-1],expected)]
        need(len(choices)==1,'AXES_POSITION')
        axes.pop(choices[0])
    need(not axes,'MISSING_AXES_'+str(len(axes)))
    return board,dict(rounds=observations,length_mm=lengths,axes=len(drawn_axes),
                     edge_on_axes='NOT_REQUIRED_IN_1_6_1' if old else 'CHECKED')

def quantities(req,doc,raw,f,origin,board):
    m=doc.modelspace()
    t=list(m.query('ACAD_TABLE'));need(len(t)==1,'TABLE_COUNT')
    t=t[0];rows=read_acad_table_content(t)
    table=raw.get(t.dxf.handle,{})
    need(table.get('kind')=='TABLE' and rows==table.get('rows'),'TABLE_MEASUREMENT')
    cells=[(round(e.dxf.insert.y*f,6),e.dxf.insert.x*f,e.plain_text()) for e in t.virtual_entities()
           if e.dxftype()=='MTEXT' and visible(doc,e)]
    levels=sorted(set(y for y,x,text in cells),reverse=True)
    need(len(levels)==len(rows)==len(req['features'])+2,'TABLE_ROWS')
    header=None
    for n,y in enumerate(levels):
        actual=sorted((x,text) for z,x,text in cells if y==z)
        need([v for x,v in actual]==[v for v in rows[n] if v],'TABLE_DISPLAY')
        if n==0:continue
        vals=[x for x,v in actual]
        if n==1:header=vals
        need(len(vals)==7 and close(vals,header),'TABLE_COLS')
    unit='IN' if f>1 else 'MM'
    need(rows[0]==['LOWER LEFT   /   '+unit]+['']*6 and rows[1]==['REF','TYPE','X','Y','A','B','Z'],'TABLE_DATUM')
    def read_value(value,ref):
        if ref is None:
            need(value=='-','UNSPECIFIED_FIELD');return None
        decimal=',' if req['profile']=='DE-M' else '.'
        need(re.fullmatch(r'[0-9]+(?:'+re.escape(decimal)+r'[0-9]+)?',value),'TABLE_DECIMAL')
        number=float(value.replace(',','.'))*f
        need(abs(number-ref)<=f*(.00000501 if f>1 else .0000501),'TABLE_VALUE')
        return number
    measured=[]
    for r,reference in zip(rows[2:],req['features']):
        need(r[:2]==[reference['id'],TYPES[reference['kind']]],'TABLE_FEATURE')
        measured.append(dict(id=r[0],type=r[1],xyabz_mm=[read_value(n,reference[k]) for n,k in
                          zip(r[2:],('x','y','a','b','depth'),strict=True)]))
    L,W,T=req['stock_mm']
    # Locate extension origins on true contour witnesses of the assigned side.
    expected=[]
    corners=np.array(board.exterior.coords)
    for k,length in enumerate((L,W)):
        ends=[]
        for c in (0,length):
            pts=corners[abs(corners[:,k]-c)<EPS]
            ends.append(pts[pts[:,1-k].argmin()]+origin[0])
        expected.append((k,length,np.array(ends)))
    expected.append((0,T,origin[2]+np.array([[0.,0.],[T,0.]])))
    readings=[]
    for e in m.query('DIMENSION'):
        d=e.dxf;entry=raw.get(d.handle,{})
        need((d.dimtype&7)==0 and d.text in ('<>','',None) and d.layer=='dim','OVERRIDDEN')
        need(abs(e.override().get('dimlfac',1.)-1)<1.e-10 and abs(math.sin(math.radians(2*d.angle)))<1e-8,'DIM_FACTOR')
        val=e.get_measurement()*f
        k=round(d.angle/90)%2
        ends=sorted((xy(d.defpoint2,f),xy(d.defpoint3,f)),key=lambda p:p[k])
        items=[i for i,(axis,length,points) in enumerate(expected) if axis==k and abs(length-val)<EPS and close(points,ends)]
        need(len(items)==1,'DIMENSION_VALUE_OR_WITNESS')
        expected.pop(items[0])
        need(entry.get('kind')=='DIM' and abs(float(entry['measure'])*f-val)<EPS,'MEASURE_CHANGED')
        words=[t.plain_text().strip() for t in e.virtual_entities() if t.dxftype()=='MTEXT' and visible(doc,t)]
        need(len(words)==1 and entry.get('values')==words,'DIM_BLOCK')
        decimal=',' if req['profile']=='DE-M' else '.'
        need(re.fullmatch(r'(?:[0-9]+(?:'+re.escape(decimal)+r'[0-9]+)?|'+re.escape(decimal)+r'[0-9]+)',words[0]),'DIM_DECIMAL')
        shown=float(words[0].replace(',','.'))*f
        need(abs(val-shown)<=f*(.0000501 if f>1 else .005001),'STALE_NUMBER')
        readings.append(dict(entity=d.handle,value_mm=val,display=words[0],witnesses_mm=np.asarray(ends).tolist()))
    need(not expected,'MISSING_DIMENSION')
    return measured,readings

def _labels(req,doc,raw,origin,f,s):
    labels=Counter();refs={}
    for e in doc.modelspace().query('TEXT'):
        row=raw.get(e.dxf.handle,{})
        word=e.dxf.text
        need(row.get('kind')=='TEXT' and row.get('text')==word and e.dxf.layer=='text','TEXT_MISMATCH')
        need(abs(e.dxf.rotation)<EPS,'ROTATED_TEXT')
        labels[word]+=1
        if re.fullmatch(r'F[0-9]+',word):refs[word]=xy(e.dxf.insert,f)
    need(len(refs)==len(req['features']),'INDEX_COUNT')
    for row in req['features']:
        name=row['id']
        need(labels[name]==1,'INDEX_TAG')
        mid=(refs[name]-origin)/s+np.array([1.5,1.5])
        x,y,X,Y=np.array(envelope(row))/s
        delta=[min(abs(mid[0]-x),abs(mid[0]-X)),min(abs(mid[1]-y),abs(mid[1]-Y))]
        close_centre=close(mid,[(x+X)/2,(y+Y)/2],3.)
        near_corner=min(delta)<4.5 and max(delta)<13.5
        need(near_corner or (row['kind'] in ('notch','corner') and close_centre),'INDEX_POSITION_'+name)
    unit='IN' if f>1 else 'MM'
    rev=[v for v in labels if v.startswith('REV')]
    need(len(rev)==1 and rev[0] in ('REV   1.6.1','REV   1.7.0') and labels[rev[0]]==1,'REVISION')
    ratio=(str(round(1/s))+':1') if s<1.-EPS else ('1:'+str(round(s)))
    if close(s,1.5):ratio='2:3'
    if close(s,2.5):ratio='2:5'
    title=[w for w in labels if w.startswith('SOURCE   ')]
    need(len(title)==1 and re.fullmatch('SOURCE   [0-9A-F]{12}     /     '+unit+'     /     '+ratio,title[0]),'SOURCE_AND_UNITS')
    required=['XY   FROM STOCK LOWER LEFT','THRU OR BLIND    A = DIA','BLIND    FLAT FROM FRONT',
              'CB    A = THRU    B = BORE DIA','Z  DEPTH FROM FRONT    '+unit,'S-X  S-Y   END TO END BY WIDTH',
              'ROUND AND SLOT    /   CENTRE','EDGE AND STEP    /   MIN X Y','EDGE STEP   A = X   B = Y',
              req['profile']+'    /    '+unit,req['profile']+'   /   01',req['projection'].upper()+' ANGLE   /   '+ratio,
              '01    FRONT','02    TOP','03  RIGHT','01    /    FEATURE COORDINATES','FORMAT   A3','HOLD',
              'REFERENCE GEOMETRY   /   MATERIAL AND TOLERANCES NOT SET']
    need(all(labels[w]==1 for w in required),'PROJECTION_OR_LEGEND')
    need(sum(labels.values())==26+len(refs),'UNACCOUNTED_TEXT')
    need(labels['REFERENCE ONLY    -    VERIFY PROJECT REQUIREMENTS']==1 and
         labels['PLATE   /   STUDY']==1 and labels['SHEET  01']==1,'STUDY_MARK')
    need(labels['FOR REVIEW']+labels['CHECK EDITION']==1,'APPROVAL_MARK')
    return rev[0].split()[-1],title[0].split()[1]

def observe(req,folder):
    dxf=folder/'native/readback.dxf';measure=folder/'native/measured.json'
    sha=digest(dxf);msha=digest(measure)
    doc=ezdxf.readfile(dxf)
    records=json.loads(measure.read_text(encoding='utf-8-sig'))
    raw={r['id']:r for r in records}
    entities=list(doc.modelspace())
    need(len(records)==len(raw) and set(raw)=={e.dxf.handle for e in entities
         if e.dxftype() in ('TEXT','ACAD_TABLE','DIMENSION')},'NATIVE_ENTITY_SET')
    need(all(visible(doc,e) for e in entities),'HIDDEN')
    tables=[e for e in entities if e.dxftype()=='ACAD_TABLE']
    need(len(tables)==1,'NATIVE_TABLE')
    nrows=len(read_acad_table_content(tables[0]))-2
    need(nrows==req['quantity'],'FEATURE_QUANTITY_EXPECTED_%d_OBSERVED_%d'%(req['quantity'],nrows))
    for e in entities:
        d=e.dxf
        if d.layer.startswith('V') or d.layer in ('short_axis','center'):continue
        allowed={'text':('TEXT',),'dim':('DIMENSION',),'0':('ACAD_TABLE',),
                 'outline':('LINE','LWPOLYLINE'),'fine':('LINE',)}
        need(e.dxftype() in allowed.get(d.layer,()),'EXTRA_ENTITY')
    f=25.4 if req['profile']=='US-M' else 1.
    need(doc.units==(1 if f>1 else 4),'DOCUMENT_UNITS')
    s=float(doc.header['$LTSCALE'])*f
    need(.05<=s<=100,'SCALE')
    L,W,T=req['stock_mm']
    for layer,marks in {
        'outline':[[[25,5],[415,5],[415,292],[25,292],[25,5]],[[25,269],[415,269]],
                   [[25,36],[415,36]],[[277,36],[277,269]]],
        'fine':[[[25,20],[415,20]],[[225,5],[225,36]],[[305,5],[305,36]],[[366,5],[366,36]],
                [[284,min(133,221-9*req['quantity'])],[409,min(133,221-9*req['quantity'])]]]
    }.items():
        strokes=[line(e,f)/s for e in entities if e.dxf.layer==layer]
        compare(strokes,united(marks),'SHEET_'+layer)
    frame=[[170,175],[170,77],[47,175]] if req['projection']=='first' else [[135,122],[135,219],[257,122]]
    origins=np.array(frame)*s-np.array([[L,W],[L,T],[T,W]])*.5
    rev,mark=_labels(req,doc,raw,origins[0],f,s)
    board,seen=geometry(req,doc,f,s,origins,rev=='1.6.1')
    features,dimensions=quantities(req,doc,raw,f,origins,board)
    need(sha==digest(dxf) and msha==digest(measure),'CHANGED')
    return dict(scope='ORIGINAL_TEXT_TO_REOPENED_DRAWING',revision=rev,dxf_sha256=sha,measured_sha256=msha,
                source_prefix=mark,features=features,dimensions=dimensions,geometry=seen,
                unsupported_claims=['physical void continuity','actual internal shape','production approval'])
