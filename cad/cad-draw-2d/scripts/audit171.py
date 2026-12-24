"""Read the actual native artifacts against a pre-geometry contract. No writer import."""
from pathlib import Path
from collections import Counter
import math,re,itertools
import numpy as np,ezdxf,shapely as sh
from startup171 import read,sha,require,check,canonical
from layout171 import title,bbox,locate,schedules
from derive14 import load
from intent170 import read_source
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Lin,gp_Dir,gp_Pnt
import pdf171,line171,title171,bom171,chain171,geometry171check

def xy(pt):return np.array(pt)[:2]
def close(a,b,tag,tol=1.e-5):
    require(np.shape(a)==np.shape(b) and np.max(abs(np.subtract(a,b)))<tol,tag)
def layer_style(e,layer):
    return (e.dxf.layer==layer and e.dxf.color==256 and e.dxf.linetype.upper()=='BYLAYER'
        and e.dxf.lineweight==-1 and not e.dxf.invisible and not e.dxf.hasattr('true_color'))
def expected_style(text):return 'SCRIPT171' if any(ord(c)>127 for c in text) else 'LATIN171'

def layout(s,doc,raw,reg):
    K=s['paper_factor'];m=s['preset']
    check_styles=line171.verify(doc,s['styles'],K)
    # ezdxf sees the native AutoCAD table as a proxy on 0. Use the AutoCAD
    # layer, text-style and real cell metrics for this object.
    unknown=[e.dxftype() for e in doc.modelspace() if e.dxf.layer not in s['styles']]
    require(unknown in ([],['ACAD_TABLE']),'FOREIGN_OBJECT')
    for name,font in [('SCRIPT171',reg['font']),('LATIN171',reg['caption'])]:
        require(doc.styles.get(name).dxf.font.lower()==font.lower(),'FONT_FILE '+name)
    border=list(doc.modelspace().query('*[layer=="BORDER"]'))
    require(len(border)==2,'BORDER_COUNT')
    frame,head=sorted(border,key=lambda e:e.dxftype(),reverse=True)
    require(frame.dxftype()=='LWPOLYLINE' and frame.closed and not frame.has_arc and not frame.has_width,'BORDER_CLOSED')
    l,b,r,t=bbox(s)
    close(np.array(frame.get_points('xy'))/K,[[l,b],[r,b],[r,t],[l,t]],'BINDING_OR_FRAME')
    yy=t-(16 if s['role']=='part' else 25.6)
    close(np.array([xy(head.dxf.start),xy(head.dxf.end)])/K,[[l,yy],[r,yy]],'HEADER_LINE')
    inserts=list(doc.modelspace().query('INSERT'))
    require(len(inserts)==1,'TITLE_OCCURRENCES')
    ref=inserts[0];name=s['template']['title']
    require(ref.dxf.name==name and ref.dxf.layer=='CARTOUCHE','TITLE_ROLE')
    close([*ref.dxf.insert,ref.dxf.xscale,ref.dxf.yscale,ref.dxf.zscale,ref.dxf.rotation],[0,0,0,1,1,1,0],'TITLE_INSERT')
    sheet=doc.blocks.get(name);cells,grid=title(s)
    segments=list(sheet.query('LINE'));texts=list(sheet.query('TEXT'))
    require(len(segments)==len(grid) and len(texts)==len(cells) and len(sheet)==len(segments)+2*len(cells),'TITLE_GRID_COUNT')
    for a,pts in zip(segments,grid):
        require(layer_style(a,'CARTOUCHE'),'TITLE_GRID_LAYER')
        close(np.array([xy(a.dxf.start),xy(a.dxf.end)])/K,pts,'TITLE_GRID_SEGMENT')
    for a,field in zip(texts,cells.values()):
        require(layer_style(a,'CARTOUCHE') and a.dxf.text==field['label'] and
                a.dxf.style==expected_style(field['label']),'TITLE_LABEL')
        close([*(xy(a.dxf.insert)/K),a.dxf.height/K,a.dxf.rotation],[*field['caption'],m['caption'],0.],'TITLE_LABEL_POSITION')
    native={t['id']:t for t in raw if t['kind']=='ATTRIB'}
    require(len(native)==len(ref.attribs)==len(s['title']),'TITLE_ATTRIBUTES')
    rows=[]
    for ar in ref.attribs:
        d=ar.dxf;tag=d.tag;v=native[d.handle]
        require(tag in cells and d.text==v['value'] and v['tag']==tag and v['block']==ref.dxf.handle,'TITLE_ATTRIBUTE_BINDING')
        require(layer_style(ar,'TITLES') and not (d.flags&1) and d.style==v['font']==expected_style(d.text),'TITLE_ATTRIBUTE_STYLE')
        ht=m['cjk' if d.style=='SCRIPT171' else 'latin']
        close([*(xy(d.insert)/K),d.height/K,v['height']/K,d.rotation],[*cells[tag]['value'],ht,ht,0.],'TITLE_ATTRIBUTE_SIZE')
        rows.append(dict(tag=tag,value=d.text,box=None if v['box'] is None else (np.array(v['box'])/K).tolist(),
                         cell=cells[tag]['box'],visible=v['visible']))
    verified=title171.check(s['title'],rows,*s['paper_mm'],s['margin'])
    return dict(style=check_styles,title=verified)


