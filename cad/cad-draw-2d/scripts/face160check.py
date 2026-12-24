"""Check the original STEP, prior face register, native table block, trim paths and model-space dimensions.
The acceptance side never reads proof.json as geometric truth.
"""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,math,re
import ezdxf,numpy as np,shapely as sh
from OCP.BRep import BRep_Tool
from OCP.BRepTools import BRepTools
from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt,gp_Pnt2d,gp_Vec
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_FACE,TopAbs_WIRE,TopAbs_EDGE,TopAbs_IN,TopAbs_REVERSED
from oracle156 import _solid,_shapes
from sizecheck157 import _live,_limits,verify_table
from intent_marks import dims

def require(ok,tag):
    if not ok:raise ValueError('FACE160_AUDIT_'+tag)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def near(a,b,t=1.e-6):return bool(np.allclose(a,b,rtol=1e-10,atol=t))
def norm(x):return float(np.linalg.norm(x))
def unit(x):
    require(norm(x)>1.e-13,'DEGENERATE_NORMAL')
    return x/norm(x)
def _reference(step,prior):
    if prior is None:
        from size159 import register
        prior=register(step)
    elif not isinstance(prior,dict):prior=read(prior)
    require(prior['sha256']==sha(step),'PRIOR_REVISION')
    # Re-account accepted plane/axial faces. A dropped review flag must not silently
    # remove a difficult face from the new job.
    from sizecheck159 import _register
    _register(step,prior)
    return prior

def _sites(face,row,surface):
    require(1<=len(row['samples'])<=3,'SITE_COUNT')
    normal=[];max_offset=0.
    for r in row['samples']:
        u,v=r['uv']
        c=BRepClass_FaceClassifier()
        c.Perform(face,gp_Pnt2d(u,v),1.e-8)
        require(c.State()==TopAbs_IN,'OUTSIDE_TRIM')
        p,a,b=gp_Pnt(),gp_Vec(),gp_Vec()
        surface.D1(u,v,p,a,b)
        n=unit(np.cross(a.Coord(),b.Coord()))
        if face.Orientation()==TopAbs_REVERSED:n=-n
        gap=math.dist(p.Coord(),r['xyz_mm'])
        require(gap<1.e-7 and near(r['normal'],n,1.e-7),'SITE_XYZ_NORMAL')
        require(not any(math.dist(other,r['xyz_mm'])<1.e-7 for other in normal),'REPEATED_SITE')
        normal.append(r['xyz_mm']);max_offset=max(max_offset,gap)
    return max_offset

def _axial(s,ad,row,area):
    # Opposite points of a full circle of the *supporting* analytic surface
    # determine each end centre. Trim sites, not these auxiliary points, prove membership.
    u,v,l,h=ad.FirstUParameter(),ad.LastUParameter(),ad.FirstVParameter(),ad.LastVParameter()
    ends=[];radii=[]
    for z in (l,h):
        a=np.array(s.Value(u,z).Coord());b=np.array(s.Value(u+math.pi,z).Coord())
        ends.append((a+b)/2);radii.append(norm(b-a)/2)
    axis=unit(ends[1]-ends[0]);k=int(np.argmax(abs(axis)))
    runs=np.array(ends)@axis
    require(near(row['axis'],axis) and near(row['end_radii_mm'],radii),'AXIS_RADIUS')
    require(near(row['end_stations_mm'],runs) and near(row['run_mm'],runs[1]-runs[0]),'AXIS_LENGTH')
    require(near(row['line_origin_mm'],ends[0]-axis*runs[0]),'AXIS_LOCATION')
    require(near(row['sweep_deg'],math.degrees(v-u)),'DOMAIN_SWEEP')
    aligned=norm(np.delete(axis,k))<1.e-6
    require(row['axis_ref']==('XYZ'[k] if aligned else 'OBL'),'AXIS_REF')
    side='IN' if row['_reversed'] else 'OUT'
    require(row['side']==side,'WALL_SIDE')
    if row['type']=='Cylinder':
        require(row['kind']==('CYL' if aligned else 'OBLIQUE') and near(row['size_mm'],2*radii[0]),'DIA')
        require(near(row['angle_deg'],math.degrees(math.atan2(norm(np.delete(axis,k)),abs(axis[k])))),'CYL_INCLINATION')
        require(row['normal_ref']=='XYZ'[k] and near(row['area_fraction'],area/(math.tau*radii[0]*(runs[1]-runs[0])),.000003),'COVER_FRACTION')
        for q in row['samples']:
            x=np.array(q['xyz_mm'])-ends[0]
            require(near(norm(np.cross(x,axis)),radii[0]) and abs(axis@q['normal'])<1.e-6,'RADIUS_AT_SITE')
    else:
        p,d1,d2=gp_Pnt(),gp_Vec(),gp_Vec()
        s.D1(u,(l+h)/2,p,d1,d2)
        t=unit(np.asarray(d2.Coord()))
        angle=2*math.degrees(math.atan2(norm(np.cross(t,axis)),abs(axis@t)))
        require(row['kind']=='CONE' and near(row['size_mm'],2*max(radii)) and near(row['angle_deg'],angle),'CONE_ANGLE')
    return 'analytic'

