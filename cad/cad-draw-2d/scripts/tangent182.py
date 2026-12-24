"""Projection generator for explicit G1 line policies only. Check with an independent edge interval ledger."""
import numpy as np,shapely as sh
from derive14 import g
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_Rg1Line,HLRBRep_Sharp
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

def tangent_edges(body,v):
    frame=np.asarray(v['frame']);u,_,n=frame
    p=HLRBRep_Algo();p.Add(body);p.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*n),gp_Dir(*u))));p.Update();p.Hide()
    src=HLRBRep_HLRToShape(p)
    for kind,tag in ((HLRBRep_Rg1Line,'tangency'),(HLRBRep_Sharp,'sharp')):
        shape=src.CompoundOfEdges(kind,True,True)
        if shape.IsNull():continue
        for i,e in enumerate(g.sub(shape,g.TopAbs_EDGE,g.TopoDS.Edge)):
            curve=g.BRepAdaptor_Curve(e);flat=GCPnts_QuasiUniformDeflection(curve,.0003)
            if not flat.IsDone():raise RuntimeError('TANGENT_UNRESOLVED')
            if flat.NbPoints()<2:continue
            xyz=np.array([flat.Value(j).Coord() for j in range(1,flat.NbPoints()+1)])
            points=(xyz@frame[:2].T*v['scale']+v['origin_mm'])/v['mm_per_unit']
            if np.ptp(points,0).max()>.0001:yield tag,i,points,xyz,curve.GetType().name

def tangencies(body,geo,v):
    # Exclude RG-N seams and Rg1 intervals entirely covered by visible sharp strokes.
    visible=sh.union_all([sh.LineString(a) for a in geo[v['layer']]])
    support=visible.buffer(.001/v['mm_per_unit']);traces=[];witness=[]
    for tag,i,pts,xyz,typ in tangent_edges(body,v):
        if tag!='tangency':continue
        curve=sh.LineString(pts)
        if curve.difference(support).length<.0001/v['mm_per_unit']:continue
        traces.append(pts);witness.append(dict(index=i,kind=typ,starts=xyz[0].tolist(),ends=xyz[-1].tolist()))
    if not traces:raise ValueError('NO_TANGENCY')
    return traces,witness
