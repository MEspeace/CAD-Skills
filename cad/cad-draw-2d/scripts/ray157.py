"""Optional conservative recovery of original model edges missed by HLR.
No verifier, comparison error, fault coordinates or expected linework is an input."""
from collections import defaultdict
import numpy as np, shapely as sh
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve2d,BRepAdaptor_Surface,BRepAdaptor_Curve
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Pnt,gp_Lin,gp_Dir
from derive14 import g
from draft_sources import require

def candidates(solid):
    sides=defaultdict(list)
    for face in g.sub(solid,g.TopAbs_FACE,g.TopoDS.Face):
        for e in g.sub(face,g.TopAbs_EDGE,g.TopoDS.Edge):
            if not BRep_Tool.Degenerated_s(e):sides[hash(e)].append((face,e))
    for pair in sides.values():
        if len(pair)!=2 or pair[0][0].IsSame(pair[1][0]):continue
        edge=pair[0][1];curve=BRepAdaptor_Curve(edge)
        if not (edge.IsSame(pair[1][1]) and BRep_Tool.SameParameter_s(edge)):continue
        normals=[]
        for face,e in pair:
            uv=BRepAdaptor_Curve2d(e,face);sf=BRepAdaptor_Surface(face)
            normals.append((uv,sf,-1 if face.Orientation()==g.TopAbs_REVERSED else 1))
        yield curve,normals

def reinforce(solids,frame,bands,existing,material):
    # Sample source curves only in the uncovered image. Verify every short interval
    # by the analytic adjacent normals and a ray through all assembly bodies.
    u,v,n=frame;M=np.array([u,-n,v])
    raytests=[]
    for b in solids:
        tool=IntCurvesFace_ShapeIntersector();tool.Load(b,1.e-7);raytests.append(tool)
    shadow=sh.union_all(material)
    coverage=existing.buffer(.0015,quad_segs=4); sh.prepare(coverage)
    sh.prepare(shadow);extra=[];tested=0
    for b in solids:
        ext=np.array(g.bbox(b)).reshape(2,3)@M[:2].T
        for curve,normals in candidates(b):
            flat=GCPnts_QuasiUniformDeflection(curve,.0004)
            require(flat.IsDone(),'EDGE_SAMPLING')
            pts=np.asarray([flat.Value(i+1).Coord() for i in range(flat.NbPoints())])@M.T
            if len(pts)<2 or np.max(np.ptp(pts[:,:2],axis=0))<.01:continue
            if sh.covers(coverage,sh.LineString(pts[:,:2])):continue
            def visible(t,q,y):
                nonlocal tested
                tested+=1
                if tested>650000:raise ValueError('RAY_BUDGET')
                if q[2]>y+.00001:return False
                ns=[]
                for uv,sf,sign in normals:
                    prop=BRepLProp_SLProps(sf,*uv.Value(t).Coord(),1,1.e-9)
                    if not prop.IsNormalDefined():return False
                    ns.append(np.array(prop.Normal().Coord())*sign)
                tangent_support=np.min(abs(ext-q[:2]))<.000002 and max(abs(x@v) for x in ns)<1e-5
                if not tangent_support and (np.dot(*ns)>.99998 or max(x@v for x in ns)<1.e-5):return False
                line=gp_Lin(gp_Pnt(*(q@M)),gp_Dir(*v))
                if y-q[2]>.0001:
                    for obj in raytests:
                        obj.Perform(line,.00008,float(y-q[2]))
                        require(obj.IsDone(),'OCCLUSION_UNVERIFIED')
                        if obj.NbPnt():return False
                return True
            # Intervals are further subdivided in projected length, not parameter length.
            for j,(a,c) in enumerate(zip(pts,pts[1:])):
                length=np.linalg.norm(c[:2]-a[:2])
                if length<1.e-6:continue
                if sh.covers(coverage,sh.LineString([a[:2],c[:2]])):continue
                count=max(1,int(np.ceil(length/.008)))
                ts=np.linspace(flat.Parameter(j+1),flat.Parameter(j+2),count+1)
                xyz=np.array([curve.Value(t).Coord() for t in ts])@M.T
                mid=(xyz[1:]+xyz[:-1])/2
                include=~(sh.contains_xy(shadow,mid[:,0],mid[:,1])|sh.contains_xy(coverage,mid[:,0],mid[:,1]))
                for left,right,station in bands:
                    valid=include & (mid[:,0]>left) & (mid[:,0]<right) & (mid[:,2]<station+.00001)
                    ii=np.flatnonzero(valid)
                    for i in ii:
                        if not visible((ts[i]+ts[i+1])/2,mid[i],station):valid[i]=False
                    changes=np.diff(np.r_[False,valid,False].astype(int))
                    for start,end in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)):
                        q=sh.LineString(xyz[start:end+1,:2])
                        if q.length>.0002:extra.append(q)
    if not extra:return [],tested
    from repair_views import lines
    result=sh.line_merge(sh.union_all(extra,grid_size=.00001)).simplify(.0001)
    return [np.array(x.coords) for x in lines(result) if x.length>.0002],tested