def _classification(s,ad,row,area):
    t=row['type']
    if t in ('Cylinder','Cone'):return _axial(s,ad,row,area)
    if t=='Plane':
        n=np.array(row['samples'][0]['normal'])
        k=int(np.argmax(np.abs(n)));point=row['samples'][0]['xyz_mm']
        require(row['kind']=='SLOPE' and near(row['axis'],n) and row['axis_ref']=='XYZ'[k],'PLANE_AXIS')
        require(near(n@point,row['normal_offset_mm']) and near(row['angle_deg'],math.degrees(math.atan2(norm(np.delete(n,k)),abs(n[k])))),'PLANE_ANGLE')
        require(row['size_mm'] is None and row['run_mm'] is None,'PLANE_NONVALUE')
        return 'analytic'
    if t=='Torus':
        require(row['kind']=='TORUS' and near(row['size_mm'],ad.Torus().MinorRadius()) and near(row['run_mm'],ad.Torus().MajorRadius()),'TORUS')
    elif t=='Sphere':
        require(row['kind']=='SPHERE' and near(row['size_mm'],ad.Sphere().Radius()) and row['run_mm'] is None,'SPHERE')
    else:
        require(row['size_mm'] is None and row['run_mm'] is None and row['kind'] in ('PATCH','SPLINE'),'UNSUPPORTED_VALUE')
        if t in ('BSplineSurface','BezierSurface'):
            require(row['kind']=='SPLINE' and row['degrees']==[ad.UDegree(),ad.VDegree()] and row['poles']==[ad.NbUPoles(),ad.NbVPoles()],'SPLINE_DESCRIPTOR')
    require(row['angle_deg'] is None and row['axis'] is None,'UNSUPPORTED_ANGLE')
    return 'sampled'

def _trim(face,row,surface,owners):
    wires=list(_shapes(face,TopAbs_WIRE))
    require(wires and len(wires)==len(row['wires']),'RING_COUNT')
    arcs=0;seams=0;unresolved=0;max_error=0.;length=0.;sample_count=0
    for shape,loop in zip(wires,row['wires']):
        w=TopoDS.Wire(shape)
        require(bool(loop['outer'])==BRepTools.OuterWire_s(face).IsSame(w),'RING_ORDER')
        raw=list(_shapes(w,TopAbs_EDGE))
        require(len(raw)==len(loop['edges']),'MISSING_BOUNDARY')
        for item,record in zip(raw,loop['edges']):
            e=TopoDS.Edge(item)
            if BRep_Tool.Degenerated_s(e):
                require(record==dict(degenerate=True),'DEGENERATE_VERTEX');continue
            a=BRepAdaptor_Curve(e);arcs+=1
            require(not record['degenerate'] and a.GetType().name[8:]==record['curve'],'EDGE_TYPE')
            require(record['owners']==sorted(owners[hash(e)]),'EDGE_NEIGHBORS')
            seam=BRep_Tool.IsClosed_s(e,face)
            require(seam==record['seam'],'EDGE_SEAM')
            if seam:seams+=1
            props=GProp_GProps();BRepGProp.LinearProperties_s(e,props,1.e-8)
            d=abs(props.Mass())
            require(near(record['length_mm'],d,max(1.e-5,d*1.e-6)),'EDGE_LENGTH')
            if not seam:length+=d
            q=BRep_Tool.CurveOnSurface_s(e,face,0.,0.)
            require(len(record['xyz_mm'])==5,'EDGE_SAMPLE_COUNT')
            for t,xyz in zip(np.linspace(a.FirstParameter(),a.LastParameter(),5),record['xyz_mm']):
                require(near(a.Value(t).Coord(),xyz,1.e-7),'BOUNDARY_POSITION')
                sample_count+=1
                if q is None or not BRep_Tool.SameParameter_s(e):
                    unresolved+=1;continue
                point=surface.Value(*q.Value(t).Coord())
                err=math.dist(xyz,point.Coord())
                max_error=max(err,max_error)
                # A mismatched curve on the support is never accepted as exact.
                if err>min(.01,max(1.e-5,BRep_Tool.Tolerance_s(e)*1.5)):unresolved+=1
    require(near(row['perimeter_mm'],length,max(.00002,length*.000001)),'PERIMETER')
    return arcs,seams,sample_count,max_error,unresolved

