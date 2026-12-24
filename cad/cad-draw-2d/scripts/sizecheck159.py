"""Validate the machining supplement from the original STEP and actual native readbacks.
No generator, planned geometry, proof.json, or generated Python annotations act as truth.
"""
from pathlib import Path
from collections import Counter,defaultdict
import math,json,hashlib,re

import numpy as np
import ezdxf
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from oracle156 import _solid,_shapes
from sizecheck157 import _limits,_source,_live,verify_table,_gauge
from intent_marks import dims

def need(ok,tag):
    if not ok:raise ValueError('MACHINE159_'+tag)
def near(a,b,tol=.00002):
    return bool(np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and np.max(np.abs(np.subtract(a,b)))<=tol)
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def _path(body,box,k,uv,start,end):
    # Exact line/solid Boolean, independent of the production axis-ray sampler.
    u,v=[j for j in range(3) if j!=k]
    a=box[0].copy()
    a[[u,v]]+=uv;b=a.copy()
    a[k]-=1;b[k]=box[1,k]+1
    e=BRepBuilderAPI_MakeEdge(gp_Pnt(*a),gp_Pnt(*b)).Edge()
    op=BRepAlgoAPI_Common(e,body)
    need(op.IsDone(),'AXIS_BOOLEAN')
    gaps=[]
    for edge in _shapes(op.Shape(),TopAbs_EDGE):
        p,q=_limits(edge)[:,k]-box[0,k]
        if q-p>.00002:gaps.append((p,q))
    if any(min(q,end)>max(start,p)+.00002 for p,q in gaps):return 'CORE'
    left=[start-q for p,q in gaps if q<=start+.00002]
    right=[p-end for p,q in gaps if p>=end-.00002]
    if left and right:return 'BLOCKED'
    if not left and not right:return 'CLEAR'
    return ('STOP' if min(left or right)<.00002 else 'BLOCK')+(' -' if left else ' +')

def _check_chain(g,src,box,body,faces,remaining,axis_cache):
    k='XYZ'.index(g['axis']);role=g['role'];uv=g['uv']
    z=g['segments'];a,b=g['start'],g['end']
    need(z and len(uv)==2 and b>a and role in ('I','O'),'SEGMENTS')
    station=a;ids=[]
    for q in z:
        d=q['dia'];L=q['end']-q['start']
        need(L>0 and near(station,q['start']),'CHAIN_BREAK')
        station=q['end'];ids+=q['faces']
        want=[*uv,d,q['start'],q['end'],L]
        choices=[ix for ix in remaining if src[ix][0]==g['axis']+role and near(src[ix][1],want,.000004)]
        need(choices and q['faces'],'UNASSIGNED_WALL')
        remaining.remove(choices[0])
        area=0.
        for ix in q['faces']:
            f=faces[ix];s=BRepAdaptor_Surface(f)
            need(s.GetType().name=='GeomAbs_Cylinder','WALL_TYPE')
            c=s.Cylinder()
            loc=np.array(c.Location().Coord())
            need(near(np.delete(loc-box[0],k),uv) and near(c.Radius()*2,d) and
                 abs(c.Axis().Direction().Coord()[k])>.99999999 and (f.Orientation()==TopAbs_REVERSED)==(role=='I'),
                 'FACE_LINK')
            need(near(_limits(f)[:,k]-box[0,k],[q['start'],q['end']]),'WALL_END')
            mass=GProp_GProps();BRepGProp.SurfaceProperties_s(f,mass);area+=abs(mass.Mass())
        need(abs(area-math.pi*d*L)<=max(.00011,math.pi*d*L*2.1e-5),'PARTIAL_WALL')
    need(near(station,b) and ids==g['faces'],'CHAIN_END')
    d=[s['dia'] for s in z];kind='BORE' if role=='I' else 'OUTER'
    if max(d)-min(d)>.00002:
        if role=='O':kind='OD STEP'
        elif len(z)==2:kind='STEP -' if d[0]>d[-1] else 'STEP +'
        else:kind='STACK'
    need(g['form']==kind and near(g['values'],[d[0],d[-1],b-a]) and g['angle'] is None,'END_GEOMETRY')
    if role=='O':truth='OUTSIDE'
    else:
        ident=(k,*uv,a,b)
        if ident not in axis_cache:axis_cache[ident]=_path(body,box,k,uv,a,b)
        truth=axis_cache[ident]
    need(g['state']==truth,'AXIS_PATH '+g['id']+' '+truth)

