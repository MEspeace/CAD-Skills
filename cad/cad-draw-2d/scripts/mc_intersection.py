"""True intersection in model coordinates. All lengths below are mm."""
import numpy as np,math
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.GCPnts import GCPnts_QuasiUniformDeflection as Deflection
from OCP.gp import gp_Pln,gp_Dir,gp_Pnt
import mc_geo as geo
def section(solid,normal,level,u,v,sag=.001):
    normal=np.array(normal,float);normal=normal/np.linalg.norm(normal)
    u,v=np.array(u),np.array(v)
    if max(abs(normal@u),abs(normal@v),abs(u@v),abs(np.linalg.norm(u)-1),abs(np.linalg.norm(v)-1))>1e-6:raise ValueError("not a frame")
    op=BRepAlgoAPI_Section(solid,gp_Pln(gp_Pnt(*(normal*level)),gp_Dir(*normal)),False)
    op.Approximation(True);op.Build()
    if not op.IsDone():raise ValueError('section solver failed')
    result=[]
    for e in geo.sub(op.Shape(),geo.TopAbs_EDGE,geo.TopoDS.Edge):
        c=geo.BRepAdaptor_Curve(e)
        flat=Deflection(c,sag)
        if flat.IsDone() and flat.NbPoints()>1:
            p=np.array([flat.Value(i).Coord() for i in range(1,flat.NbPoints()+1)])
        else:raise ValueError("cannot flatten intersection")
        if np.linalg.norm(np.ptp(p,axis=0))>1e-6:result.append(p@np.array([u,v]).T)
    if not result:raise ValueError('plane does not intersect solid')
    return result
def tokens(paths,ids=None,prefix='E'):
    return [dict(id=str(ids[i]) if ids is not None else prefix+str(i+1),h=False,t='P',pts=np.round(p,7).tolist()) for i,p in enumerate(paths)]