def inspect(step,prior,report):
    step=Path(step)
    old=_reference(step,prior);body=_solid(str(step));faces=[TopoDS.Face(x) for x in _shapes(body,TopAbs_FACE)]
    require(report['sha256']==old['sha256'] and not report['approved'] and report['revision']=='1.6.0-local' and report['unit']=='mm','REVISION')
    expected=old['review_faces'];rows=report['faces']
    require(report['original_faces']==len(faces) and len(expected)==report['original_pending']==len(rows)
            and [t['face'] for t in rows]==expected==report['original_ids'],'ID_COVERAGE')
    owners=defaultdict(set)
    for i,f in enumerate(faces,1):
        for e in _shapes(f,TopAbs_EDGE):owners[hash(e)].add(i)
    results=[];types=Counter()
    for row in rows:
        j=row['face'];src=old['faces'][j-1];face=faces[j-1];ad=BRepAdaptor_Surface(face)
        kind=ad.GetType().name[8:];types[kind]+=1
        require(src['face']==j and src['type']==kind==row['type'] and row['prior_state']==src['state'] and row['ref']==src.get('ref'),'ORIGINAL_FACE')
        require(not row['design_approval'] and row['reason'] and near(_limits(face),row['bounds_mm']),'BOUNDS_OR_STATUS')
        props=GProp_GProps();BRepGProp.SurfaceProperties_s(face,props)
        area=abs(props.Mass())
        require(near(row['area_mm2'],area) and near(src['area_mm2'],area),'FACE_AREA')
        surface=BRep_Tool.Surface_s(face)
        err=_sites(face,row,surface)
        ref=_classification(surface,ad,dict(row,_reversed=face.Orientation()==TopAbs_REVERSED),area)
        edges,seams,n,gap,pending=_trim(face,row,surface,owners)
        state='trim_review' if pending else ref
        results.append(dict(face=j,type=kind,kind=row['kind'],basis=ref,evidence=state,edges=edges,seams=seams,
            boundary_sites=n,interior_sites=len(row['samples']),max_trim_error_mm=gap,unresolved_sites=pending,
            max_point_error_mm=err,design_pending=True))
    require(dict(types)==report['types'] and Counter(t['kind'] for t in rows)==report['kinds'],'TYPE_COUNT')
    return results

def _probe(edge,matrix):
    """Adaptive dyadic stations, independent of the production deflection sampler."""
    curve=BRepAdaptor_Curve(edge)
    def xy(t):return np.asarray(curve.Value(t).Coord())@matrix
    a,b=curve.FirstParameter(),curve.LastParameter()
    if curve.GetType().name=='GeomAbs_Line':return np.array([xy(a),xy(b)])
    pts=[xy(a)]
    def refine(t,z,left,right,depth):
        mid=(t+z)*.5;p=xy(mid)
        if depth<4 or (depth<16 and norm(p-(left+right)*.5)>.00012):
            refine(t,mid,left,p,depth+1);refine(mid,z,p,right,depth+1)
        else:pts.append(right)
    refine(a,b,pts[0],xy(b),0)
    return np.asarray(pts)

