"""True-face and section readback. STEP sections are rebuilt independently from the drawing cutter."""
import re,math
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np,ezdxf,shapely as sh
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT,TopAbs_FACE,TopAbs_EDGE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from audit156 import on,poly
from face160check import _probe
from draft_check import check_page,pair_paths
from draft_sheet import ratio
from draft_sources import require
from native14 import digest,read
from intent_marks import dims
from legibility157 import analyze
from borecheck162 import dimension_clearance
from oracle156 import _shapes,_material
import oracle157
from derive14 import load


def near(u,v,tol=.00001):
    return np.allclose(u,v,atol=tol,rtol=0)
def face_at(body,j):
    listed=list(_shapes(body,TopAbs_FACE))
    require(type(j)==int and 1<=j<=len(listed),'FACE_ID')
    return TopoDS.Face(listed[j-1])


def support(t,body):
    F=np.array(t['faceframe']);G=np.array(t['cutframe']);P=np.array(t['centre']);d=np.array(t['direction'])
    for frame in (F,G):
        require(near(frame@frame.T,np.eye(3),1.e-7) and np.linalg.det(frame)>.999999,'FRAME')
    require(near(F[2],t['normal']) and near(G[2],-F[1]) and near(G[1],-d),'ROTATION')
    face=face_at(body,t['face']);surface=BRepAdaptor_Surface(face)
    if t['view']!='RING':
        require(surface.GetType().name=='GeomAbs_Plane','NOT_PLANAR')
        plane=surface.Plane()
        n=np.array(plane.Axis().Direction().Coord())
        if face.Orientation()==TopAbs_REVERSED:n=-n
        require(near(n,F[2]) and plane.Distance(gp_Pnt(*P))<.00001,'SUPPORT_PLANE')
    if t['view']=='AUX':
        require(BRepClass_FaceClassifier(face,gp_Pnt(*P),1.e-6).State()==TopAbs_IN and near(d,-F[2]),'EMPTY_ANCHOR')
        return face
    require(t['view'] in ('RING','AXIAL') and t['walls'],'NO_FEATURE')
    for j in t['walls']:
        wall=face_at(body,j);s=BRepAdaptor_Surface(wall)
        require(s.GetType().name=='GeomAbs_Cylinder','WALL_TYPE')
        c=s.Cylinder()
        require(c.Axis().Distance(gp_Pnt(*P))<.00002 if hasattr(c.Axis(),'Distance') else
                np.linalg.norm(np.cross(np.array(c.Location().Coord())-P,d))<.00002,'AXIS_ORIGIN')
        require(abs(np.array(c.Axis().Direction().Coord())@d)>1.-1.e-9 and abs(c.Radius()-t['radius'])<.00001,'CYLINDER')
    if t['view']=='AXIAL':
        Q=np.array(t['end']);end=face_at(body,t['opposite']);B=BRepAdaptor_Surface(end)
        require(B.GetType().name=='GeomAbs_Plane' and B.Plane().Distance(gp_Pnt(*Q))<.00001,'OPPOSITE')
        require(t['length']>0 and near(Q-P,d*t['length']) and -d@F[2]>0,'DIRECTION')
        require(abs(t['tilt']-math.degrees(math.acos(np.clip(-d@F[2],-1.,1.))))<.00001,'TILT')
        require((BRepClass_FaceClassifier(end,gp_Pnt(*Q),.000001).State()==TopAbs_IN)==(t['kind']=='BLIND'),'CAP')
        require((BRepClass_FaceClassifier(face,gp_Pnt(*P),.000001).State()==TopAbs_IN)==(t['kind']=='BOSS'),'MOUTH')
    else:require(t['witness']==0 and near(d,-F[2]) and t['crop']>2*t['radius'],'RING_CENTRE')
    classifier=BRepClass3d_SolidClassifier(body);r=t['radius']
    # Probe on either side of the wall. Orientation alone cannot distinguish a blind recess from a boss.
    delta=min(.002,.003*r);inside=TopAbs_IN if t['kind']=='BOSS' else TopAbs_OUT
    outside=TopAbs_OUT if t['kind']=='BOSS' else TopAbs_IN
    for angle in np.arange(48)*math.tau/48:
        v=math.cos(angle)*G[0]+math.sin(angle)*G[2]
        for dr,want in [(-delta,inside),(delta,outside)]:
            classifier.Perform(gp_Pnt(*(P+t['witness']*d+v*(r+dr))),1.e-7)
            require(classifier.State()==want,'WALL_INTERRUPTED')
    return face


