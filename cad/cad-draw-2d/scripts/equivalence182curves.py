"""Conic recovery by native drawing samples and STEP projection, never two endpoints alone."""
from functools import lru_cache
import math
import numpy as np
import shapely as sh
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.TopoDS import TopoDS
from geom190model import read_model,intervals
from geom190 import drawing_points, Support


@lru_cache(maxsize=24)
def ellipses(path,sha,axes):
    """Principal axes of actual circles under this view transform."""
    frame=np.array(axes).reshape(3,3)
    _,parents,*_=read_model(path,sha)
    rings={}
    for bucket in parents.values():
        for raw,k in bucket:
            if '.E' not in k:
                continue
            curve=BRepAdaptor_Curve(TopoDS.Edge(raw))
            if curve.GetType().name!='GeomAbs_Circle':
                continue
            circ=curve.Circle()
            cx=np.array(circ.Location().Coord())@frame[:2].T
            pos=circ.Position()
            h=np.array([pos.XDirection().Coord(),pos.YDirection().Coord()])@frame[:2].T*circ.Radius()
            gram=h.T@h
            eig,vec=np.linalg.eigh(gram)
            if eig[0]<=1.e-9 or eig[0]/eig[1]>.99999999:
                continue
            u=vec[:,1]
            a,b=np.sqrt(eig[::-1])
            v=np.array([-u[1],u[0]])
            key=tuple(np.round(np.r_[cx,gram.ravel()],7))
            rings.setdefault(key,[cx,np.stack((u*a,v*b)),[]])[2].append(k)
    return list(rings.values())


def _clock(pts,ctr,axes):
    v=(pts-ctr)@np.linalg.inv(axes)
    return np.unwrap(np.arctan2(v[:,1],v[:,0])),np.abs(np.linalg.norm(v,axis=1)-1)


def _ends(u,v):
    return min(max(np.linalg.norm(u[0]-v[0]),np.linalg.norm(u[-1]-v[-1])),
               max(np.linalg.norm(u[0]-v[-1]),np.linalg.norm(u[-1]-v[0])))


def _native_wires(view,mode):
    o=np.array(view['origin_mm'])
    s=view['scale']
    if not mode:
        return []
    return [(index,(np.array(q['points_mm'])-o)/s)
            for index,q in enumerate(mode.get('polylines',[]))
            if q.get('kind')=='arc' and q.get('hidden') is False and
            len(q.get('points_mm',[]))>=4]


def _conic(pts,raw,kind,rings,live,tol):
    # Check the full native tessellation against ONE projected conic.
    # Candidate circles with shared ends but different centres are rejected.
    eps=min(1.e-5,tol/250)
    candidates=[]
    for c,mat,parents in rings:
        a,b=np.linalg.norm(mat,axis=1)
        if not (0<b<a):
            continue
        angle,error=_clock(pts,c,mat)
        if np.max(error)*a>eps:
            continue
        if angle[-1]<angle[0]:
            angle=angle[::-1]
        steps=np.diff(angle)
        if np.any(steps<=1.e-9) or steps.max()>math.pi/3 or angle[-1]-angle[0]>math.tau+1.e-6:
            continue
        # A full ellipse or arc must have matching trimmed B-rep support
        # for its entire sweep. Native points alone can miss an occluded run.
        start,end=float(angle[0]),float(angle[-1])
        n=math.ceil((end-start)*math.sqrt(a/(8*.00015)))+1
        if n>200000:
            continue
        t=np.linspace(start,end,max(8,n))
        ideal=sh.LineString(np.c_[np.cos(t),np.sin(t)]@mat+c)
        source=[(owner,g) for owner,g in live if owner in parents]
        if not source:
            continue
        residual,owners=Support(source,min(tol/10,.001)).trace(ideal)
        if residual.length>min(tol/4,.001):
            continue
        if kind=='LWPOLYLINE':
            if len(raw)!=len(pts):
                continue
            if min(np.max(np.linalg.norm(raw-order,axis=1)) for order in (pts,pts[::-1]))>eps:
                continue
        elif kind=='ARC':
            # Keep over-tolerance arcs flagged on the original. Even a
            # correction candidate may not jump to the opposite branch.
            rawangle,rd=_clock(raw,c,mat)
            if rawangle[-1]<rawangle[0]:
                rawangle=rawangle[::-1]
            if (np.min(np.diff(rawangle))<=0 or
                    abs(rawangle[-1]-rawangle[0]-(end-start))*a>2*eps or
                    np.max(rd)*a>min(.25,.04*a)):
                continue
        else:
            continue
        curve=sh.LineString(raw)
        dev=sh.hausdorff_distance(curve,ideal,densify=.125)
        if abs(end-start-math.tau)<1.e-7:
            start,end=0.,math.tau
        ev=dict(edges=owners,centre_mm=c.tolist(),major_axis_mm=mat[0].tolist(),
                ratio=float(b/a),start=start,end=end,points=len(pts),
                max_native_radius_error_mm=float(np.max(error)*a),
                source_residual_mm=float(residual.length),deviation_estimate_mm=float(dev),
                deviation_method='symmetric Hausdorff, densified DXF and analytic chords',
                tessellation_sag_bound_mm=float(a*steps.max()**2/8))
        candidates.append((ev,ideal))
    if len(candidates)==1:
        return candidates[0]
    return None


def proofs(path,sha,doc,view,mode,tol,handles):
    if not mode or not handles:
        return {}
    native=_native_wires(view,mode)
    if not native:
        return {}
    axes=tuple(np.array(view['frame']).flat)
    rings=ellipses(path,sha,axes)
    live=[(k,sh.LineString(xy)) for k,_,xy in intervals(path,sha,axes)[0]]
    out={}
    for h in handles:
        e=doc.entitydb[h]
        kind=e.dxftype()
        if kind not in ('ARC','LWPOLYLINE') or e.dxf.layer!=view['layer']:
            continue
        xy=(drawing_points(e,view['mm_per_unit'])-view['origin_mm'])/view['scale']
        matches=[]
        for i,pts in native:
            if _ends(xy,pts)>min(1.e-5,tol/250):
                continue
            r=_conic(pts,xy,kind,rings,live,tol)
            if r:
                r[0].update(native_index=i,entity=h,primitive=kind,view=view['id'],
                            deviation_paper_mm=r[0]['deviation_estimate_mm']*view['scale'])
                matches.append(r)
        if len(matches)==1:
            out[h]=matches[0]
    # A native witness may never excuse a newly duplicated DXF curve.
    return {h:v for h,v in out.items() if sum(q[0]['native_index']==v[0]['native_index'] for q in out.values())==1}