def _plot(step,d,f,sc,report,rows,measurements,*,anchor=(99.,170.)):
    model=_solid(str(step))
    j=report['projected_face'];fobj=TopoDS.Face(list(_shapes(model,TopAbs_FACE))[j-1])
    n=np.asarray(rows[j]['samples'][0]['normal'])
    # Resolve the 2D datum from the verified local normal, independently of the file frame.
    u=unit(np.cross(np.eye(3)[int(np.argmin(abs(n)))],n));v=np.cross(n,u)
    turn=report.get('turn_deg',0)
    require(turn in (0,30,45,60),'ROTATION')
    t=math.radians(turn)
    frame=np.array([u*math.cos(t)-v*math.sin(t),u*math.sin(t)+v*math.cos(t),n])
    require(near(frame,report['frame']),'PROJECTION_AXIS')
    expected=[]
    for raw in _shapes(fobj,TopAbs_EDGE):
        e=TopoDS.Edge(raw)
        if BRep_Tool.Degenerated_s(e) or BRep_Tool.IsClosed_s(e,fobj):continue
        p=_probe(e,frame[:2].T)
        if max(np.ptp(p,axis=0))<=1.e-6:continue
        expected.append(sh.LineString(p))
    require(expected,'EMPTY_TRIM')
    pts=np.vstack([np.asarray(a.coords) for a in expected])
    lo,hi=np.min(pts,axis=0),np.max(pts,axis=0)
    offset=np.array(anchor)*sc-(lo+hi)/2
    require(near(hi-lo,report['projection_span_mm'],.0015),'PROJECTION_EXTENT')
    require(min(hi-lo)/sc>=14.995,'SMALL_TRIM')
    obs=[]
    for e in d.modelspace():
        if not e.dxf.layer.startswith('V'):continue
        require(_live(d,e) and e.dxf.layer=='V01','HIDDEN_OR_REASSIGNED')
        if e.dxftype()=='LINE':p=np.array([e.dxf.start,e.dxf.end])[:,:2]
        else:
            require(e.dxftype()=='LWPOLYLINE' and not e.closed and not e.has_arc and not e.has_width,'TRIM_GEOMETRY')
            p=np.array(e.get_points('xy'))
        obs.append(sh.LineString(p*f-offset))
    require(len(obs)==len(expected),'EDGE_COUNT')
    pairs=[];used=set()
    for a in sorted(expected,key=lambda shape:-shape.length):
        possibilities=[]
        for ix,b in enumerate(obs):
            if ix in used or abs(a.length-b.length)>max(.002,.0003*a.length):continue
            if max(abs(np.subtract(a.bounds,b.bounds)))>.0016:continue
            error=a.hausdorff_distance(b)
            if error<=.0016:possibilities.append((error,ix))
        require(possibilities,'TRIM_GAP_OR_SHIFT')
        err,num=min(possibilities);used.add(num);pairs.append(err)
    actual=dims(d,f)
    native={x['id']:x for x in measurements if x['kind']=='DIM'}
    require(len(actual)==len(native)==2 and all(_live(d,e) for e in d.modelspace().query('DIMENSION')),'DIMENSION_COUNT')
    envelope=sh.union_all(expected)
    for k in (0,1):
        subset=[x for x in actual if x['axis']==k]
        require(len(subset)==1,'DIMENSION_AXIS')
        q=subset[0];a=q['a']-offset;b=q['b']-offset
        require(abs(q['amount']-hi[k]+lo[k])<.0015 and abs(a[k]-lo[k])<.0015 and abs(b[k]-hi[k])<.0015,'PROJECTED_SIZE')
        require(max(envelope.distance(sh.Point(x)) for x in (a,b))<.0016 and
                abs(q['base'][1-k]-offset[1-k]+11*sc-lo[1-k])<.0016,'DIMENSION_ORIGIN')
        z=native.get(q['handle'])
        require(z and z['values']==[q['shown']] and abs(z['measure']*f-q['amount'])<.00001,'READBACK_VALUE')
    return dict(face=j,paths=len(expected),max_error_mm=max(pairs),spans_mm=(hi-lo).tolist())

