"""Construction only. Downward cut arrows retain the back half V<=y, projected in U,-N."""
import numpy as np,shapely as sh
from draft_sources import require,projection,paths
from derive14 import load
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.gp import gp_Pnt

def resolved(body,direction,right,hidden=False):
    """Recover the visible 3D edge intervals before discretizing. 2D HLR can reduce an oblique ellipse to 14 chords."""
    from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_Sharp,HLRBRep_OutLine
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.gp import gp_Ax2,gp_Dir
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from derive14 import g
    from ifc_cut import grouped
    proj=HLRBRep_Algo();proj.Add(body)
    proj.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*direction),gp_Dir(*right))))
    proj.Update();proj.Hide()
    out=HLRBRep_HLRToShape(proj)
    frame=np.array([right,np.cross(direction,right)]).T
    rows=[]
    for kind in [HLRBRep_Sharp,HLRBRep_OutLine]:
        shape=out.CompoundOfEdges(kind,not hidden,True)
        if shape.IsNull():continue
        for edge in g.sub(shape,g.TopAbs_EDGE,g.TopoDS.Edge):
            curve=g.BRepAdaptor_Curve(edge)
            flat=GCPnts_QuasiUniformDeflection(curve,.0003)
            require(flat.IsDone(),'CURVE_NOT_RESOLVED')
            if flat.NbPoints()>1:
                xy=np.array([flat.Value(j).Coord() for j in range(1,flat.NbPoints()+1)])@frame
                rows.append(xy)
    return grouped(rows)

def make(file,views,meta):
    u,v,n=np.array(views[0]['frame'])
    y=meta['section_y']
    require(np.allclose(np.cross(u,v),n) and np.count_nonzero(v)==1,'CUT_FRAME')
    body,solids=load(file)
    require(len(solids)==1,'SINGLE_PART')
    lo,hi=np.array(meta['box']).reshape(2,3)+np.array([[-1],[1]])
    i=int(np.argmax(abs(v)))
    if v[i]>0:hi[i]=y
    else:lo[i]=-y
    op=BRepAlgoAPI_Common(body,BRepPrimAPI_MakeBox(gp_Pnt(*lo),gp_Pnt(*hi)).Shape())
    require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'CUT_SOLID_FAILED')
    # HLR of the retained volume, including occlusion of features behind the cut.
    projected=resolved(op.Shape(),v,u)
    q=views[3]
    rings=[];outline=[]
    for r in q['rings']:
        a=np.asarray(r['outer'])*[1,-1];b=[np.asarray(h)*[1,-1] for h in r['holes']]
        rings.append(dict(outer=a,holes=b))
        outline.extend([a]+b)
    edges=sh.union_all([sh.LineString(x) for x in outline])
    require(edges.difference(projected.buffer(.006)).length<.02,'CUT_EDGE_NOT_PROJECTED')
    # Preserve exact junctions at section edges. Drop coincident segments, not whole paths.
    rest=projected.difference(edges)
    from repair_views import lines
    behind=[]
    for c in lines(rest):
        if c.length<1.e-5 or c.difference(edges.buffer(.0012)).length<1.e-6:continue
        behind.append(np.array(c.coords))
    q.update(paths=outline+behind,rings=rings,tags=['CUT']*len(outline)+['BACK']*len(behind),
             proof=dict(fill=q['proof'],arrow='-V',axes='U,-N',back_paths=len(behind)))
    return views