def dimensions(task,s,doc,raw,origins,stock,z):
    f=s['factor'];q=s['ratio'];K=s['paper_factor'];m=s['preset'];fmt=s['precision']
    L,W,T=stock;native={v['id']:v for v in raw if v['kind']=='DIM'}
    require(len(native)==len(task['spans'])+2,'DIMENSION_COUNT')
    observations=[];amounts={};d=m['first_offset'];pitch=m['pitch']
    seats={x:y for x,y in task['assembly_mm']['seats']}
    for e in doc.modelspace().query('DIMENSION'):
        a=e.dxf;obs=native.pop(a.handle);style=e.override()
        require(a.layer=='DIM' and a.dimstyle=='PROJECT_171' and (a.dimtype&7)==0 and a.text in ('<>',''),'DIM_OVERRIDE')
        require(abs(style.get('dimlfac',1.)-1)<1.e-8 and abs(style.get('dimscale',1.)-1)<1.e-8,'DIM_SCALE')
        require(len(obs['values'])==len(obs['boxes'])==1,'DIM_BLOCK')
        require(obs['precision']==fmt and obs['style']=='PROJECT_171' and
                obs['decimalMark']==(',' if task['profile']=='DE-M' else '.') and
                abs(obs['linearFactor']-1)<1.e-9,'NATIVE_PRECISION_OR_UNITS')
        # AutoCAD can elide default codes 271 and 278 on DXFOUT, particularly
        # precision 4 on inch drawings. Resolve omitted values from the reopened DWG.
        close([style.get('dimtxt')/K,style.get('dimasz')/K,style.get('dimdec',obs['precision']),style.get('dimdsep',ord(obs['decimalMark']))],
              [m['latin'],m['arrow'],fmt,ord(',' if task['profile']=='DE-M' else '.')],'DIMENSION_STYLE')
        val=obs['values'][0];ref=val.startswith('(') and val.endswith(')')
        require((style.get('dimpost') or '<>')==('(<>)' if ref else '<>'),'REFERENCE_MARKER')
        num=val[1:-1] if ref else val;mark=',' if task['profile']=='DE-M' else '.'
        require(re.fullmatch(r'\d+(?:'+re.escape(mark)+r'\d{1,'+str(fmt)+'})?',num),'DIMENSION_TEXT '+num)
        require(abs(float(num.replace(',','.'))-abs(obs['measure']))<=.5001*10**(-fmt),'DIMENSION_ROUNDING')
        close(abs(obs['measure'])*f,abs(e.get_measurement())*f,'DWG_MEASUREMENT')
        start,end,line=[xy(pt)*f for pt in [a.defpoint2,a.defpoint3,a.defpoint]]
        axis=0 if abs(a.angle)<1.e-6 else 1
        close(a.angle,axis*90,'DIM_ANGLE')
        close(abs(end[axis]-start[axis]),abs(obs['measure'])*f,'DIM_ENDPOINTS')
        x0,y0=origins[0]
        if axis==1:
            close([*start,*end,line[0]], [x0,y0,x0,y0+W,x0-d/q],'WIDTH');tag='W'
        elif abs(start[0]-origins[2,0]+z)<1.e-6 and abs(end[0]-origins[2,0])<1.e-6:
            side=origins[2,1]
            seat=0 if s['role']=='part' else task['assembly_mm']['seats'][0][1]-task['assembly_mm']['head_d']/2
            close([start[1],end[1],line[1]],[side+seat,side,side-d/q],'THICKNESS');tag='T' if s['role']=='part' else 'Z'
        else:
            x,y=start[0]-x0,end[0]-x0
            hits=[t for t in task['spans'] if max(abs(t['lo']-x),abs(t['hi']-y))<1.e-5]
            require(len(hits)==1,'CHAIN_STATIONS')
            span=hits[0];tag=span['id']
            close([start[1],end[1]],[y0+seats.get(span['lo'],0),y0+seats.get(span['hi'],0)],'CHAIN_WITNESS')
            tier=((y0-line[1])*q-d)/pitch
            close(tier,round(tier),'DIMENSION_OFFSET')
            observations.append(dict(id=tag,lo=x,hi=y,value=abs(obs['measure'])*f,tier=round(tier),
                                     role='reference' if ref else 'control'))
        require(tag not in amounts and (axis==0 and tag not in ('T','Z') or not ref),'DUPLICATE_OR_REF_DIM')
        amounts[tag]=val
    require(not native,'DXF_MISSING_DIMENSION')
    report=chain171.verify(L,task['spans'],observations)
    return dict(display=amounts,chain=report)


