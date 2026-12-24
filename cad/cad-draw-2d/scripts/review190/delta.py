"""Geometry-backed candidates. Equal counts alone never establish equivalence."""
import math,numpy as np
from collections import defaultdict,Counter
from .drawing import FAC,shape,signature,style,base_doc
from .ledger import require,read,plain,digest,file_hash
def directed(points):
    a=tuple(tuple(float(v) for v in p[:2]) for p in points)
    return min(a,a[::-1])
def diff(step,dxf,views):
    from derive14 import load
    from draw190paths import outlines
    from geom190 import drawing_points
    doc,objects=base_doc(dxf);f=FAC[doc.units]
    body=load(step)[0];deltas=[]
    for view in views:
        require(abs(view.get('mm_per_unit',f)-f)<1e-9,'UNITS')
        targets=outlines(body,dict(view,mm_per_unit=f))
        if view.get('tangent_layer'):
            require(view.get('tangent_policy')=='ALL_VISIBLE_RG1','NO_TANGENCY_POLICY')
            from tangent182 import tangencies
            targets[view['tangent_layer']]=tangencies(body,targets,view)[0]
        for layer,expected in targets.items():
            actual={h:directed(drawing_points(e,f)/f) for h,e in objects.items() if e.dxf.layer==layer}
            want=[directed(x) for x in expected]
            # Spatially bin endpoints. Use a unique numerical match, verify every interior vertex.
            eps=.00025/f
            def key(x):return (len(x),math.floor(x[0][0]/eps),math.floor(x[0][1]/eps))
            index=defaultdict(list)
            for h,x in actual.items():index[key(x)].append(h)
            left=set(actual);missing=[]
            for j,x in enumerate(want):
                n,u,v=key(x);hits=[]
                for a in (-1,0,1):
                    for b in (-1,0,1):
                        for h in index.get((n,u+a,v+b),()):
                            if h not in left:continue
                            if all(math.dist(p,q)<eps for p,q in zip(x,actual[h])):hits.append(h)
                if hits:left.remove(min(hits,key=lambda k:int(k,16)))
                else:missing.append(np.asarray(expected[j]).tolist())
            if not left and not missing:continue
            extra=[dict(handle=k,points=actual[k]) for k in sorted(left)]
            reason='different segmentation'
            if not left:reason='missing'
            elif not missing:reason='additional'
            elif len(extra)==len(missing)==1:
                y=extra[0]['points'];x=directed(missing[0])
                if len(x)==len(y):
                    shift=min(max(math.dist(a,b) for a,b in zip(x,q))*f for q in (y,y[::-1]))
                    if shift<=.6:reason='displaced'
            # If the same ink was split or merged, leave the path grouping alone.
            if left and missing and reason=='different segmentation':
                import shapely as sh
                a=sh.union_all([sh.LineString(p) for p in missing]);b=sh.union_all([sh.LineString(p['points']) for p in extra])
                if a.hausdorff_distance(b)<=eps and abs(a.length-b.length)<=eps and abs(sum(sh.LineString(q).length for q in missing)-sum(sh.LineString(q['points']).length for q in extra))<eps:continue
            deltas.append(dict(layer=layer,view=view['id'],reason=reason,extra=extra,missing=missing))
    return plain(deltas)

def path_check(j,step,dxf,views):
    d=diff(step,dxf,views)
    for q in d:
        j.put('PATH_CHANGE',q['layer'],'UNKNOWN' if q['reason']=='different segmentation' else 'FLAG',dict(view=q['view'],missing=len(q['missing']),
            handles=[z['handle'] for z in q['extra']],digest=digest(q)),q['reason'])
    j.meta['path_deltas']=len(d)
def safe_line(e):
    return (e.dxftype() in ('LINE','LWPOLYLINE') and shape(e) is not None and e.xdata is None and not e.has_extension_dict and not e.has_reactors() and
            not e.dxf.hasattr('true_color') and all(abs(x[2])<1e-8 for x in shape(e)))
def approved_layer(doc,layer):
    x=doc.layers.get(layer)
    return not (x.is_locked() or x.is_frozen() or x.is_off() or not x.dxf.plot or '|' in layer)
def duplicate_ops(dxf):
    doc,items=base_doc(dxf)
    grouped=defaultdict(list)
    for h,e in items.items():
        if shape(e) is not None and approved_layer(doc,e.dxf.layer):grouped[signature(e)].append(e)
    ops=[]
    for g in grouped.values():
        if len(g)!=2:continue
        victim=max(g,key=lambda v:int(v.dxf.handle,16))
        if safe_line(victim):ops.append(dict(action='erase',handle=victim.dxf.handle,layer=victim.dxf.layer))
    return ops
def baseline_ops(dxf,prior):
    """Requires explicit authority for a previously approved revision. Preserve other entities."""
    d,a=base_doc(dxf);r,b=base_doc(prior)
    require(d.units==r.units,'UNIT_DRIFT')
    missing=Counter(map(signature,b.values()))-Counter(map(signature,a.values()))
    surplus=Counter(map(signature,a.values()))-Counter(map(signature,b.values()))
    require(not surplus,'OTHER_CHANGES')
    ops=[]
    for sig,n in missing.items():
        candidates=[e for e in b.values() if signature(e)==sig]
        require(n==len(candidates)==1,'NON_UNIQUE_REFERENCE')
        e=candidates[0]
        require(safe_line(e) and approved_layer(d,e.dxf.layer) and style(e)[1:]==[256,'BYLAYER',-1,0],'UNMANAGED_REFERENCE')
        ops.append(dict(action='add',layer=e.dxf.layer,points=[list(x[:2]) for x in shape(e)]))
    return ops