def trace_at(face,F):
    traces=[]
    for e in _shapes(face,TopAbs_EDGE):
        edge=TopoDS.Edge(e)
        if BRep_Tool.IsClosed_s(edge,face) or BRep_Tool.Degenerated_s(edge):continue
        points=_probe(edge,F[:2].T)
        if max(np.ptp(points,axis=0))>.000001:traces.append(sh.LineString(points))
    return traces


def compare(reference,actual,name,tol):
    require(reference.length>0 and actual.length>0,'EMPTY_'+name)
    for a,b,prefix in [(reference,actual,'MISSING_'),(actual,reference,'EXTRA_')]:
        gap=a.difference(b.buffer(tol)).length
        require(gap<tol,prefix+name+' '+str(round(gap,5)))
    require(abs(reference.length-actual.length)<max(.003,.00016*reference.length),'LENGTH_'+name)


def check_text(t,doc,unit,scale,profile):
    text=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    require('REV   1.6.3' in text and any(x.startswith(profile+'   /   ') for x in text),'HEADER')
    label={'AUX':'TRUE FACE','AXIAL':'TRUE FACE','RING':'LOCAL SLICE'}[t['view']]
    require(label+'   /   '+t['id'] in text and text.count('A')==2 and 'BODY  '+str(t['body']) in text,'FEATURE_TAG')
    require('A-A    /    '+('SECTION' if t['background'] else 'REMOVED SECTION') in text,'SECTION_NAME')
    def numbers(prefix,expected,tol):
        rows=[s[len(prefix):].strip() for s in text if s.startswith(prefix)]
        require(len(rows)==1,'LABEL_'+prefix)
        vals=[float(z.replace(',','.')) for z in re.findall(r'[-+]?(?:\d+(?:[.,]\d+)?)',rows[0])]
        require(len(vals)==len(expected) and near(vals,expected,tol),'VALUE_'+prefix)
    numbers('P   XYZ',np.array(t['centre'])/unit,.0000051)
    a=np.array(t['direction'])
    numbers(('PLANE NORMAL' if t['view']=='AUX' else 'AXIS')+'   ',a,.0000051)
    angles=[math.degrees(math.acos(np.clip(a[2],-1.,1.)))]
    if np.linalg.norm(a[:2])>1.e-7:angles.append(math.degrees(math.atan2(a[1],a[0]))%360.)
    numbers('Z ANG',angles,.000051)
    if t['view']=='AXIAL':
        numbers('Q   XYZ',np.array(t['end'])/unit,.0000051)
        numbers('P-Q   ',[t['length']/unit],.0000051)
        numbers('TO FACE NORMAL',[t['tilt']],.000051)
    elif t['view']=='RING':
        require('ENDS AND DEPTH UNRESOLVED' in text,'FALSE_DEPTH')
    else:
        numbers('U   ',t['faceframe'][0],.0000051);numbers('V   ',t['faceframe'][1],.0000051)