def first_hit(tools,x,y,z):
    ray=gp_Lin(gp_Pnt(float(x),float(y),float(z+1)),gp_Dir(0,0,-1))
    hits=[]
    for i,tool in enumerate(tools,1):
        tool.Perform(ray,0,z+2)
        require(tool.IsDone(),'RAY')
        if tool.NbPnt():hits.append((min(tool.WParameter(j) for j in range(1,tool.NbPnt()+1)),i))
    hits.sort()
    require(hits and (len(hits)==1 or abs(hits[1][0]-hits[0][0])>1e-6),'AMBIGUOUS_TIP')
    return hits[0][1]


def leaders(s,doc,step,origin,z):
    K=s['paper_factor'];f=s['factor'];q=s['ratio']
    bodies=load(step)[1];tools=[]
    for solid in bodies:
        x=IntCurvesFace_ShapeIntersector();x.Load(solid,1.e-7);tools.append(x)
    items=[e for e in doc.modelspace() if e.dxf.layer=='CALLOUT']
    circles=[e for e in items if e.dxftype()=='CIRCLE']
    texts=[e for e in items if e.dxftype()=='TEXT']
    lines=[e for e in items if e.dxftype()=='LINE']
    require(len(items)==len(tools)*4 and len(lines)==len(texts)==len(tools) and len(circles)==2*len(tools),'LEADER_COUNT')
    outs=[];used=set();occupied=[]
    for e in lines:
        a,b=xy(e.dxf.start)/K,xy(e.dxf.end)/K
        small=[c for c in circles if abs(c.dxf.radius/K-1.05)<.001 and np.linalg.norm(xy(c.dxf.center)/K-a)<.001]
        large=[c for c in circles if abs(c.dxf.radius/K-8)<.001 and abs(np.linalg.norm(xy(c.dxf.center)/K-b)-8)<.001]
        require(len(small)==len(large)==1,'BALLOON_ANCHOR')
        c=xy(large[0].dxf.center)/K
        tags=[v for v in texts if np.linalg.norm(xy(v.dxf.align_point)/K-c)<.001]
        require(len(tags)==1 and tags[0].dxf.handle not in used,'BALLOON_TEXT')
        used.add(tags[0].dxf.handle)
        ray=sh.LineString([a,b])
        require(all(not ray.intersects(line) and np.linalg.norm(pt-c)>16 and
                 ray.distance(sh.Point(pt))>8 and line.distance(sh.Point(c))>8 for pt,line in occupied),'LEADER_COLLISION')
        occupied.append((c,ray))
        x,y=a/q-origin
        hits={first_hit(tools,x+dx/q,y+dy/q,z) for dx,dy in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]}
        require(len(hits)==1,'UNSTABLE_TIP')
        outs.append((tags[0].dxf.text,hits.pop()))
    return outs,len(tools)


