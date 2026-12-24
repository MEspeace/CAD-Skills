"""Register heavily damaged, rotated views from visible native dimension witnesses."""
import itertools,math
import numpy as np
import shapely as sh
from intent_marks import dims,need
from free_match import segment_bank,sample,shape_layers,correspond,complex_xy,render,stability
from unlinked import physical,inspected

def checked_dimensions(doc):
    for e in doc.modelspace().query('DIMENSION'):
        l=doc.layers.get(e.dxf.layer)
        need(not (e.dxf.invisible or l.is_frozen() or l.is_off() or l.dxf.plot==0),'HIDDEN_DIMENSION')
    out=dims(doc,physical(doc))
    need(len(out)==3 and sorted(x['axis'] for x in out)==[0,0,1],'EXPECT_TWO_WIDTHS_ONE_HEIGHT')
    return out

def anchored_transforms(v,dim):
    # At an overall dimension both extension origins must be opposite
    # extreme points on the convex hull. The chord determines a similarity
    # with known scale, even when no central geometry remains.
    xy=sh.get_coordinates(sh.convex_hull(sh.multipoints(np.vstack(v['paths']))))
    z=np.unique(complex_xy(xy));tol=v['tol'];u,w=complex_xy(np.array([dim['a'],dim['b']]))
    dist=abs(w-u);axis=dim['axis']
    if len(z)<3 or dist<tol*5:return
    seen=set()
    for start in range(0,len(z),192):
        ii,jj=np.where(abs(abs(z[None,:]-z[start:start+192,None])-dist)<tol*.1)
        for i,j in zip(ii+start,jj):
            for reflected in (False,True):
                hull=z.conj() if reflected else z
                rot=(w-u)/(hull[j]-hull[i]);rot/=abs(rot)
                off=(w+u-rot*(hull[i]+hull[j]))*.5
                pos=hull*rot+off
                along=pos.imag if axis else pos.real
                if max(abs(along.min()-dim['a'][axis]),abs(along.max()-dim['b'][axis]))>tol*.1:continue
                sig=(reflected,round(rot.real,10),round(rot.imag,10),round(off.real,6),round(off.imag,6))
                if sig in seen:continue
                seen.add(sig)
                yield rot,off,reflected

def anchor_ok(bounds,g,d,tol):
    i=d['axis']
    if max(abs(bounds[i]-d['a'][i]),abs(bounds[i+2]-d['b'][i]))>tol*.1:return False
    return all(sh.distance(sh.Point(pt),g).min()<=tol*.1 for pt in [d['a'],d['b']])

def candidates(vectors,obs,dim,other=None):
    choices=[]
    for v in vectors:
        tol=v['tol']
        for rot,off,mirror in anchored_transforms(v,dim):
            geoms=render(v,rot,off,mirror)
            bounds=sh.total_bounds(geoms)
            if other and not anchor_ok(bounds,geoms,other,tol):continue
            if not anchor_ok(bounds,geoms,dim,tol):continue
            hits,used=correspond(geoms,obs,tol*.1)
            if len(used)<3:continue
            anchors=np.array([obs['box'][i] for i in used])
            hull=sh.convex_hull(sh.multipoints(anchors))
            if hull.area<=tol*tol:continue
            fit=stability(geoms,hits,obs)
            if not fit or max(fit['rms_mm'],fit['max_correction_mm'])>tol*.1:continue
            weight=float(sum(obs['length'][j] for j in used)/sum(sh.length(geoms)))
            if weight<.075:continue
            data=dict(source=v['id'],view=v['view'],angle_deg=math.degrees(np.angle(rot))%360,
                origin_mm=[float(off.real),float(off.imag)],mirrored=mirror,matched=len(hits),total=len(geoms),
                support=weight,fit=fit,dimension_handles=[d['handle'] for d in (dim,other) if d],tol=tol)
            choices.append(dict(used=used,info=data,geoms=geoms,hits=hits,bounds=bounds))
    return choices

def match_pair(doc,views):
    dd=checked_dimensions(doc)
    widths=[q for q in dd if q['axis']==0];height=next(q for q in dd if q['axis']==1)
    groups,circles=shape_layers(doc)
    need(len(circles)==1,'REQUIRE_ONE_DETAIL_FRAME')
    layer,c,r=circles[0]
    need(r>0,'INVALID_DETAIL_RADIUS')
    region=sh.Point(c.real,c.imag).buffer(r,quad_segs=256)
    vectors=segment_bank(views)
    accepted=[]
    for name,rows in groups.items():
        if name==layer:continue
        obs=sample(rows)
        for a,b in [widths,widths[::-1]]:
            one=candidates(vectors,obs,a,height)
            if not one:continue
            two=candidates(vectors,obs,b)
            for first,second in itertools.product(one,two):
                # Every surviving line must have one unique owner. Any
                # unexplained entity (including a partial detail) blocks edits.
                if first['used']&second['used'] or len(first['used']|second['used'])!=len(rows):continue
                if any(sh.intersects(x['geoms'],region).any() for x in (first,second)):continue
                accepted.append((name,rows,[first,second]))
    need(accepted,'NO_DIMENSION_AND_GEOMETRY_AGREEMENT')
    canonical=[q for q in accepted if not any(x['info']['mirrored'] for x in q[2])]
    need(canonical,'REFLECTION_ONLY')
    solution=canonical[0]
    name,rows,pair=solution
    alternatives=[]
    for candidate in accepted:
        need(name==candidate[0],'AMBIGUOUS_LAYER')
        for x,y in zip(pair,candidate[2]):
            need(x['info']['source']==y['info']['source'] and x['used']==y['used'],'AMBIGUOUS_MODEL')
            if x is y:continue
            a=x['geoms'];b=y['geoms'];tol=x['info']['tol']
            # An equivalent orientation is harmless only if the full
            # multiset of drawable entities agrees, not just the survivor set.
            need(len(a)==len(b) and len(correspond(a,sample([(None,q) for q in b]),tol*.1)[0])==len(a),
                 'AMBIGUOUS_VIEW_GEOMETRY')
            alternatives.append(y['info'])
    check=inspected(doc,name,min(q['info']['tol'] for q in pair))
    need(len(check)==len(rows) and all(e is t for (e,_),(t,_) in zip(check,rows)),'MIXED_CONTENT')
    return name,pair,dict(centre_mm=[c.real,c.imag],radius_mm=r,equivalent_poses=len(alternatives))
