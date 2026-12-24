"""Recover only proven, single-solid straight extrusions. Independent validation retains the original STEP."""
from pathlib import Path
import json,sys,math,hashlib
import numpy as np
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopAbs import TopAbs_FACE,TopAbs_SOLID,TopAbs_EDGE,TopAbs_WIRE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.TopExp import TopExp_Explorer
from OCP.BRepTools import BRepTools,BRepTools_WireExplorer
from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Circle,GeomAbs_Line
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Vec,gp_Trsf
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform

def check(ok,reason):
    if not ok:raise ValueError(reason)
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,indent=1),'utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def each(body,t):
    e=TopExp_Explorer(body,t)
    while e.More():
        yield e.Current();e.Next()
def solid(p):
    r=STEPControl_Reader()
    check(r.ReadFile(str(p))==IFSelect_RetDone and r.TransferRoots()>0,'STEP read')
    s=list(each(r.OneShape(),TopAbs_SOLID))
    check(len(s)==1 and BRepCheck_Analyzer(s[0]).IsValid(),'one valid solid required')
    return s[0]
def bounds(b):
    box=Bnd_Box();BRepBndLib.AddOptimal_s(b,box,False,False)
    return np.array([box.CornerMin().Coord(),box.CornerMax().Coord()])
def measure(b,volume=True):
    pr=GProp_GProps()
    if volume:BRepGProp.VolumeProperties_s(b,pr,1e-8,True,False)
    else:BRepGProp.SurfaceProperties_s(b,pr,1e-8)
    return abs(pr.Mass())
def delta(a,b):
    op=BRepAlgoAPI_Cut(a,b);check(op.IsDone(),'CSG failure')
    return measure(op.Shape())
def match(a,b):
    da,db=delta(a,b),delta(b,a)
    check(max(da,db)<max(.0005,measure(a)*1.e-7),'material changed '+str((da,db)))
    return [da,db]
def canon(b,trans):
    t=gp_Trsf();t.SetValues(*np.array(trans).reshape(-1).tolist())
    return BRepBuilderAPI_Transform(b,t,True).Shape()
def wire(w,f,M):
    e=BRepTools_WireExplorer(w,f);curves=[]
    while e.More():
        item=e.Current();c=BRepAdaptor_Curve(item)
        check(c.GetType() in (GeomAbs_Line,GeomAbs_Circle),'spline or ellipse needs alternative strategy')
        a,b=c.FirstParameter(),c.LastParameter()
        if item.Orientation()==TopAbs_REVERSED:a,b=b,a
        project=lambda p:np.round(M@np.r_[p.Coord(),1.],7)[:2].tolist()
        d=dict(kind='line',start=project(c.Value(a)),end=project(c.Value(b)))
        if c.GetType()==GeomAbs_Circle:
            d.update(kind='arc',mid=project(c.Value((a+b)/2)),center=project(c.Circle().Location()),diameter=round(2*c.Circle().Radius(),7),sweep=abs(a-b))
        curves.append(d);e.Next()
    check(curves,'empty wire')
    for a,b in zip(curves,curves[1:]+curves[:1]):
        check(np.linalg.norm(np.subtract(a['end'],b['start']))<1.e-5,'discontinuous loop')
        a['end']=b['start']
    r=curves[0]
    if all(c['kind']=='arc' and c['diameter']==r['diameter'] and c['center']==r['center'] for c in curves):
        check(abs(sum(c['sweep'] for c in curves)-math.tau)<1.e-6,'partial circle')
        return [dict(kind='circle',center=r['center'],diameter=r['diameter'])]
    return curves

def recover(file):
    b=solid(file);bb=bounds(b);parts=list(each(b,TopAbs_FACE));size=np.ptp(bb,axis=0)
    check(min(size)>.01 and max(size)<3000,'size limits')
    vol=measure(b);opts=[]
    for item in parts:
        f=TopoDS.Face(item);s=BRepAdaptor_Surface(f)
        if s.GetType()!=GeomAbs_Plane:continue
        normal=np.array(s.Plane().Axis().Direction().Coord())
        n=np.argmax(abs(normal));a=measure(f,False)
        if abs(normal[n])<.999999999 or abs(bounds(f)[0,n]-bb[0,n])>.00001:continue
        if abs(a*size[n]-vol)>max(.005,vol*1.e-6):continue
        opts.append((a,n,f))
    check(opts,'no constant-depth support face')
    a,n,f=max(opts,key=lambda x:x[0])
    u=max([i for i in range(3) if i!=n],key=lambda i:size[i])
    x,z=np.eye(3)[u],np.eye(3)[n];A=np.array([x,np.cross(z,x),z])
    origin=bb.mean(axis=0);origin[n]=bb[0,n]
    trans=np.column_stack([A,-A@origin])
    ext=BRepTools.OuterWire_s(f)
    outline=wire(ext,f,trans)
    holes=[];openings=[]
    for w in each(f,TopAbs_WIRE):
        if w.IsSame(ext):continue
        path=wire(TopoDS.Wire(w),f,trans)
        if len(path)==1 and path[0]['kind']=='circle':holes.append(path[0])
        else:openings.append(path)
    holes.sort(key=lambda h:(h['diameter'],*h['center']))
    d=float(size[n]);sketch=BRepPrimAPI_MakePrism(f,gp_Vec(*(z*d))).Shape()
    check(BRepCheck_Analyzer(sketch).IsValid(),'invalid sweep')
    proof=match(b,sketch)
    L,W,H=np.round(abs(A)@size,6)
    check(H>.15,'too thin')
    return dict(extent=[L,W,H],area=a,volume=vol,faces=len(parts),outline=outline,holes=holes,openings=openings,coordinates=trans.tolist(),
                agreement=proof,sha256=sha(file),thick=H,edit=round(H*1.15,5))

if __name__=='__main__':
    folder=Path(sys.argv[1]);dst=Path(sys.argv[2]);dst.mkdir(exist_ok=True,parents=True)
    for p in folder.glob('*.step'):
        try:
            d=recover(p)
            save(dst/(p.stem+'.json'),d)
            print(p.stem,'ok',d['extent'],d['faces'],len(d['outline']),len(d['holes']),len(d['openings']),flush=True)
        except Exception as e:print(p.stem,'hold',str(e)[:72],flush=True)
