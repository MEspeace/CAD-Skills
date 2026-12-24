"""Produce and bound model projection strokes in native coordinates without a drawing template."""
def bounded(body,u,up,n,hidden=False,events=None):
    """A projected 3D B-spline can explode between two valid endpoints.
    Recompute the projection at another numerical scale. Never clip a bad curve.
    """
    import numpy as np
    from model157 import resolved
    from derive14 import g
    a=np.array([u,up]);box=np.array(g.bbox(body)).reshape(2,3)
    center=box.mean(0);c=a@center;span=np.abs(a)@(box[1]-box[0])*.5
    def valid(path):
        if path.is_empty:return bool(hidden)
        bounds=np.asarray(path.bounds).reshape(2,2)
        return np.isfinite(bounds).all() and np.all(np.abs(bounds-c)<=span+.002)
    path=resolved(body,n,u,hidden=hidden)
    if valid(path):return path
    from OCP.gp import gp_Trsf,gp_Vec,gp_Pnt
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from shapely.affinity import affine_transform
    for ratio in [10.,100.]:
        tr=gp_Trsf();tr.SetScale(gp_Pnt(),ratio);tr.SetTranslationPart(gp_Vec(*(-center*ratio)))
        normalized=BRepBuilderAPI_Transform(body,tr,True).Shape()
        candidate=resolved(normalized,n,u,hidden=hidden)
        p=affine_transform(candidate,[1./ratio,0.,0.,1./ratio,*c])
        if valid(p):
            if events is not None:events.append(dict(hidden=hidden,ratio=ratio,before=path.bounds,after=p.bounds))
            return p
    raise ValueError('PROJECTION_OUTSIDE_MODEL_BOUNDS')

def outlines(body,v,*,events=None):
    import numpy as np
    from model157 import single_strokes,paths,uncovered
    u,up,n=np.asarray(v['frame'],float)
    if not (np.allclose(np.cross(u,up),n,atol=1e-8) and np.allclose(np.linalg.norm([u,up,n],axis=1),1)):
        raise ValueError('INVALID_FRAME')
    face=bounded(body,u,up,n,events=events)
    def convert(rows):
        return [(np.asarray(x)*v.get('scale',1.)+v['origin_mm'])/v.get('mm_per_unit',1.) for x in single_strokes(rows)]
    result={v['layer']:convert(paths(face))}
    if v.get('hidden_layer'):
        back=bounded(body,u,up,n,hidden=True,events=events)
        rows=[] if back.is_empty else [np.asarray(c.coords) for c in uncovered(back,face,.003) if c.length>.002]
        if v.get('hidden_sequence')=='CONTINUOUS_DASH':
            from hidden182 import sequence
            rows=sequence(single_strokes(rows),events)
        result[v['hidden_layer']]=convert(rows)
    return result