def _other(t,faces,edges,box):
    kind=t['kind'];A,B,L=t['values'];ang=t['angle']
    if kind=='box':
        need(near([A,B,L],box[1]-box[0]) and t['form']=='EXTENTS' and not t['faces'],'BOX');return
    ad=BRepAdaptor_Surface(faces[t['faces'][0]])
    name=ad.GetType().name[8:]
    if kind=='slot':
        i,j=t['faces'];k='XYZ'.index(t['axis']);pts=[]
        for ix in (i,j):
            surf=BRepAdaptor_Surface(faces[ix])
            need(surf.GetType().name=='GeomAbs_Cylinder' and faces[ix].Orientation()==TopAbs_REVERSED,'SLOT_WALL')
            need(abs(surf.LastUParameter()-surf.FirstUParameter()-math.pi)<.00002,'SLOT_ARC')
            need(near(surf.Cylinder().Radius()*2,A) and near(_limits(faces[ix])[:,k],[t['start'],t['end']]),'SLOT_SIZE')
            pts.append(np.delete(surf.Cylinder().Location().Coord(),k))
        need(near(pts,t['centres']) and near(np.linalg.norm(pts[1]-pts[0]),B) and near(A+B,L),'SLOT_PITCH')
        normals=[]
        for ix in t['sides']:
            pl=BRepAdaptor_Surface(faces[ix])
            need(pl.GetType().name=='GeomAbs_Plane' and edges[ix]&edges[i] and edges[ix]&edges[j],'SLOT_SUPPORT')
            normal=pl.Plane().Axis().Direction().Coord()
            need(abs(normal[k])<1e-6,'SLOT_OBLIQUE')
            pv=np.delete(normal,k);pos=np.delete(pl.Plane().Location().Coord(),k)
            need(all(abs(abs(pv@(p-pos))-A/2)<.00002 for p in pts),'SLOT_TANGENCY')
            normals.append(pv if pv@(pts[0]-pos)>0 else -pv)
        need(len(normals)==2 and normals[0]@normals[1]<-.999999 and t['state']=='PAIR' and t['form']=='SLOT','SLOT_OPPOSITION')
        return
    need(t['state']=='CHECK' and len(t['faces'])==1,'UNSUPPORTED_ASSERTION')
    if kind=='incline':
        need(name=='Plane' and t['form']=='SLOPE','NORMAL_TYPE')
        n=np.abs(ad.Plane().Axis().Direction().Coord());i=int(n.argmax())
        need(t['axis']=='XYZ'[i] and near(math.degrees(math.atan2(np.linalg.norm(np.delete(n,i)),n[i])),ang),'SLOPE')
        need(A is B is L is None,'INCLINE_FIELD')
    elif kind=='cone':
        need(name=='Cone' and t['form']=='CONE' and A is B is L is None,'CONE_TYPE')
        c=ad.Cone();n=np.abs(c.Axis().Direction().Coord())
        # The semi-angle is between the cone axis and a generatrix.
        v=ad.FirstVParameter();u=ad.FirstUParameter()
        x=np.array(ad.Value(u,v).Coord());y=np.array(ad.Value(u,ad.LastVParameter()).Coord())
        d=y-x;axis=np.array(c.Axis().Direction().Coord())
        angle=math.degrees(math.atan2(np.linalg.norm(np.cross(axis,d)),abs(d@axis)))*2
        need(near(angle,ang) and t['axis']==('XYZ'[int(n.argmax())] if max(n)>1-1e-8 else 'OBL'),'CONE_ANGLE')
    elif kind in ('torus','sphere'):
        need(name.lower()==kind and t['form']==kind.upper() and L is None and ang is None and t['axis']=='-','BLEND_TYPE')
        if kind=='torus':need(near([ad.Torus().MinorRadius(),ad.Torus().MajorRadius()],[A,B]),'TORUS_RADII')
        else:need(near(ad.Sphere().Radius(),A) and B is None,'SPHERE_RADIUS')
    else:raise ValueError('MACHINE159_UNKNOWN_TYPE')

