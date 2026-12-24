"""Geometry-only STEP to candidate features. No brief, original recipe or external feature names are required."""
from pathlib import Path
import json, math, sys, hashlib, re
import numpy as np
from collections import defaultdict
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_FORWARD
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'sw/v157'))
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
from recover import each,check,bounds,measure,read,sha,canon,wire,recover,match,TopAbs_FACE,TopAbs_WIRE,TopAbs_REVERSED,TopoDS,BRepAdaptor_Surface,BRepTools,BRepCheck_Analyzer,GeomAbs_Plane
from derive14 import load
import brief161model, tempfile

EPS=1e-5
def close(x,y):
    return abs(x-y)<EPS

def cyl(x,y,z,d,h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),d/2,h).Shape()

def axial(s):
    """Find complete vertical cylindrical spans from oriented faces. Partial arcs are for slots only."""
    groups=defaultdict(list)
    for face in each(s,TopAbs_FACE):
        f=TopoDS.Face(face);a=BRepAdaptor_Surface(f)
        if a.GetType()==GeomAbs_Plane:continue
        check(a.GetType()==GeomAbs_Cylinder,'unsupported surface')
        c=a.Cylinder();normal=c.Axis().Direction()
        check(abs(normal.Z())>1-1e-10,'oblique face')
        x,y,_=c.Location().Coord();u,v=bounds(f)[:,2]
        key=(f.Orientation()==TopAbs_REVERSED,*[round(float(t),7) for t in [x,y,c.Radius()*2,u,v]])
        groups[key].append(float(a.LastUParameter()-a.FirstUParameter()))
    return [list(k) for k,values in groups.items() if close(sum(values),math.tau)]

def plate(s):
    lo,hi=bounds(s)
    check(np.allclose(lo,0,atol=EPS),'stock origin')
    h=float(hi[2]);features=[];rows=defaultdict(list)
    check(np.min(hi)>.1 and np.max(hi)<4000,'stock size')
    for inward,x,y,d,b,t in axial(s):
        check(inward,'external boss unsupported')
        rows[(x,y)].append((b,t,d))
    for (x,y),g in sorted(rows.items()):
        g.sort();b,t,d=g[0]
        if len(g)==1:
            check(close(t,h),'bottom opening')
            cut=dict(kind='through' if close(b,0) else 'blind',a=d,b=None,depth=h-b)
        else:
            check(len(g)==2 and close(b,0) and close(t,g[1][0]) and close(g[1][1],h) and d<g[1][2],'counterbore ambiguity')
            cut=dict(kind='counterbore',a=d,b=g[1][2],depth=h-t)
        features.append(dict(cut,x=x,y=y))
    for face in each(s,TopAbs_FACE):
        f=TopoDS.Face(face);surf=BRepAdaptor_Surface(f)
        if surf.GetType()!=GeomAbs_Plane or not np.allclose(bounds(f)[:,2],h,atol=EPS):continue
        outer=BRepTools.OuterWire_s(f)
        for w in each(f,TopAbs_WIRE):
            if w.IsSame(outer):continue
            shape=wire(TopoDS.Wire(w),f,np.eye(4)[:3])
            if len(shape)==1 and shape[0]['kind']=='circle':continue
            arcs=[z for z in shape if z['kind']=='arc']
            check(len(arcs)==2 and len(shape)==4 and all(close(z['sweep'],math.pi) for z in arcs),'non-slot inner loop')
            p,q=[np.array(z['center']) for z in arcs];a,b=[z['diameter'] for z in arcs];u,v=np.abs(q-p)
            check(close(a,b) and min(u,v)<EPS and max(u,v)>EPS,'oblique/unequal slot')
            x,y=(p+q)/2
            features.append(dict(kind='slot_x' if u>v else 'slot_y',x=float(x),y=float(y),a=float(max(u,v)+a),b=b,depth=h))
    check(features,'no supported drilling')
    for i,cut in enumerate(features):cut['id']='P%02d'%(i+1)
    req=dict(stock_mm=hi.tolist(),features=features)
    with tempfile.TemporaryDirectory(prefix='step-proof-') as tmp:
        replica=brief161model.model(req,Path(tmp)/'proof.step')
    proof=match(s,replica)
    return dict(kind='plate',offset=[0,0,h],stock_mm=hi.tolist(),operations=features,delta_mm3=proof)

