"""Additional evidence for native readbacks, before geometric unions lose multiplicity.
The HLR kernel is shared with the writer. File reader, sampling, masks and comparisons are separate.
"""
import numpy as np,shapely as sh
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_OutLine,HLRBRep_Sharp
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from oracle156 import _shapes
from audit156 import poly


def require(ok,message):
    if not ok:raise ValueError('LINE170_'+message)


def unique(doc):
    seen=set()
    for e in doc.modelspace():
        layer=e.dxf.layer
        if not layer.startswith('V'):continue
        require(layer in ('V01','V02','V03','V01-HID','V02-HID','V03-HID','V04-CUT','V04-BACK'),'LAYER')
        curve=sh.LineString(poly(e))
        key=(layer,sh.normalize(sh.set_precision(curve,1.e-8)).wkb)
        require(key not in seen,'OVERPRINT '+layer+' '+e.dxf.handle)
        seen.add(key)
    return len(seen)


def behind(body,frame):
    u,v,n=frame
    p=HLRBRep_Algo();p.Add(body)
    p.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*n),gp_Dir(*u))))
    p.Update();p.Hide()
    view=HLRBRep_HLRToShape(p);out=[]
    for category in (HLRBRep_OutLine,HLRBRep_Sharp):
        edges=view.CompoundOfEdges(category,False,True)
        if edges.IsNull():continue
        for edge in _shapes(edges,TopAbs_EDGE):
            points=GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(TopoDS.Edge(edge)),.00019)
            require(points.IsDone(),'UNCERTAIN_CURVE')
            if points.NbPoints()<2:continue
            xyz=np.array([points.Value(i+1).Coord() for i in range(points.NbPoints())])
            line=sh.LineString(xyz@frame[:2].T)
            if line.length>.002:out.append(line)
    return sh.union_all(out)


def support(line,reference,tag,tolerance=.009):
    if line.is_empty:return 0.
    # Buffer only the pieces near an uncovered segment, avoiding huge full-sheet buffers.
    candidates=list(sh.get_parts(reference));idx=sh.STRtree(candidates)
    worst=0.
    for part in sh.get_parts(line):
        if part.length<=.002:continue
        near=idx.query(part,predicate='dwithin',distance=tolerance)
        gap=part.difference(sh.union_all(sh.buffer([candidates[j] for j in near],tolerance)))
        size=max((g.length for g in sh.get_parts(gap)),default=0.)
        worst=max(worst,size)
        require(size<=.012,tag+' gap_mm=%.6f'%size+' bounds='+str(tuple(round(x,4) for x in gap.bounds)))
    return worst


def check(step,doc,frames,origins,f,shown):
    reader=STEPControl_Reader()
    require(reader.ReadFile(str(step))==IFSelect_RetDone and reader.TransferRoots()>0,'SOURCE')
    data=[]
    for j,frame in enumerate(frames):
        layer='V%02d-HID'%(j+1)
        hidden=sh.union_all([sh.LineString(poly(e)*f-origins[j]) for e in doc.modelspace() if e.dxf.layer==layer])
        src=behind(reader.OneShape(),frame)
        missing=support(src,sh.union_all([hidden,shown[j]]),'MISSING '+layer)
        extra=support(hidden,src,'EXTRA '+layer)
        data.append(dict(layer=layer,observed_mm=hidden.length,occluded_mm=src.length,
                         longest_missing_mm=missing,longest_extra_mm=extra))
    return data