def supports(solids,frame,bands,original):
    """Exact apparent contour of a torus on a global support plane.

    This only applies where the axial direction is the screen vertical and
    the whole circular trace belongs to the interior of one untrimmed UV band.
    The extremum then belongs to the envelope even when the depth ray grazes it.
    """
    from OCP.GeomAbs import GeomAbs_Torus
    from OCP.BRepTools import BRepTools
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN,TopAbs_WIRE
    import math
    from repair_views import lines
    u,v,n=frame
    full=np.array([g.bbox(b) for b in solids]).reshape(-1,3)@(-n)
    bounds=np.array([min(full),max(full)])
    out=[]
    for body in solids:
        for face in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face):
            s=BRepAdaptor_Surface(face)
            if s.GetType()!=GeomAbs_Torus:continue
            tor=s.Torus()
            if abs(abs(n@tor.Axis().Direction().Coord())-1)>1e-9:continue
            if abs(s.LastUParameter()-s.FirstUParameter()-2*math.pi)>1e-7:continue
            if len(list(g.sub(face, TopAbs_WIRE,g.TopoDS.Wire)))!=1:continue
            for j in range(-4,6):
                t=(j+.5)*math.pi
                if not s.FirstVParameter()+1e-5<t<s.LastVParameter()-1e-5:continue
                z=-n@np.array(s.Value(s.FirstUParameter(),t).Coord())
                if np.min(abs(bounds-z))>.000002:continue
                if not all(BRepClass_FaceClassifier(face,gp_Pnt2d(x,t),1.e-8).State()==TopAbs_IN for x in np.linspace(s.FirstUParameter(),s.LastUParameter(),99)[1:-1]):continue
                center=tor.Location().Coord()
                for a,b,y in bands:
                    # Retention V<=y. A trace is supported if either branch survives.
                    dy=min(0.,y-v@center)
                    if dy<=-tor.MajorRadius():continue
                    extent=math.sqrt(max(0.,tor.MajorRadius()**2-dy**2))
                    left,right=max(a,u@center-extent),min(b,u@center+extent)
                    if right>left:out.append(sh.LineString([(left,z),(right,z)]))
    if not out:return []
    return [np.array(q.coords) for q in lines(sh.union_all(out).difference(original.buffer(.0003))) if q.length>.0001]

def resolve_front(body,axis,right):
    """Reclassify HLR candidate intervals if another face occludes their original depth.
    Keep the rejected portions in the hidden-edge stream. Only a hit well in front
    of the candidate qualifies. The independent mesh still checks the final visible set.
    """
    from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_Sharp,HLRBRep_OutLine
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.gp import gp_Ax2
    from ifc_cut import grouped
    import math
    hlr=HLRBRep_Algo();hlr.Add(body)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*axis),gp_Dir(*right))))
    hlr.Update();hlr.Hide()
    out=HLRBRep_HLRToShape(hlr)
    eye=gp_Dir(*axis)
    matrix=np.array([right,np.cross(axis,right)]).T
    sx=IntCurvesFace_ShapeIntersector();sx.Load(body,1.e-7)
    end=float(np.max(np.array(g.bbox(body)).reshape(2,3)@axis)+.5)
    budget=300000;steps=0
    def occluded(t):
        nonlocal steps
        pt=curve.Value(t);steps+=1
        require(steps<=budget,'ORTHO_RAY_BUDGET')
        sx.Perform(gp_Lin(pt,eye),.004,end-axis@pt.Coord())
        require(sx.IsDone(),'RAY_QUERY_FAILED')
        return int(sx.NbPnt()>0)
    rows=[[],[]]
    for kind in [HLRBRep_Sharp,HLRBRep_OutLine]:
        shape=out.CompoundOfEdges(kind,True,True)
        if shape.IsNull():continue
        for edge in g.sub(shape,g.TopAbs_EDGE,g.TopoDS.Edge):
            curve=BRepAdaptor_Curve(edge)
            flat=GCPnts_QuasiUniformDeflection(curve,.00025)
            require(flat.IsDone(),'EDGE_NOT_SAMPLED')
            if flat.NbPoints()<2:continue
            samples=[]
            for j in range(1,flat.NbPoints()):
                length=flat.Value(j).Distance(flat.Value(j+1))
                samples.extend(np.linspace(flat.Parameter(j),flat.Parameter(j+1),max(2,math.ceil(length/.14)+1))[:-1])
            samples.append(flat.Parameter(flat.NbPoints()))
            ts=np.array(samples)
            states=np.array([occluded(t) for t in (ts[:-1]+ts[1:])*.5])
            cuts=np.r_[0,np.flatnonzero(np.diff(states))+1,len(states)]
            for edge_id in cuts[1:-1]:
                a=(ts[edge_id-1]+ts[edge_id])/2;b=(ts[edge_id]+ts[edge_id+1])/2
                for _ in range(11):
                    m=(a+b)/2
                    if occluded(m)==states[edge_id-1]:a=m
                    else:b=m
                ts[edge_id]=(a+b)/2
            for i,j in zip(cuts,cuts[1:]):
                pts=np.array([curve.Value(t).Coord() for t in ts[i:j+1]])@matrix
                if np.ptp(pts,axis=0).max()>.00001:rows[states[i]].append(pts)
    return grouped(rows[0]),grouped(rows[1]),steps