def _register(step,r):
    body=_solid(str(step));box=_limits(body);_,planes,src,_=_source(step)
    faces={i:TopoDS.Face(s) for i,s in enumerate(_shapes(body,TopAbs_FACE),1)}
    need(len(r['faces'])==len(faces) and not r['approved'],'FACE_TOTAL')
    need(near(r['origin_mm'],box[0]) and near(r['overall_mm'],box[1]-box[0]),'STOCK_EXTENT')
    ids={};remaining=set(range(len(src)));axis_cache={};edges=defaultdict(set)
    for i,f in faces.items():
        if BRepAdaptor_Surface(f).GetType().name in ('GeomAbs_Plane','GeomAbs_Cylinder'):
            for e in _shapes(f,TopAbs_EDGE):edges[i].add(hash(e))
    for t in r['features']:
        if t['kind']=='chain':_check_chain(t,src,box,body,faces,remaining,axis_cache)
        else:_other(t,faces,edges,box)
        for n in t['faces']:
            need(n not in ids,'DUPLICATE_FACE')
            ids[n]=t
    need(not remaining,'MISSING_CYLINDER')
    rev=[];states=Counter();covered=[]
    for n,row in enumerate(r['faces'],1):
        f=faces[n];ad=BRepAdaptor_Surface(f);kind=ad.GetType().name[8:]
        need(row['face']==n and row['type']==kind and row.get('ref')==ids.get(n,{}).get('id'),'FACE_REFERENCE')
        mass=GProp_GProps();BRepGProp.SurfaceProperties_s(f,mass)
        need(near(_limits(f),row['bounds']) and abs(abs(mass.Mass())-row['area_mm2'])<max(.000001,abs(mass.Mass())*.000001),'FACE_EXTENTS')
        state='check surface profile';tag=ids.get(n,{}).get('kind')
        if kind=='Plane':
            axis=np.abs(ad.Plane().Axis().Direction().Coord());i=int(axis.argmax())
            if np.linalg.norm(np.delete(axis,i))<=1.e-6 and np.ptp(_limits(f)[:,i])<=.0000105:
                state='axis plane'
            else:state='inclined plane, confirm bevel or design slope';need(tag=='incline','SLOPE_NOT_REGISTERED')
        if kind=='Cylinder':state={'chain':'axial segment','slot':'slot ends'}.get(tag,'partial or oblique cylinder')
        if kind=='Cone':state='cone angle, confirm countersink or transition';need(tag=='cone','CONE_NOT_REGISTERED')
        if kind in ('Torus','Sphere'):state='radii, confirm blend or functional surface';need(tag==kind.lower(),'RADIUS_NOT_REGISTERED')
        ok=state in ('axis plane','axial segment','slot ends')
        need(state==row['state'] and row['evidence']==ok,'STATUS '+str(n))
        if not ok:rev.append(n);states[state]+=1
        else:covered.append(n)
    need(rev==r['review_faces'] and dict(states)==r['review_counts'],'REVIEW_GAP')
    need(Counter(t['form'] for t in r['features'])==r['classifications'],'FORM_TOTAL')
    need(len({t['id'] for t in r['features']})==len(r['features']),'DUPLICATE_ID')
    return dict(faces=len(faces),review_faces=len(rev),indexed_faces=len(covered),chains=sum(t['kind']=='chain' for t in r['features']),
                slots=sum(t['kind']=='slot' for t in r['features']),features=len(r['features']),
                statuses=dict(Counter(t['state'] for t in r['features'] if t['kind']=='chain')))

def _traces(doc,selected,f,s,labels,meas,m):
    native=dims(doc,f,allow_diameter=True)
    measured={r['id']:r for r in meas if r['kind']=='DIM'}
    need(len(measured)==len(native) and all(_live(doc,e) for e in m.query('DIMENSION')),'DIMENSION_COUNT')
    for row in native:
        z=measured.get(row['handle'])
        norm=lambda t:re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','Ø',t)
        need(z and near(z['measure']*f,row['amount']) and [norm(t) for t in z['values']]==[norm(row['shown'])],'STALE_DIMENSION')
    paths=[e for e in m if re.fullmatch('V[0-9]+',e.dxf.layer)]
    if not selected:return len(native)
    need(len(paths)==len(selected)*2,'MISSING_WALL')
    count=0
    for ix,ref in enumerate(selected):
        cy=[201.,101.][ix];x=91*s;y=cy*s
        a,b,L=ref['values'];lo=x-L/2;hi=x+L/2;segs=ref['segments']
        need(any(t==ref['id']+'   /   '+ref['axis']+' AXIS    '+ref['state'] and near([px,py],[32.,cy+42]) for t,px,py in labels),'DETAIL_LABEL')
        target=[]
        for z in segs:
            for c in ('start','end'):target.append([lo+z[c]-ref['start'],z['dia']/2])
        walls=[e for e in paths if e.dxf.layer=='V0'+str(ix+1)]
        need(len(walls)==2,'WALL_PAIR')
        signs=set()
        for e in walls:
            need(_live(doc,e) and e.dxftype() in ('LINE','LWPOLYLINE'),'WALL_LAYER')
            if e.dxftype()=='LINE':path=np.array([e.dxf.start,e.dxf.end])[:,:2]
            else:
                need(not e.closed and not e.has_arc and not e.has_width,'WALL_PATH')
                path=np.array(e.get_points('xy'))
            path=path*f-[0.,y]
            sign=np.sign(path[0,1]);signs.add(sign)
            need(len(path)==len(target) and near(path,np.asarray(target)*[1,sign]),'WALL_POSITION')
        need(len(signs)==2,'DUPLICATED_WALL')
        spans=[(1,[lo,y-a/2],[lo,y+a/2]),(0,[lo,y-a/2],[hi,y-b/2])]
        if abs(a-b)>.00002:spans.append((1,[hi,y-b/2],[hi,y+b/2]))
        if len(segs)>1:
            part=segs[0] if a>=b else segs[-1]
            spans.append((0,*[[lo+part[field]-ref['start'],y+part['dia']/2] for field in ('start','end')]))
        for axis,p,q in spans:
            need(sum(t['axis']==axis and t['diameter']==bool(axis) and near(t['a'],p) and near(t['b'],q)
                     for t in native)==1,'MACHINING_SIZE '+ref['id'])
            count+=1
    need(count==len(native),'EXTRA_DIMENSION')
    return count