def _paper(step,key,folder,report):
    loc=Path(folder)/'native'
    d=ezdxf.readfile(loc/'readback.dxf');measured=read(loc/'measured.json')
    f=25.4 if key=='US-M' else 1.;u='IN' if f>1 else 'MM';s=float(d.header['$LTSCALE'])*f
    require(d.units==(1 if f>1 else 4) and s>0,'UNIT')
    labels=[e.dxf.text for e in d.modelspace().query('TEXT') if _live(d,e)]
    require(key+'    /    '+u in labels and 'FACE EVIDENCE' in labels and
            any(t.startswith('SOURCE   '+sha(step)[:12].upper()) for t in labels),'TITLE_SOURCE')
    require('TRIM PROJECTION   /   F'+str(report['projected_face']) in labels,'FACE_LABEL')
    require('FACE COUNT   '+str(report['original_pending'])+'   /   '+str(report['original_faces']) in labels,'COUNT_LABEL')
    tables=[t['rows'] for t in measured if t['kind']=='TABLE']
    require(len(tables)==1,'TABLE_COUNT')
    tbl=tables[0];verify_table(d,tbl)
    require(tbl[0][0]=='TRIMMED FACES    /    '+u+'    /    AREA '+u+'2' and
            tbl[1]==['FACE','KIND','SIZE','RUN','DEG','EDGE','AREA'],'TABLE_HEADERS')
    rows={q['face']:q for q in report['faces']}
    labels=[int(t[0]) for t in tbl[2:]]
    require(labels and len(set(labels))==len(labels)==report['shown'] and labels==report['selected'] and
            labels[0]==report['projected_face'] and set(labels)<=set(rows),'FACE_BINDING')
    require(len(labels)==min(len(rows),2 if s<.12 else 3 if s<.17 else 4 if s<.24 else 6 if s<.3 else 8 if s<.5 else 10 if s<1 else 14),'DISPLAY_COUNT')
    if len(labels)>=len(report['kinds']):
        require({rows[k]['kind'] for k in labels}==set(report['kinds']),'DISPLAY_TYPES')
    for t in tbl[2:]:
        row=rows[int(t[0])]
        require(len(t)==7 and t[1]==row['kind'],'COLUMN_OR_TYPE')
        for field,scale,printed in zip(['size_mm','run_mm','angle_deg','perimeter_mm','area_mm2'],[f,f,1,f,f*f],t[2:]):
            value=row[field]
            if value is None:require(printed=='-','FALSE_NUMBER');continue
            require(re.fullmatch('[0-9]+(?:'+(',' if key=='DE-M' else r'\.')+'[0-9]{1,4})?',printed),'DECIMAL')
            require(abs(float(printed.replace(',','.'))-value/scale)<.000050001,'TABLE_MEASUREMENT')
    return _plot(step,d,f,s,report,rows,measured)

def check(step,key,folders,prior=None):
    step=Path(step);folders=list(map(Path,folders))
    require(key in ['CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M'],'PROFILE')
    if not folders:
        old=_reference(step,prior)
        require(not old['review_faces'],'MISSING_PAGE')
        return dict(pages=0,faces=0,dimensions=0,analytic=0,sampled=0,trim_review=0,design_pending=0,shown=0,
                    source_sha256=sha(step),approved=False,rows=[])
    require(len(folders)==1,'PAGE_COUNT')
    report=read(folders[0]/'face160.json')
    rows=inspect(step,prior,report)
    projected=_paper(step,key,folders[0],report)
    require(sha(step)==report['sha256'] and report['pages']==1,'SOURCE_CHANGED')
    statuses=Counter(t['evidence'] for t in rows)
    return dict(pages=1,faces=len(rows),dimensions=2,shown=report['shown'],source_sha256=report['sha256'],
                types=report['types'],kinds=report['kinds'],analytic=statuses['analytic'],sampled=statuses['sampled'],
                trim_review=statuses['trim_review'],design_pending=len(rows),
                edges=sum(t['edges'] for t in rows),boundary_sites=sum(t['boundary_sites'] for t in rows),
                interior_sites=sum(t['interior_sites'] for t in rows),projection=projected,rows=rows,approved=False)
