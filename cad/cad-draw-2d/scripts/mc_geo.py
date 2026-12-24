"""STEP B-rep and orthographic extraction. Lengths in mm."""
import numpy as np,math
from pathlib import Path
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.BRepAdaptor import BRepAdaptor_Surface,BRepAdaptor_Curve
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.GProp import GProp_GProps
from OCP.Bnd import Bnd_Box
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_FACE,TopAbs_EDGE,TopAbs_SOLID,TopAbs_REVERSED
from OCP.GeomAbs import GeomAbs_Cylinder,GeomAbs_Line,GeomAbs_Circle
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape
views={'XY':((0,0,1),(1,0,0)), 'XZ':((0,-1,0),(1,0,0)), 'YZ':((1,0,0),(0,1,0))}
def sub(shape,typ,cast):
    it=TopExp_Explorer(shape,typ)
    while it.More():
        yield cast(it.Current());it.Next()
def read(f):
    r=STEPControl_Reader()
    if r.ReadFile(str(f))!=IFSelect_RetDone or r.TransferRoots()<1:raise ValueError(f)
    sh=r.OneShape()
    solids=list(sub(sh,TopAbs_SOLID,TopoDS.Solid))
    if len(solids)!=1: raise ValueError('expected a single solid')
    return solids[0]
def bbox(sh):
    b=Bnd_Box();BRepBndLib.AddOptimal_s(sh,b,False,False);return [round(v,6) for v in (*b.CornerMin().Coord(),*b.CornerMax().Coord())]
def properties(sh):
    pr=GProp_GProps();BRepGProp.VolumeProperties_s(sh,pr);fs=[]
    for i,f in enumerate(sub(sh,TopAbs_FACE,TopoDS.Face),1):
        s=BRepAdaptor_Surface(f);typ=s.GetType()
        rec=dict(id='F'+str(i),type=typ.name.replace('GeomAbs_',''),box=bbox(f))
        if typ==GeomAbs_Cylinder:
            c=s.Cylinder();n=c.Axis().Direction()
            rec.update(axis=list(n.Coord()),point=list(c.Location().Coord()),diameter=2*c.Radius(),inside=f.Orientation()==TopAbs_REVERSED)
        fs.append(rec)
    return dict(mm3=pr.Mass(),box=bbox(sh),faces=fs)
def project(sh,view,*,orient=None,sag=None,tangents=True):
    axis,xx=orient if orient is not None else views[view]
    a=HLRBRep_Algo();a.Add(sh);a.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*axis),gp_Dir(*xx))));a.Update();a.Hide()
    out=HLRBRep_HLRToShape(a); edges=[]; seen=set()
    for fn,h in [(out.VCompound,False),(out.OutLineVCompound,False),(out.Rg1LineVCompound,False),(out.HCompound,True),(out.OutLineHCompound,True)]:
        if not tangents and fn==out.Rg1LineVCompound:continue
        result=fn()
        if result.IsNull():continue
        BRepLib.BuildCurves3d_s(result)
        for e in sub(result,TopAbs_EDGE,TopoDS.Edge):
            c=BRepAdaptor_Curve(e);a0,a1=c.FirstParameter(),c.LastParameter()
            def pt(u):return [float(v) for v in c.Value(u).Coord()[:2]]
            p,q=pt(a0),pt(a1)
            if not np.isfinite(p+q).all():raise ValueError('invalid edge')
            if c.GetType()==GeomAbs_Line:
                if math.dist(p,q)<.00001:continue
                tok=dict(t='L',p=p,q=q)
            elif c.GetType()==GeomAbs_Circle and abs(a1-a0-2*math.pi)<.00001:
                cc=c.Circle();tok=dict(t='C',p=list(cc.Location().Coord()[:2]),r=cc.Radius())
            else:
                n=33 if c.GetType()==GeomAbs_Circle else 49
                if sag is None:pts=[pt(a0+(a1-a0)*j/(n-1)) for j in range(n)]
                else:
                    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
                    flat=GCPnts_QuasiUniformDeflection(c,sag)
                    if not flat.IsDone():raise ValueError('projection discretization')
                    pts=[list(flat.Value(j).Coord()[:2]) for j in range(1,flat.NbPoints()+1)]
                    if len(pts)<2:continue
                tok=dict(t='P',pts=pts)
            sig=tuple(np.round(sorted([p,q])[0]+sorted([p,q])[1]+pt((a0+a1)/2),5))
            if sig in seen:continue
            seen.add(sig);tok.update(h=h,id=view+'-'+str(len(edges)+1));edges.append(tok)
    return stitch(edges)
def stitch(edges):
    # Join complementary circular arcs when their actual angular union covers 360°.
    from collections import defaultdict
    groups=defaultdict(list);result=[]
    for e in edges:
        if e['t']!='P' or len(e['pts'])<5:result.append(e);continue
        xy=np.array(e['pts']); p=xy[0]; q=xy[len(xy)//2];r=xy[-1]
        try:ctr=np.linalg.solve(np.array([q-p,r-p])*2,np.array([q@q-p@p,r@r-p@p]))
        except np.linalg.LinAlgError:result.append(e);continue
        dist=np.linalg.norm(xy-ctr,axis=1)
        if np.ptp(dist)>.00001 or dist[0]>1e5:result.append(e);continue
        angles=np.unwrap(np.arctan2(*(xy-ctr).T[::-1]))
        t=min(angles[0],angles[-1])%(2*math.pi);w=abs(angles[-1]-angles[0])
        groups[tuple(round(float(y),5) for y in [*ctr,dist[0]])].append((e,t,t+w))
    for key,members in groups.items():
        intervals=[]
        for e,lo,hi in members:
            intervals.append((lo,min(hi,math.tau)))
            if hi>math.tau:intervals.append((0,hi-math.tau))
        end=0
        for lo,hi in sorted(intervals):
            if lo>end+1e-5:break
            end=max(end,hi)
        if end>math.tau-1e-5 and len(set(e['h'] for e,a,b in members))==1:
            result.append(dict(t='C',p=list(key[:2]),r=key[2],id='+'.join(e['id'] for e,a,b in members),h=members[0][0]['h']))
        else:result.extend(e for e,a,b in members)
    return result