def check(step,key,folders,full=False):
    step=Path(step);folders=list(map(Path,folders))
    need(folders and key in ['CN-M','ISO-M','EN-M','DE-M','US-M','UK-M','JP-M'],'PROFILE')
    reg=load(folders[0]/'machining159.json')
    need(reg['sha256']==sha(step),'MODEL_CHANGED')
    stats=_register(step,reg);rows=reg['features'];f=25.4 if key=='US-M' else 1.
    total=len(rows) if full else min(32,len(rows))
    need(reg['pages']==len(folders)==math.ceil(total/16) and reg['shown']==total,'PAGE_COUNT')
    dims_count=0;pages=[]
    for i,folder in enumerate(folders):
        loc=folder/'native';doc=ezdxf.readfile(loc/'readback.dxf')
        m=doc.modelspace();s=doc.header['$LTSCALE']*f
        need(doc.units==(1 if f>1 else 4) and s>0,'UNITS')
        labels=[(e.dxf.text,e.dxf.insert.x*f/s,e.dxf.insert.y*f/s) for e in m.query('TEXT') if _live(doc,e)]
        text=[q[0] for q in labels]
        if full:need('REV   1.6.0' in text,'REVISION')
        need('MACHINING EVIDENCE' in text and key+'    /    '+('IN' if f>1 else 'MM') in text and
             any(t.startswith('SOURCE   '+reg['sha256'][:12].upper()) for t in text),'PROFILE_OR_SOURCE')
        measures=load(loc/'measured.json')
        tables=[m['rows'] for m in measures if m['kind']=='TABLE']
        need(len(tables)==1,'TABLE_COUNT')
        tab=tables[0];verify_table(doc,tab)
        group=rows[i*16:i*16+16]
        need(tab[1]==['REF','FORM','AX','A','B','LEN','DEG','PATH'] and len(tab)==len(group)+2,'TABLE_ROWS')
        selected=[];seen=set()
        for cell,q in zip(tab[2:],group):
            need(cell[:3]==[q['id'],q['form'],q['axis']] and cell[-1]==q['state'],'TABLE_ID')
            for col,expect in enumerate(q['values']+[q['angle']],3):
                if expect is None:need(cell[col]=='-','FALSE_VALUE')
                else:
                    need(not (('.' if key=='DE-M' else ',') in cell[col]),'DECIMAL_MARK')
                    scale=1 if col==6 else f
                    need(abs(float(cell[col].replace(',','.'))*scale-expect)<(.000501 if col==6 else scale*.0000501),'CELL_VALUE')
            sig=(q['form'],q['state'],tuple(q['values']))
            if q['kind']=='chain' and sig not in seen and len(selected)<2:
                selected.append(q);seen.add(sig)
        count=_traces(doc,selected,f,s,labels,measures,m)
        if not selected:
            tags=[(k,v) for k,v in enumerate(reg['overall_mm']) if v/s<75 and v>.001]
            need(len(tags)==count,'ENVELOPE_COUNT')
            for j,mm in tags:
                y=(235-(j+4)*16.1)*s
                need(any(near(t['a'],[108*s-mm/2,y]) and near(t['b'],[108*s+mm/2,y]) for t in dims(doc,f)),'ENVELOPE_VALUE')
        dims_count+=count
        pages.append(dict(printed=len(group),details=[q['id'] for q in selected]))
    need(reg['native_dimensions']==dims_count and sha(step)==reg['sha256'],'TOTAL_OR_REVISION')
    return dict(pages=len(pages),dimensions=dims_count,native_dimensions=dims_count,printed=reg['shown'],
                details=pages,approved=False,source_sha256=reg['sha256'],**stats)