def ink(step,req,doc):
    t=req['target'];_,bodies=load(step);key=req['profile'];f=25.4 if key=='US-M' else 1.
    require(digest(step)==req['sha256'],'REVISION')
    require(doc.units==(1 if f>1 else 4),'UNIT')
    sc=doc.header['$LTSCALE']*f
    require(abs(sc-t['scale'])<1.e-8,'SCALE')
    check_text(t,doc,f,sc,key)
    body=bodies[t['body']-1];face=support(t,body)
    xyz=np.array(t['centre']);hatches=defaultdict(list);ink=defaultdict(list);actual=defaultdict(list)
    lines=[]
    for e in doc.modelspace():
        name=e.dxf.layer
        if name.startswith('V'):
            require(on(doc,e) and name in ('V01','V01-CUT','V02-CUT','V02-BACK'),'INVISIBLE_OR_UNPLANNED')
            ink[name].append(poly(e)*f)
        if e.dxftype()=='LINE' and name in ('center','short_axis'):
            require(on(doc,e),'HIDDEN_AXIS')
            lines.append(poly(e)*f/sc)
        if e.dxftype()=='HATCH':
            require(on(doc,e) and e.pattern and len(e.pattern.lines)==1,'INVISIBLE_FILL')
            loops=[np.array(r.vertices)[:,:2]*f for r in e.paths]
            polygon=sh.Polygon(loops[0],loops[1:])
            require(polygon.is_valid and polygon.area>0,'BAD_FILL')
            hatches[int(polygon.centroid.x/sc>220)].append(polygon)
    result=[];origins=[];bounds=[]
    for i,(anchor,F) in enumerate(zip(([125,170],[315,170]),[np.array(t['faceframe']),np.array(t['cutframe'])])):
        root='V0'+str(i+1);points=[x for k,rows in ink.items() if k.startswith(root) for x in rows]
        require(points,'EMPTY_VIEW')
        points=np.vstack(points);lo,hi=points.min(0),points.max(0)
        require(near((lo+hi)/2/sc,anchor,.0001) if 'crop' not in t else True,'REGISTRATION')
        require(lo[0]/sc>25+195*i and hi[0]/sc<220+195*i and lo[1]/sc>86 and hi[1]/sc<251,'VIEW_OVERFLOW')
        origin=np.array(anchor)*sc-F[:2]@xyz if 'crop' in t else None
        if i==0 and t['view']!='RING':
            require(not hatches[i] and not ink[root+'-CUT'],'UNEXPECTED_HATCH')
            reference=trace_at(face,F);allpts=np.vstack([np.array(q.coords) for q in reference])
            origin=np.array(anchor)*sc-(allpts.min(0)+allpts.max(0))/2
            obs=[sh.LineString(z-origin) for z in ink[root]]
            require(len(reference)==len(obs),'FACE_PATH_COUNT')
            compare(sh.MultiLineString(reference),sh.MultiLineString(obs),'FACE',.0017)
            result.append(dict(type='AUXILIARY',paths=len(obs)))
        else:
            level=float(F[2]@xyz);material,_=_material(body,F.T,level,.00045)
            require(hatches[i] and ink[root+'-CUT'],'MISSING_CUT_OR_HATCH')
            if origin is None:
                # Register the cut by its material boundary, independent of the rear projection.
                allcut=np.vstack(ink[root+'-CUT'])
                origin=(allcut.min(0)+allcut.max(0))/2-np.array(material.bounds).reshape(2,2).mean(0)
            from shapely.affinity import translate
            fills=[translate(poly_,-origin[0],-origin[1]) for poly_ in hatches[i]]
            traces=sh.MultiLineString([z-origin for z in ink[root+'-CUT']])
            expected=material.boundary
            if 'crop' in t:
                mid=F[:2]@xyz;region=sh.box(*(mid-t['crop']),*(mid+t['crop']))
                expected=expected.intersection(region);material=material.intersection(region)
            compare(expected,traces,'CUT',.003)
            area,err=oracle157._fill(fills,[material],.006)
            details=dict(type='CUT',paths=len(ink[root+'-CUT']),material=area,area_error=err)
            if t['background']:
                require(len(bodies)==1 and i==1,'ASSEMBLY_MODE')
                whole=sh.MultiLineString([z-origin for z in ink[root+'-CUT']+ink[root+'-BACK']])
                details.update(oracle157.check(step,[F[0],F[2],-F[1]],[[-1.e7,1.e7,level]],fills,whole))
                details.update(type='SECTION',paths=len(ink[root+'-CUT'])+len(ink[root+'-BACK']))
            else:require(not ink[root+'-BACK'],'EXTRA_REAR')
            result.append(details)
        origins.append(origin);bounds.append((lo/sc,hi/sc))
    P=np.array(t['faceframe'])[:2]@xyz+origins[0];Q=np.array(t['cutframe'])[:2]@xyz+origins[1]
    x,y=P/sc;lo,hi=bounds[0];bottom,top=bounds[1];X=Q[0]/sc
    if t.get('index_on_crop'):lo[0],hi[0]=125-t['crop']/sc,125+t['crop']/sc
    expected=[np.array([[lo[0]-5,y],[hi[0]+5,y]]),np.array([[x,y-3],[x,y+3]]),
              np.array([[X,bottom[1]-3],[X,top[1]+3]])]
    require(len(lines)==3 and all(any(near(line,other,.002) for other in lines) for line in expected),'CENTRELINE')
    require(all(on(doc,e) for e in doc.modelspace().query('DIMENSION')),'HIDDEN_DIMENSION')
    measures=dims(doc,f,allow_diameter=True)
    dia=[q for q in measures if q['diameter']]
    require(len(dia)==int(t['view']!='AUX'),'DIAMETER_COUNT')
    if dia:
        d=dia[0];r=t['radius']
        require(abs(d['amount']-2*r)<.00001 and d['axis']==0,'DIAMETER')
        for pt,sign in [(d['a'],-1),(d['b'],1)]:
            require(near(pt,Q+[r*sign,-t['witness']],.0015),'DIAMETER_WITNESS')
            require(traces.distance(sh.Point(pt-origins[1]))<.0016,'NO_GENERATOR')
    linear=[q for q in measures if not q['diameter']]
    for k in range(2):
        values=[q for q in linear if q['axis']==k]
        left,right=np.array(bounds[0])[:,k]*sc
        pick=right if P[k]-left<min(18*sc,(right-left)*.5) else left
        need= t['view']=='AUX' or (t['view']=='AXIAL' and abs(pick-P[k])/sc>=9-1.e-7)
        require(len(values)==int(need),'LOCATION_COUNT')
        if values:
            d=values[0];pair=[d['a'],d['b']]
            want=[left,right] if t['view']=='AUX' else sorted([pick,P[k]])
            require(near([pt[k] for pt in pair],want,.0015),'LOCATION_VALUE')
            if t['view']=='AXIAL':require(any(near(pt,P,.0015) for pt in pair),'LOCATION_ANCHOR')
            for pt in pair:
                if t['view']=='AXIAL' and near(pt,P,.0015):continue
                require(min(c.distance(sh.Point(pt-origins[0])) for c in reference)<.0017,'OFF_EDGE')
    return dict(views=result,dimensions=len(measures),paths=sum(r['paths'] for r in result),feature=t['id'],
                thin=t['thin'],body=t['body'],kind=t['kind'],approved=False)


def check(step,folder):
    req=read(folder/'request.json');p=folder/'1';n=p/'native';ck=read(p/'checks.json')
    doc=ezdxf.readfile(n/'readback.dxf')
    result=ink(step,req,doc)
    dimension_clearance(doc,read(n/'measured.json'))
    report=check_page(n,read(p/'proof.json'),True);leg=analyze(p)
    require(not leg['flags'],'TEXT')
    for k,q in [('dwg','sheet.dwg'),('readback','readback.dxf'),('pdf','sheet.pdf')]:
        require(ck[k+'_hash']==digest(n/q),'CHANGED')
    result['voids']=report.get('void_checks',[])
    result.update(source=digest(step),readback_sha256=ck['readback_hash'],
                  printed=report['plot']['visible_samples'],status='REVIEW',profile=req['profile'])
    return result