def table(task,s,doc,raw,step,origins,z,brief):
    tabs=[v for v in raw if v['kind']=='TABLE']
    require(len(tabs)==1,'TABLE_MISSING')
    item=tabs[0];rows=item['rows'];K=s['paper_factor'];role=s['role']
    (x,y),cols,height=schedules(s)
    close(np.array(item['box'])/K,[x,y-height*len(rows),x+sum(cols),y],'TABLE_EXTENTS',.025)
    require(item['layer']=='BOM' and item['style']==('SCRIPT171' if role=='assembly' else 'LATIN171'),'TABLE_STYLE')
    close(np.array(item['widths'])/K,cols,'COLUMN_WIDTH')
    close(np.array(item['heights'])/K,[height]*len(rows),'ROW_HEIGHT')
    close(item['textHeight']/K,s['preset']['latin'],'TABLE_TEXT_HEIGHT')
    if role=='assembly':
        require(rows[0]==['PARTS LIST','','','',''] and rows[1]==s['template']['columns'],'BOM_COLUMNS')
        balloons,count=leaders(s,doc,step,origins[0],z)
        report=bom171.verify(task['assembly']['bom'],rows[2:],balloons,count)
        return dict(**report,ray_hits=balloons),rows
    require(rows[0]==['FEATURE LOCATIONS     /     '+task['unit'].upper()]+['']*6 and
            rows[1]==['ID','CUT','X','Y','A','B','Z'],'REGISTER_COLUMNS')
    tags={'through':'THRU','counterbore':'CB','slot_x':'S-X','slot_y':'S-Y','blind':'BLIND'}
    require(len(rows)==2+len(brief['features']),'REGISTER_COUNT')
    for j,(cells,cut) in enumerate(zip(rows[2:],brief['features']),1):
        require(cells[:2]==['F'+str(j),tags[cut['kind']]] and len(cells)==7,'FEATURE_ID')
        for i,key in enumerate(('x','y','a','b','depth')):
            actual=cells[2+i];expected=cut[key]
            if key=='x' and [cut['x'],cut['y']] in task['assembly_mm']['seats']:target='DIM'
            elif key=='depth' and cut['kind'] not in ['counterbore','blind']:target='THRU'
            elif expected is None:target='-'
            else:
                f=s['factor'];digits=s['precision'];separator=',' if task['profile']=='DE-M' else '.'
                require(re.fullmatch(r'\d+(?:'+re.escape(separator)+r'\d{1,'+str(digits)+'})?',actual),'TABLE_NUMBER')
                close(float(actual.replace(',','.'))*f,expected,'REGISTER_AMOUNT',f*.50001*10**(-digits))
                continue
            require(actual==target,'REGISTER_CODE')
    return dict(features=len(rows)-2),rows


