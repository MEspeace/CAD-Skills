"""Check partial strokes on optional STEP seams. A whole tangent line can legitimately be omitted."""
import json
def interrupted(allowed,paths,tol=.025):
    import numpy as np,shapely as sh
    # A dangling end is not enough: require an observed destination, a common
    # physical edge, and positive collinear overlap of the observed stroke.
    pts={};tips=[]
    for h,g in paths:
        a=np.asarray(g.coords)
        for x,y in ((a[0],a[1]),(a[-1],a[-2])):
            pts.setdefault(tuple(x),set()).add(h)
            if np.linalg.norm(x-y)>tol*3:tips.append((h,x,y))
    if not tips:return []
    refs=list(pts);xy=np.asarray(refs);hits=[]
    ink=sh.union_all([line for _,line in paths])
    for handle,x,y in tips:
        if len(pts[tuple(x)])!=1:continue
        d=x-y;unit=d/np.linalg.norm(d)
        v=xy-x;s=v@unit;off=np.abs(v@np.array([-unit[1],unit[0]]))
        ids=np.flatnonzero((s>tol)&(s<=2)&(off<=.0001))
        if not len(ids):continue
        i=min(ids,key=lambda k:s[k]);target=xy[i]
        if handle in pts[refs[i]]:continue
        seg=sh.LineString([x,target])
        if seg.difference(ink.buffer(.002)).length<=tol:continue
        continuation=sh.LineString([x-unit*.07,target])
        nearby=allowed.intersection(continuation.buffer(.004))
        if nearby.is_empty or continuation.difference(nearby.buffer(.001)).length>1.e-5:continue
        # Require one continuous near-straight model edge, not two nearby corners.
        good=False
        for e in sh.get_parts(nearby):
            if e.geom_type!='LineString':continue
            w=np.asarray(e.coords)-x
            if np.max(np.abs(w@np.array([-unit[1],unit[0]])))<=.0002 and (w@unit).min()<=-.069 and (w@unit).max()>=s[i]-.0002:
                good=True;break
        if good:hits.append(dict(handle=handle,gap_mm=round(float(s[i]),6),junction_handles=sorted(pts[refs[i]])))
    return hits

def supplement(step,job,doc,tree):
    import numpy as np, shapely as sh
    from inspect04 import context,poly,save,read,digest
    route=job['route'];f=25.4 if job['unit']=='in' else 1.
    projections=context(str(step.resolve()),digest(step),json.dumps(route,sort_keys=True))[4]
    src=tree/'observations.json';obs=read(src)
    for i,name in enumerate(('FRONT','TOP','RIGHT')):
        org=obs['diagnostics'][name]['origin_model_mm']
        paths=[(e.dxf.handle,sh.LineString(poly(e)*f-org)) for e in doc.modelspace() if e.dxf.layer=='V0'+str(i+1)]
        hits=interrupted(projections[i][1],paths)
        if hits:
            obs['facts'][name]['interrupted_edges']=hits
            obs['checks'][name]='FLAG'
    if any('interrupted_edges' in v for v in obs['facts'].values()):
        src.write_text(json.dumps(obs,ensure_ascii=False,allow_nan=False),'utf8')
        l0=tree/'L0.json';root=read(l0);root['layers']['facts']=digest(src)
        l0.write_text(json.dumps(root,ensure_ascii=False,allow_nan=False),'utf8')
