"""Read-only diagnostic of same-parameter warnings.
Compare an exact 3D edge and the independently lifted trim curve as point sets.
The nearest-point routine uses a bounded grid plus local minimisation in both
directions. It never calls point-to-face distance: that could hit the 3D edge.
"""
from pathlib import Path
from collections import defaultdict
import argparse,json,hashlib,math
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCP.TopoDS import TopoDS
from oracle156 import _solid,_shapes

def _normalized(curve,lo,hi):
    return lambda s:np.array(curve(lo+s*(hi-lo)),float)

def _grid(fun,n=512):
    nodes=np.linspace(0.,1.,n+1)
    return nodes,np.array([fun(t) for t in nodes])

def _nearest(x,fun,grid,s):
    t,p=grid
    d=((p-x)**2).sum(1)
    # Search all local grid minima including the two endpoint neighborhoods.
    minima=np.flatnonzero((d<=np.r_[np.inf,d[:-1]])&(d<=np.r_[d[1:],np.inf]))
    def loss(z):
        b=fun(float(z))-x
        return float(b@b)
    options=[(loss(s),s),(loss(0.),0.),(loss(1.),1.)]
    for a in minima:
        l=t[max(0,a-1)];h=t[min(a+1,len(t)-1)]
        left=h-(h-l)*.6180339887498949;right=l+(h-l)*.6180339887498949
        fl,fr=loss(left),loss(right)
        for _ in range(44):
            if fl<fr:
                h,right,fr=right,left,fl
                left=h-(h-l)*.6180339887498949;fl=loss(left)
            else:
                l,left,fl=left,right,fr
                right=l+(h-l)*.6180339887498949;fr=loss(right)
        options.extend([(fl,float(left)),(fr,float(right)),(float(d[a]),float(t[a]))])
    best,z=min(options)
    return math.sqrt(best),z

def _diagnose(face,edge,count=129):
    ad=BRepAdaptor_Curve(edge);surface=BRep_Tool.Surface_s(face)
    start,end=ad.FirstParameter(),ad.LastParameter()
    pcurve=BRep_Tool.CurveOnSurface_s(edge,face,0.,0.)
    if pcurve is None or not BRep_Tool.SameParameter_s(edge):
        raise ValueError('DIAGNOSTIC_NO_COMMON_RANGE')
    x=_normalized(lambda t:ad.Value(t).Coord(),start,end)
    y=_normalized(lambda t:surface.Value(*pcurve.Value(t).Coord()).Coord(),start,end)
    tol=float(BRep_Tool.Tolerance_s(edge));gate=min(.01,max(.00001,1.5*tol))
    triggered=[i for i,s in enumerate(np.linspace(0.,1.,5)) if np.linalg.norm(x(s)-y(s))>gate]
    if not triggered:return None
    gx,gy=_grid(x),_grid(y)
    rows=[]
    for i,s in enumerate(np.linspace(0.,1.,count)):
        p=x(s);q=y(s)
        gap,z=_nearest(p,y,gy,s);back,w=_nearest(q,x,gx,s)
        a=float(np.linalg.norm(q-p))
        delta=x(min(1.,s+1.e-6))-x(max(0.,s-1.e-6))
        norm=float(np.linalg.norm(delta))
        tangent=float(abs((q-p)@delta)/norm) if norm>0. else 0.
        residual=math.sqrt(max(0.,a*a-tangent*tangent))
        rows.append(dict(s=float(s),world_mm=p.tolist(),support_at_s_mm=q.tolist(),
            same_parameter_mm=a,nearest_lift_s=float(z),edge_to_lift_mm=gap,nearest_3d_s=float(w),lift_to_edge_mm=back,
            tangent_component_mm=tangent,normal_component_mm=residual,
            flagged_original=i in [int((count-1)*j/4) for j in triggered]))
    def peak(k):return max(r[k] for r in rows)
    forward=peak('edge_to_lift_mm');reverse=peak('lift_to_edge_mm')
    def monotone(k):return all(b[k]>=a[k]-1.e-7 for a,b in zip(rows,rows[1:]))
    monotonic=monotone('nearest_lift_s') and monotone('nearest_3d_s')
    return dict(edge_range=[start,end],edge_tolerance_mm=tol,original_limit_mm=gate,original_alert_indices=triggered,
       same_parameter_peak_mm=peak('same_parameter_mm'),edge_to_lift_peak_mm=forward,lift_to_edge_peak_mm=reverse,
       nearest_peak_mm=max(forward,reverse),normal_component_peak_mm=peak('normal_component_mm'),
       max_parameter_change=max(abs(t['nearest_lift_s']-t['s']) for t in rows),
       monotone=monotonic,within_edge_tolerance=max(forward,reverse)<=tol,
       samples=rows)

def diagnose(step,ids):
    step=Path(step)
    digest=lambda:hashlib.sha256(step.read_bytes()).hexdigest()
    source=digest();solid=_solid(str(step));faces=[TopoDS.Face(f) for f in _shapes(solid,TopAbs_FACE)]
    adjacency=defaultdict(set)
    for j,f in enumerate(faces,1):
        for e in _shapes(f,TopAbs_EDGE):adjacency[hash(e)].add(j)
    rows=[]
    unique={}
    for j in ids:
        face=faces[j-1]
        for i,raw in enumerate(_shapes(face,TopAbs_EDGE),1):
            edge=TopoDS.Edge(raw)
            if BRep_Tool.Degenerated_s(edge):continue
            result=_diagnose(face,edge)
            if result is None:continue
            edgeid=unique.setdefault(hash(edge),len(unique)+1)
            rows.append(dict(face=j,edge_ordinal=i,physical_edge=edgeid,owners=sorted(adjacency[hash(edge)]),**result))
    if source!=digest() or not rows:raise ValueError('DIAGNOSTIC_TARGET')
    inside=all(t['within_edge_tolerance'] and t['monotone'] for t in rows)
    return dict(source_sha256=source,faces=list(ids),shared_edges=len(unique),face_edge_pairs=len(rows),
            original_alert_points=sum(len(x['original_alert_indices']) for x in rows),samples_per_pair=129,
            nearest_search='513 point uniform grid, refine every local minimum by 44 bounded golden-section steps, both directions',
            same_parameter_peak_mm=max(t['same_parameter_peak_mm'] for t in rows),
            nearest_peak_mm=max(t['nearest_peak_mm'] for t in rows),nearest_within_source_tolerances=inside,
            interpretation='Parameterization drift is favored at sampled stations.' if inside else 'Geometric residual or correspondence ambiguity. Review source.',
            limitations='Sampled comparison only. It cannot certify the entire trim, a physical component, fit or manufacturing accuracy.',
            original_review_unchanged=True,approved=False,records=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path);p.add_argument('out',type=Path)
    p.add_argument('faces',nargs='+',type=int)
    a=p.parse_args();q=diagnose(a.step,a.faces)
    with a.out.open('x',encoding='utf8') as stream:json.dump(q,stream,indent=1,allow_nan=False)
    print({k:v for k,v in q.items() if k!='records'})