def readability(s,doc,raw,brief,origins):
    K=s['paper_factor'];q=s['ratio'];m=s['preset']
    envelope=sh.box(*bbox(s));cells,_=title(s)
    reserve=[sh.union_all([sh.box(*c['box']) for c in cells.values()])]
    reserve.append(sh.box(*(np.array(next(v['box'] for v in raw if v['kind']=='TABLE'))/K)))
    require(reserve[0].intersection(reserve[1]).area<.01,'TABLE_TITLE_OVERLAP')
    allowed={'LINE','LWPOLYLINE','CIRCLE','ARC','INSERT','ACAD_TABLE','DIMENSION','TEXT'}
    lines=[];box_items=[];labels={};feature_boxes={}
    visible={e.dxf.handle:e for e in doc.modelspace()}
    for e in doc.modelspace():
        layer=e.dxf.layer;k=e.dxftype()
        require(k in allowed and e.dxf.get('transparency',0) in (0,0x020000ff),'ENTITY_TYPE_OR_ALPHA')
        if k in ('INSERT','ACAD_TABLE','DIMENSION','TEXT') or layer in ('BORDER','CARTOUCHE'):continue
        require(layer.startswith('V0') or layer in ('CALLOUT','AXIS','AXIS-S','AUX'),'UNEXPECTED_STROKE')
        pts=pdf171.segments(e)/K;stroke=sh.LineString(pts)
        require(envelope.buffer(.02).covers(stroke),'STROKE_OUTSIDE')
        require(not any(stroke.intersects(area.buffer(-.02)) for area in reserve),'VIEW_IN_CARTOUCHE')
        if layer!='CALLOUT':lines.append(stroke)
    for row in raw:
        k=row['kind']
        if k not in ('DIM','TEXT'):continue
        e=visible[row['id']]
        if k=='TEXT':
            txt=row['text'];style=expected_style(txt)
            require(txt==e.dxf.text and style==e.dxf.style and e.dxf.layer in ('NOTES','CALLOUT'),'NOTE_STYLE')
            ht=e.dxf.height/K
            require(any(abs(ht-u)<1e-5 for u in [m['latin'],m['cjk'],3.5 if s['role']=='part' else 5.6,5 if s['role']=='part' else 8]),'NOTE_HEIGHT')
            if re.fullmatch(r'F[0-9]+',txt):
                require(txt not in labels,'EXTRA_FEATURE_ID')
                labels[txt]=xy(e.dxf.insert)/K
            bb=row['box']
        else:bb=row['boxes'][0]
        box=sh.box(*(np.array(bb)/K))
        require(envelope.buffer(.02).covers(box),'TEXT_OUTSIDE '+row['id'])
        require(not any(box.intersection(b).area>.02 for b in reserve+box_items),'TEXT_COLLISION '+row['id'])
        box_items.append(box)
        if k=='TEXT' and re.fullmatch(r'F[0-9]+',txt):feature_boxes[txt]=box
    require(set(labels)==({'F'+str(i+1) for i in range(len(brief['features']))} if s['role']=='part' else set()),'FEATURE_IDS')
    for name,at in labels.items():
        feature=brief['features'][int(name[1:])-1]
        coord=(at/q-origins[0])-[feature['x'],feature['y']]
        require(np.linalg.norm(coord)<=max(feature['a'],feature['b'] or 0)/2+15,'FEATURE_ID_MOVED')
    tree=sh.STRtree(lines)
    for i,item in enumerate(box_items):
        require(not len(tree.query(item.buffer(-.15),predicate='intersects')),'INK_OVER_TEXT '+str(i))
    gap={key:round(box.distance(lines[tree.nearest(box)]),4) for key,box in feature_boxes.items()}
    require(all(d>=1.25 for d in gap.values()),'FEATURE_NEAR_STROKE')
    return dict(text_boxes=len(box_items),feature_clearance_mm=gap,protected_areas=2,conflicts=0,minimum_text_height=m['latin'])


