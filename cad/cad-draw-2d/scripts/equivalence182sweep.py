"""Adjudicate OCC grazing-edge classification by an independent B-rep visibility sweep."""
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Pnt,gp_Dir,gp_Vec,gp_Lin
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from geom190model import read_model,refs


def _same_ends(a,b,eps):
    return np.max(abs(a-b))<eps or np.max(abs(a-b[::-1]))<eps


def sweep_proof(path,sha,frame,view,mode,curve,hidden,tol):
    if not mode or mode['show_hidden'] or mode.get('error') or len(curve.coords)!=2:
        return None
    points=np.array(curve.coords)
    eps=min(1.e-6,tol/100)
    match=[k for k,q in enumerate(mode['polylines']) if not q['hidden'] and q['kind']=='polyline'
           and len(q['points_mm'])==2 and
           _same_ends((np.asarray(q['points_mm'])-view['origin_mm'])/view['scale'],points,eps)]
    if len(match)!=1:
        return None
    body,index,solids,faces,edges,*_=read_model(path,sha)
    possible=set()
    for parent,_,line,kind in hidden:
        if parent in edges and kind=='REQUIRED' and len(line.coords)==2 and _same_ends(
                np.array(line.coords),points,eps):
            possible.add(parent)
    if len(possible)!=1:
        return None
    owner=possible.pop()
    e=edges[owner]
    if e['curve']!='Line' or len(e['vertices'])!=2 or len(set(e['faces']))!=2:
        return None
    xyz=np.array([x[1] for x in e['vertices']])
    if not _same_ends(xyz@frame[:2].T,points,eps):
        return None
    a,b=xyz
    normal=frame[2]
    cosines=[]
    for fid in e['faces']:
        f=faces[fid]
        if f['surface']!='Plane':
            return None
        raw=next(v for bucket in index.values() for v,k in bucket if k==fid)
        cosines.append(float(np.array(f['axis'])@normal)*(-1 if raw.Orientation()==TopAbs_REVERSED else 1))
    # One genuine, almost edge-on front plane and a back plane are required.
    if not (1.e-5<max(cosines)<.001 and min(cosines)<-.01):
        return None
    boxes=np.array([s['bounds_mm'] for s in solids.values()]).reshape((-1,2,3))
    distance=float(np.linalg.norm(boxes[:,1].max(0)-boxes[:,0].min(0))+1.)
    line=BRepBuilderAPI_MakeEdge(gp_Pnt(*a),gp_Pnt(*b)).Edge()
    curtain=BRepPrimAPI_MakePrism(line,gp_Vec(*(normal*distance))).Shape()
    common=BRepAlgoAPI_Common(body,curtain)
    if (not common.IsDone() or not BRepCheck_Analyzer(common.Shape()).IsValid() or
            any(True for _ in refs(common.Shape(),TopAbs_FACE))):
        return None
    ray=IntCurvesFace_ShapeIntersector()
    ray.Load(body,1.e-8)
    for u in (.01,.25,.5,.75,.99):
        ray.Perform(gp_Lin(gp_Pnt(*(a+(b-a)*u)),gp_Dir(*normal)),1.e-6,distance)
        if not ray.IsDone() or ray.NbPnt()!=0:
            return None
    return dict(edge=owner,native_index=match[0],adjacent_planes=e['faces'],outward_cosines=cosines,
                ray_blockers=[0]*5,sweep_face_intersections=0,sweep_length_mm=distance,
                endpoint_tolerance_mm=eps,occ_hlr='concealed',native='visible')