def spindle(s):
    faces=axial(s);lo,hi=bounds(s);h=float(hi[2]-lo[2])
    check(len(faces)==2 and h>.1,'unknown component')
    faces.sort(key=lambda v:(v[0],v[4]))
    (_,x,y,d,z,t),(inside,a,b,other,p,q)=faces
    check(not faces[0][0] and close(x,a) and close(y,b) and close(z,lo[2]) and close(q,hi[2]),'non-concentric')
    if inside:
        check(close(p,z) and close(q,t) and d>other,'sleeve geometry')
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        replica=BRepAlgoAPI_Cut(cyl(x,y,z,d,h),cyl(x,y,z-1,other,h+2)).Shape()
    else:
        check(close(p,t) and d<other,'non-stepped spindle')
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
        replica=BRepAlgoAPI_Fuse(cyl(x,y,z,d,t-z),cyl(x,y,t,other,q-p)).Shape()
    return dict(kind='sleeve' if inside else 'pin',offset=[x,y,q],height=h,d=d,other=other,head=q-p,delta_mm3=match(s,replica))

def retain_curve_precision(s,profile):
    """Replace rounded plotting coordinates with the original independent curve evaluations."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    matrix=np.array(profile['coordinates']);segments=[]
    for face in each(s,TopAbs_FACE):
        f=TopoDS.Face(face)
        for edge in each(f,TopAbs_EDGE):
            curve=BRepAdaptor_Curve(TopoDS.Edge(edge))
            a,b=curve.FirstParameter(),curve.LastParameter()
            xyz=np.array([(matrix@np.r_[curve.Value(t).Coord(),1.]) for t in (a,(a+b)/2,b)])
            if np.abs(xyz[:,2]).max()<1.e-7:segments.append(xyz[:,:2])
    if not segments:raise ValueError('unresolved profile support')
    for loop in [profile['outline'],*profile['openings']]:
        for item in loop:
            if item['kind']=='circle':continue
            matched=[]
            for line in segments:
                for candidate in (line,line[::-1]):
                    if not np.allclose(candidate[[0,2]], [item['start'],item['end']],rtol=0,atol=1.e-7):continue
                    if 'mid' in item and not np.allclose(candidate[1],item['mid'],rtol=0,atol=1.e-7):continue
                    matched.append(candidate)
            check(matched and all(np.allclose(matched[0],row,rtol=0,atol=1.e-9) for row in matched),'ambiguous source edge')
            item['start']=matched[0][0].tolist();item['end']=matched[0][2].tolist()
            if 'mid' in item:item['mid']=matched[0][1].tolist()
        for prev,nxt in zip(loop,loop[1:]+loop[:1]):
            if 'start' in nxt:
                check(np.linalg.norm(np.subtract(prev['end'],nxt['start']))<1.e-7,'disconnected edge')
                prev['end']=nxt['start']

def plan(file,name,profile='CN-M',angle='first'):
    file=Path(file);before=sha(file)
    check(re.fullmatch('[A-Za-z][A-Za-z0-9]{0,15}',name),'name')
    scene,bodies=load(file)
    check(0<len(bodies)<=20 and BRepCheck_Analyzer(scene).IsValid(),'body count or validity')
    rows=[]
    for i,s in enumerate(bodies):
        for b in bodies[:i]:
            op=BRepAlgoAPI_Common(s,b)
            check(op.IsDone() and measure(op.Shape())<1.e-5,'interference')
    for i,s in enumerate(bodies):
        try:part=spindle(s)
        except ValueError:
            try:part=plate(s)
            except ValueError:
                check(len(bodies)==1,'unrecognized assembly member')
                sp=recover(file);retain_curve_precision(s,sp);sp.update(id=name,profile=profile,projection=angle,scale=1,editDia=(sp['holes'][0]['diameter']+.1 if sp['holes'] else 0))
                part=dict(kind='profile',offset=[0,0,0],profile=sp,stock_mm=sp['extent'],delta_mm3=sp['agreement'])
        part.update(id=name+'P%02d'%(i+1),body=i+1,volume_mm3=measure(s))
        rows.append(part)
    if len(rows)>1:
        check(sum(p['kind']=='plate' for p in rows)==1,'ambiguous anchor')
        rows.sort(key=lambda p:p['kind']!='plate')
        for p in rows[1:]:
            mates=[cut for cut in rows[0]['operations'] if cut['kind']=='through' and close(cut['x'],p['offset'][0]) and close(cut['y'],p['offset'][1]) and close(cut['a'],p['d'] if p['kind']=='pin' else p['other'])]
            check(len(mates)==1,'unproven placement')
            p['anchor']=mates[0]['id']
    check(before==sha(file),'source changed')
    return dict(schema='step-tree/1',id=name,source=before,units='mm',profile=profile,projection=angle,parts=rows,
                historical_order='unknown',nominal_only=True,approved=False)

if __name__=='__main__':
    source,name,dest=sys.argv[1:4];result=plan(source,name,*sys.argv[4:])
    with Path(dest).open('x',encoding='utf8') as f:json.dump(result,f,allow_nan=False,ensure_ascii=False,indent=1)
    print(name,[p['kind'] for p in result['parts']])