def axes(task,s,doc,brief,origins,z):
    q=s['ratio'];K=s['paper_factor'];T=brief['stock_mm'][2]
    shapes=[];xs={};ys={}
    for f in brief['features']:
        x,y=f['x'],f['y'];a,b=f['a'],f['b']
        mount=s['role']=='assembly' and [x,y] in task['assembly_mm']['seats']
        if mount:a=b=task['assembly_mm']['sleeve_d']
        if f['kind']=='slot_x':dx,dy=a,b
        elif f['kind']=='slot_y':dx,dy=b,a
        else:
            dx=dy=b or a
            xs[x]=max(xs.get(x,0),z if mount else T);ys[y]=max(ys.get(y,0),z if mount else T)
        centre=(origins[0]+[x,y])*q
        for offset in ([dx*q/2+2.5,0],[0,dy*q/2+2.5]):
            length=2*max(offset)
            layer='AXIS-S' if length<54.5*s['preset']['weights'][1]/100 else 'AXIS'
            shapes.append((layer,sh.LineString([centre-offset,centre+offset])))
    for x,h in xs.items():shapes.append(('AXIS',sh.LineString([origins[1]*q+[x*q,2.5],origins[1]*q+[x*q,-h*q-2.5]])))
    for y,h in ys.items():shapes.append(('AXIS',sh.LineString([origins[2]*q+[2.5,y*q],origins[2]*q+[-h*q-2.5,y*q]])))
    seen=0
    for e in doc.modelspace():
        if e.dxf.layer not in ('AXIS-S','AXIS'):continue
        line=sh.LineString(pdf171.segments(e)/K)
        hit=[i for i,(layer,shape) in enumerate(shapes) if layer==e.dxf.layer and shape.hausdorff_distance(line)<1e-5]
        require(len(hit)==1,'AXIS_LOCATION_OR_LINETYPE')
        shapes.pop(hit[0]);seen+=1
    require(not shapes,'MISSING_AXES')
    return seen


def sheet(task,cfg,home,role,folder=None):
    s=cfg['sheets'][role];page=folder or home/role;n=page/'native';step=home/(role+'.step')
    before=read(page/'sealed.json')
    require(set(before)=={'sheet.dwg','readback.dxf','measured.json','sheet.pdf'} and
            all(sha(n/k)==v for k,v in before.items()),'NATIVE_SET_CHANGED')
    doc=ezdxf.readfile(n/'readback.dxf');raw=read(n/'measured.json')
    require(doc.units==(1 if s['factor']>1 else 4),'DWG_UNITS')
    brief=read_source(task['brief'],task['profile'],task['projection'])
    stock=brief['stock_mm'];z=stock[2]
    if role=='assembly':z+=task['assembly_mm']['sleeve_height']+task['assembly_mm']['head_height']
    origins=locate(s,stock,z)
    evidence=layout(s,doc,raw,cfg['regional'])
    evidence['dimension']=dimensions(task,s,doc,raw,origins,stock,z)
    evidence['table'],rows=table(task,s,doc,raw,step,origins,z,brief)
    evidence['axes']=axes(task,s,doc,brief,origins,z)
    evidence['paper']=readability(s,doc,raw,brief,origins)
    evidence['geometry']=geometry171check.verify(step,doc,origins,s['factor'])
    evidence['pdf']=pdf171.verify(n/'sheet.pdf',doc,s,rows,raw)
    require(all(sha(n/k)==v for k,v in before.items()),'ARTIFACT_RACE')
    return dict(status='REVIEW',approved=False,role=role,artifacts=before,**evidence)


def review(source,root,pages=None):
    from model171 import verify
    task=read(source);cfg=check(task,root)
    result=verify(task,root)
    require(result==read(root/'model.json'),'REBUILD_CHANGED')
    reports={kind:sheet(task,cfg,root,kind,(pages or root)/kind) for kind in ('part','assembly')}
    if pages is not None:
        for kind,report in reports.items():
            require(report['artifacts']['sheet.dwg']==sha(root/kind/'native/sheet.dwg'),'DWG_SOURCE')
            source_pdf=root/kind/'native/sheet.pdf'
            require(sha(source_pdf)==read(root/kind/'sealed.json')['sheet.pdf'],'PUBLISHED_PDF_CHANGED')
            meta=read(pages/kind/'native/measured.json')
            doc=ezdxf.readfile(pages/kind/'native/readback.dxf')
            rows=next(v['rows'] for v in meta if v['kind']=='TABLE')
            paper=pdf171.verify(source_pdf,doc,cfg['sheets'][kind],rows,meta)
            require(paper['text']==report['pdf']['text'],'PDF_TEXT_CHANGE')
            report['original_print_sha256']=sha(source_pdf)
    require(read(source)==task,'ORIGINAL_CHANGED')
    check(task,root)
    return dict(status='REVIEW',source=cfg['task_hash'],profile=task['profile'],model=result,sheets=reports,approved=False)
