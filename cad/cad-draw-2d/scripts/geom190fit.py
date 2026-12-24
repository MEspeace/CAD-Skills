"""STEP-led similarity registration without view IDs, a drawing template or a sidecar.

Proposals come from directional supports of an independent surface mesh.
Scores use the actual visible and concealed HLR intervals in both directions.
A valid geometry proposal is never proof of the intended sheet orientation.
"""
from functools import lru_cache
from itertools import product
import math
import numpy as np
import shapely as sh
from geom190model import digest, intervals, require, rounded
from geom190 import CURVES, UNITS, drawing_points, mesh_witness

ANGLES = np.arange(96) * (math.tau/96)
DIRECTIONS = np.c_[np.cos(ANGLES), np.sin(ANGLES)]


def bases():
    normals = list(np.eye(3)) + list(-np.eye(3))
    normals.extend(np.array(n)/math.sqrt(3) for n in product((-1,1), repeat=3))
    for n in normals:
        u = np.cross([0,0,1],n) if abs(n[2]) < .99 else np.array([1.,0.,0.])
        u = u/np.linalg.norm(u)
        yield np.array([u, np.cross(n,u), n])


def rotor(theta):
    c,s = math.cos(theta),math.sin(theta)
    return np.array([[c,-s],[s,c]])


def hull(cloud):
    outline = sh.convex_hull(sh.multipoints(cloud))
    require(outline.area > 1.e-9, 'PLANE_DEGENERATE')
    center = np.array(outline.centroid.coords[0])
    xy = np.asarray(outline.exterior.coords)[:-1]-center
    width = math.sqrt(outline.area)
    return center, xy/width, width


def supports(h):
    c, xy, w = h
    return (xy@DIRECTIONS.T).max(axis=0)


def hypotheses(model, ink):
    """Roll proposals from hull symmetry correlation. Refine by linearized support fit."""
    c, xy, width = model
    y, uv, span = ink
    expected = supports(ink)
    base = supports(model)
    dist = np.array([np.mean(abs(np.roll(base,i)-expected)) for i in range(len(base))])
    best = np.flatnonzero((dist <= np.roll(dist,1)) & (dist <= np.roll(dist,-1)))
    if dist.min() > .105:
        return []
    out = []
    for i in best[np.argsort(dist[best])[:8]]:
        if dist[i] > dist.min()+.065:
            break
        theta = ANGLES[i]
        q = np.array([math.cos(theta), math.sin(theta), 0., 0.])
        a,b = DIRECTIONS.T
        for iteration in range(5):
            u = q[0]*a + q[1]*b
            v = q[0]*b - q[1]*a
            pts = xy[np.argmax(xy @ np.stack((u,v)), axis=0)]
            x,z = pts.T
            mat = np.stack((a*x+b*z,b*x-a*z,a,b), axis=1)
            new, _, rank,_ = np.linalg.lstsq(mat,expected,rcond=None)
            if rank < 4 or np.linalg.norm(new[:2]) < .1:
                break
            if np.linalg.norm(new-q) < 1.e-12:
                q = new
                break
            q = new
        theta = math.atan2(q[1],q[0])
        rot = rotor(theta)
        factor = np.linalg.norm(q[:2])*span/width
        shift = y+q[2:]*span-rot@c*factor
        residual = (xy @ rot.T @ DIRECTIONS.T).max(axis=0)*np.linalg.norm(q[:2])+DIRECTIONS@q[2:]-expected
        err = float(np.mean(abs(residual)))
        if err < .045 and .002 <= factor <= 500:
            out.append((err,rot,float(factor),shift))
    return out


def sample(lines, limit=720):
    """Sample support uniformly by arc length plus short entities' midpoints."""
    lengths = sh.length(lines)
    lens = np.cumsum(lengths)
    if not len(lens) or lens[-1] < 1.e-7:
        return np.empty((0,2))
    n = min(limit, max(90, len(lines)*3))
    pos = lens[-1]*(np.arange(n)+.5)/n
    index = np.searchsorted(lens,pos)
    pts = sh.line_interpolate_point(np.asarray(lines)[index], pos-lens[index]+lengths[index])
    mids = sh.line_interpolate_point(np.asarray(lines)[::1+len(lines)//limit], .5, normalized=True)
    return sh.get_coordinates(np.r_[pts,mids])


def ratio(tree, xy, distance):
    if not len(xy):
        return 1.
    # Query distance is evaluated in physical units on each side.
    hit = tree.query(sh.points(xy),predicate='dwithin',distance=distance)[0]
    return len(np.unique(hit))/len(xy)


@lru_cache(maxsize=24)
def projected(path, sha, axes):
    intervals_by_kind = intervals(path, sha, axes)
    layers = [[sh.LineString(p) for _,_,p in q] for q in intervals_by_kind]
    return [(sh.STRtree(lines),sample(lines)) for lines in layers]


def layers(doc, factor):
    grouped = {}
    unresolved = []
    for e in doc.modelspace():
        if e.dxftype() not in CURVES:
            if e.dxftype() in ('INSERT','XLINE','RAY','3DFACE','SOLID','MESH'):
                unresolved.append(dict(layer=e.dxf.layer, issue='NON_PLANAR_OR_BLOCK_CONTENT'))
            continue
        name = e.dxf.layer
        try:
            style = doc.layers.get(name)
            require(style.is_on() and not style.is_frozen() and style.dxf.plot and not e.dxf.invisible,
                    'NONPLOTTED_ENTITY')
            lt = e.dxf.linetype
            if lt.upper()=='BYLAYER':
                lt = style.dxf.linetype
            pattern = doc.linetypes.get(lt).simplified_line_pattern()
            require(len(pattern)<=2,'NON_OUTLINE_PATTERN')
            dashed = bool(pattern)
            curve = sh.LineString(drawing_points(e,factor))
            grouped.setdefault((name,dashed),[]).append(curve)
        except Exception as ex:
            unresolved.append(dict(layer=name, handle=e.dxf.handle, issue=str(ex)[:80]))
    grouped = {k:dict(layer=k[0],lines=q,tree=sh.STRtree(q),pts=sample(q),bounds=sh.total_bounds(q))
               for k,q in grouped.items()}
    visible = [v for k,v in grouped.items() if not k[1]]
    hidden = [v for k,v in grouped.items() if k[1]]
    frames = []
    for v in visible:
        # Explicit sheet frames with an enclosing closed rectangle are scope
        # delimiters. Do not silently drop arbitrary long construction lines.
        x,y,X,Y = v['bounds']
        nested = sum(1 for other in visible if x<other['bounds'][0] and y<other['bounds'][1]
                     and X>other['bounds'][2] and Y>other['bounds'][3])
        if nested and any(g.is_ring and len(g.coords)==5 and
                          sh.Polygon(g).symmetric_difference(sh.box(x,y,X,Y)).area<1.e-6
                          for g in v['lines']):
            frames.append(v['layer'])
    return [v for v in visible if v['layer'] not in frames], hidden, frames, unresolved


def _polish(path, sha, basis, rotation, scale, offset, ink, tol):
    """Recover precision from repeated exact anchor correspondences, not bounding boxes.

    Keep curve endpoints and use robust trimming. The missing edge is allowed
    to have no anchor and cannot drive the inferred rotation or scale.
    """
    rows=intervals(path,sha,tuple(basis.flat))[0]
    pts=np.unique(np.round(np.vstack([p[[0,-1]] for _,_,p in rows]),9),axis=0)
    if len(pts)<3:
        return rotation,scale,offset,dict(anchors=0)
    if 'vertices' not in ink:
        target=sh.get_coordinates(ink['lines'])
        ink['vertices']=target,sh.STRtree(sh.points(target))
    target,index=ink['vertices']
    obs=pts@rotation.T*scale+offset
    matches=target[index.nearest(sh.points(obs))]
    dist=np.linalg.norm(matches-obs,axis=1)
    keep=dist<min(.01,tol/2)*scale
    # Preserve an already exact hull solution. Flattened circular DXF vertices
    # may only approximate a STEP end parameter, whereas the frame corners
    # already constrain translation and rotation precisely.
    precise=dist < 1.2e-5*scale
    if ink.get('native_circle') and precise.sum()>=3 and np.ptp(pts[precise],axis=0).max()>.35*np.ptp(pts,axis=0).max():
        keep=precise
    initial=np.count_nonzero(keep)
    if initial<3:
        return rotation,scale,offset,dict(anchors=int(initial))
    min_count=max(3,int(initial*.37))
    for _ in range(6):
        a,b=pts[keep],matches[keep]
        ca,cb=a.mean(axis=0),b.mean(axis=0)
        x=a-ca
        y=b-cb
        den=np.sum(x*x)
        if den<1.e-9:
            return rotation,scale,offset,dict(anchors=0)
        alpha=np.sum(x*y)/den
        beta=np.sum(x[:,0]*y[:,1]-x[:,1]*y[:,0])/den
        theta=math.atan2(beta,alpha)
        m=math.hypot(alpha,beta)
        mat=rotor(theta)
        shift=cb-m*mat@ca
        err=np.linalg.norm(pts@mat.T*m+shift-matches,axis=1)
        trim=err<max(.000012*m,2.5*np.median(err[keep]))
        if trim.sum()<min_count or np.array_equal(keep,trim):
            break
        keep=trim
    # Standard drafting scales and exact orthogonal axes are accepted only
    # with at least 3 independent endpoint witnesses within DXF rounding.
    candidate=m
    for ratio in (1.,.1,.2,.25,.5,2.,2.5,4.,5.,10.,20.,50.,100.,.02,.05):
        if abs(m-ratio)<2.e-6*m:
            candidate=ratio
            break
    angle=math.radians(round(math.degrees(theta),1))
    if abs(angle-theta)>2.e-6:
        angle=theta
    proposal=rotor(angle)
    proposal[np.abs(proposal)<1.e-13]=0.
    origin=np.median(matches[keep]-pts[keep]@proposal.T*candidate,axis=0)
    alternative=np.linalg.norm(pts[keep]@proposal.T*candidate+origin-matches[keep],axis=1)
    if np.quantile(alternative,.8)<=max(.000012*candidate,1.05*np.quantile(err[keep],.8)):
        mat,m,shift=proposal,candidate,origin
    error=np.linalg.norm(pts[keep]@mat.T*m+shift-matches[keep],axis=1)/m
    return mat,float(m),shift,dict(anchors=int(keep.sum()),p80_mm=round(float(np.quantile(error,.8)),8))


def _coherent_endpoints(path,sha,basis,ink,rotation,scale,tol):
    """Vote for partial alignments from long segments, including clipped outlines."""
    rows=intervals(path,sha,tuple(basis.flat))[0]
    def segments(chains):
        parts=[]
        for chain in chains:
            points=np.asarray(chain)
            keep=np.linalg.norm(np.diff(points,axis=0),axis=1)>.005
            parts.extend(zip(points[:-1][keep],points[1:][keep]))
        if not parts:
            return np.empty((0,2),complex)
        data=np.array(parts)
        c=data[:,:,0]+1j*data[:,:,1]
        return c[np.argsort(abs(c[:,1]-c[:,0]))[::-1][:65]]
    src=segments(p for _,_,p in rows)
    got=segments(np.asarray(l.coords) for l in ink['lines'])
    if not len(src) or not len(got):
        return []
    z=(got[:,1]-got[:,0])[:,None]/(src[:,1]-src[:,0])[None,:]
    q=rotation[0,0]+1j*rotation[1,0]
    aligned=np.where(abs(z/scale-q)<abs(z/scale+q),z,-z)
    good=(abs(aligned/scale-q)<.24)
    origins=got.mean(axis=1)[:,None]-src.mean(axis=1)[None,:]*aligned
    values=aligned[good];offsets=origins[good]
    if not len(values):
        return []
    # Vote on the transformed centre instead of an arbitrary far-away STEP origin.
    center=offsets+src.mean()*values
    buckets=np.stack([values.real/scale/.0002,values.imag/scale/.0002,
                      center.real/(scale*tol),center.imag/(scale*tol)],axis=1)
    _,idx,counts=np.unique(np.rint(buckets).astype(np.int64),axis=0,return_index=True,return_counts=True)
    out=[]
    for j in np.argsort(-counts)[:5]:
        if counts[j]<2:
            break
        i=idx[j]
        out.append((rotor(np.angle(values[i])),float(abs(values[i])),
                    np.array([offsets[i].real,offsets[i].imag])))
    return out


def _dimension_basis(doc, factor, tol, bounds):
    # A displayed override is never a geometric coordinate. Retain only
    # orthogonal extension starts sharing a datum on the same bounded view.
    x,y,X,Y=bounds
    groups={}
    for dim in doc.modelspace().query('DIMENSION'):
        d=dim.dxf
        if (d.dimtype & 15) not in (0,1) or not d.hasattr('defpoint2') or not d.hasattr('defpoint3'):
            continue
        p,q=np.array([d.defpoint2,d.defpoint3])[:,:2]*factor
        delta=q-p
        axis=int(np.argmax(abs(delta)))
        size=abs(delta[axis])
        if size<.8*(X-x if not axis else Y-y) or abs(delta[1-axis])>tol/20:
            continue
        for pt in (p,q):
            key=tuple(pt.round(6))
            groups.setdefault(key,[[],[]])[axis].append((d.handle, min(p[axis],q[axis]),size))
    for datum,(first,second) in groups.items():
        for a,xx,w in first:
            for b,yy,h in second:
                if max(abs(x-xx),abs(X-xx-w),abs(y-yy),abs(Y-yy-h))<max(1.,max(w,h)*.08):
                    yield np.array([xx,yy]),np.array([w,h]),[a,b]


def _anchor_poses(path,sha,poses,anchors,ink,tol):
    if not anchors:
        return []
    poses_out=[]
    for e,rot,m,shift,basis in poses:
        rows=intervals(path,sha,tuple(basis.flat))[0]
        source=np.vstack([p for _,_,p in rows])@rot.T
        span=np.ptp(source,axis=0)
        for target,width,_ in anchors:
            scales=width/span
            if abs(scales[0]-scales[1])*max(span)>.005:
                continue
            scale=float(np.mean(scales))
            if abs(scale-round(scale,4))*max(span)<.0005:
                scale=round(scale,4)
            if not (.8*m<scale<1.2*m):
                continue
            origin=target-source.min(axis=0)*scale
            poses_out.append((e,rot,scale,origin,basis))
    return poses_out


def _layer_hints(doc,views,unresolved):
    # An empty dashed layer is identifiable only if the sheet itself supplies
    # two independent pairing examples and the named layer really exists.
    endings={}
    candidates=views+[v['candidate'] for v in unresolved if 'candidate' in v]
    for v in views:
        h=v.get('hidden_layer')
        if h and h.startswith(v['layer']):
            s=h[len(v['layer']):]
            if s:endings[s]=endings.get(s,0)+1
    suffix=[s for s,n in endings.items() if n>=2]
    if len(suffix)!=1:
        return
    occupied={e.dxf.layer.casefold() for e in doc.modelspace()}
    for v in candidates:
        name=v['layer']+suffix[0]
        if v.get('hidden_layer') or name not in doc.layers or name.casefold() in occupied:
            continue
        rec=doc.layers.get(name)
        if len(doc.linetypes.get(rec.dxf.linetype).simplified_line_pattern())==2:
            v['hidden_layer']=rec.dxf.name
            v['fit']['empty_dash_inferred']=True


def infer(path, sha, doc, tol):
    f=UNITS.get(doc.units)
    require(f, 'DXF_UNIT_UNKNOWN')
    visible,hidden,frames,unresolved=layers(doc,f)
    views=[];used=set()
    cloud=mesh_witness(path,sha)
    angles=[(a,hull(cloud@a[:2].T)) for a in bases()]
    for slot,ink in enumerate(visible,1):
        name=ink['layer']
        ink['native_circle']=any(e.dxftype()=='CIRCLE' and e.dxf.layer==name for e in doc.modelspace())
        try:
            cloud2=sh.get_coordinates(ink['lines'])
            # Out-of-sheet strokes must be retained for scoring and reporting.
            # Only the pose shortlist may omit catastrophic, isolated runs.
            if len(cloud2)>100:
                lo,hi=np.quantile(cloud2,[.025,.975],axis=0)
                pad=5*float(np.max(hi-lo))+tol
                keep=((cloud2>=lo-pad)&(cloud2<=hi+pad)).all(axis=1)
                if .95<keep.mean()<1:
                    cloud2=cloud2[keep]
            observed=hull(cloud2)
            plausible=[]
            for basis,model in angles:
                for e,rot,scale,o in hypotheses(model,observed):
                    plausible.append((e,rot,scale,o,basis))
            plausible.sort(key=lambda r:r[0])
            require(plausible, 'NO_PROJECTED_HULL')
            near=[item for item in plausible if item[0] <= plausible[0][0]+max(.00025,2*tol/observed[2])]
            require(len(near)<=96,'UNBOUNDED_ROTATIONAL_SYMMETRY')
            if plausible[0][0]*observed[2] > .2*tol*plausible[0][2]:
                # Significant damage can move the hull. A local fit must then
                # be verified by multiple independent coincident anchors.
                extra=[]
                for error,rot,scale,off,basis in near:
                    for r,m,t in _coherent_endpoints(path,sha,basis,ink,rot,scale,tol):
                        extra.append((error,r,m,t,basis))
                near+=extra
            hidden_candidates=[]
            left,bottom=cloud2.min(axis=0)
            right,top=cloud2.max(axis=0)
            anchors=list(_dimension_basis(doc,f,tol,[left,bottom,right,top]))
            if anchors:
                near+=_anchor_poses(path,sha,near,anchors,ink,tol)
            for item in hidden:
                xx,yy,XX,YY=item['bounds']
                pad=max(tol,.1*max(right-left,top-bottom))
                if left-pad<=xx and bottom-pad<=yy and right+pad>=XX and top+pad>=YY:
                    hidden_candidates.append(item)
            require(len(hidden_candidates)<=1,'AMBIGUOUS_HIDDEN_LAYER')
            h=hidden_candidates[0] if hidden_candidates else None
            scored=[]
            for e,rot,scale,offset,basis in near:
                rot,scale,offset,precision=_polish(path,sha,basis,rot,scale,offset,ink,tol)
                frame=basis.copy()
                frame[:2]=rot@basis[:2]
                if any(np.max(abs(r[1]-frame))<1.e-5 and np.linalg.norm(r[2]-offset) < tol*scale
                       for r in scored):
                    continue
                (src,sp),(hid,hp)=projected(path,sha,tuple(basis.flat))
                radius=tol*1.25
                fit=ratio(src,(ink['pts']-offset)@rot/scale,radius)
                cover=ratio(ink['tree'],sp@rot.T*scale+offset,scale*radius)
                full=(fit+cover)/2
                conceal=None
                if h is not None and len(h['pts']):
                    if len(hp):
                        match=ratio(hid,(h['pts']-offset)@rot/scale,radius)
                        # OCC concealed segments may also lie on top of visible contours.
                        both=sh.STRtree(ink['lines']+h['lines'])
                        support=ratio(both,hp@rot.T*scale+offset,scale*radius)
                        conceal=(match+support)/2
                    else:
                        conceal=0.
                    full=.72*full+.28*conceal
                if anchors:
                    extent=np.vstack([p@rot.T*scale+offset for _,_,p in intervals(path,sha,tuple(basis.flat))[0]])
                    for p0,span,handles in anchors:
                        if (np.max(abs(extent.min(axis=0)-p0))<.003 and
                                np.max(abs(np.ptp(extent,axis=0)-span))<.003):
                            mids=sh.get_coordinates(sh.line_interpolate_point(ink['lines'],.5,normalized=True))
                            per_object=ratio(src,(mids-offset)@rot/scale,radius)
                            precision.update(independent_dimension_anchors=handles,object_support=per_object)
                            if (per_object>.75 and precision['anchors']>=8 and precision.get('p80_mm',1.)<.00005):
                                # A coherent majority of objects and two
                                # independent dimension witnesses outweigh
                                # one translated outer polyline.
                                full=max(full,(.8*per_object+.2)*(.65+.35*conceal if conceal is not None else 1.))
                scored.append((full,frame,offset,scale,dict(ink=fit,source=cover,hidden=conceal,
                                                              residual_ratio=e,**precision)))
            require(scored, 'NO_VALID_PLACEMENT')
            scored.sort(reverse=True,key=lambda q:q[0])
            best,frame,offset,scale,detail=scored[0]
            runner=scored[1][0] if len(scored)>1 else 0.
            width=observed[2]
            margin=best-runner
            # Sparse probing can give a tie on nearly symmetric parts.
            # Resolve such cases only if a complete interval audit proves
            # precisely one candidate and finds material errors in every rival.
            tie_proven=False
            if len(scored)>1 and best>.998 and margin<=.008:
                ties=[(idx,s) for idx,s in enumerate(scored) if best-s[0]<=.008]
                if len(ties)<=6:
                    from geom190 import check_view
                    full={}
                    for idx,(_,axes,move,factor,_) in ties:
                        q=dict(id='POSE',layer=name,hidden_layer=h['layer'] if h else None,
                               frame=axes.tolist(),origin_mm=move.tolist(),scale=factor)
                        result,summary=check_view(path,sha,doc,q,tol)
                        full[idx]=dict(errors=summary.get('FLAG',0),
                                       unknown=summary.get('UNKNOWN',0),
                                       residual_mm=round(sum(x['evidence'].get('residual_mm',0.)
                                           for x in result if x['status']=='FLAG'),6))
                    exact=[idx for idx,item in full.items() if not item['errors'] and not item['unknown']]
                    if len(exact)==1 and all(v['residual_mm']>tol*8 for i,v in full.items() if i!=exact[0]):
                        tie_proven=True
                        best,frame,offset,scale,detail=scored[exact[0]]
                    detail.update(tie_break=list(full.values()),unique_by_full_intervals=tie_proven,
                                  equivalent_on_observed_sheet=len(exact)>1)
            fit=dict(score=round(best,6),runner_up=round(runner,6),margin=round(margin,6),
                     tested=len(scored),hull_candidates=len(plausible),unique=False,
                     basis='six axes and eight isometric normals',**detail)
            stable=detail.get('anchors',0)>=8 and detail.get('p80_mm',1.)<.00005
            exact=detail['residual_ratio']*width < tol*scale*.5
            witnessed=stable and 'independent_dimension_anchors' in detail
            locked=((best>=.90 and (margin>.008 or tie_proven) and exact and min(detail['source'],detail['ink'])>.8) or
                    (stable and best>=.80 and margin>.08 and min(detail['source'],detail['ink'])>.59 and
                     detail.get('hidden') is not None and detail['hidden']>.9) or
                    (witnessed and best>=.81 and margin>.035 and detail['object_support']>.75))
            spec=dict(id=f'AUTO{slot:02d}',layer=name,hidden_layer=h['layer'] if h else None,
                      frame=frame.tolist(),origin_mm=offset.tolist(),scale=scale,mm_per_unit=f,fit=fit)
            if locked:
                fit['unique']=True
                views.append(spec)
                if h:used.add(h['layer'])
            else:
                unresolved.append(dict(layer=name,issue='AMBIGUOUS' if margin<=.008 else 'LOW_FIT',
                                       candidate=spec))
        except Exception as err:
            unresolved.append(dict(layer=name,issue=str(err)[:100] or type(err).__name__))
    _layer_hints(doc,views,unresolved)
    for item in hidden:
        if item['layer'] not in used:
            unresolved.append(dict(layer=item['layer'],issue='UNPAIRED_DASHED_LAYER'))
    require(digest(path)==sha,'SOURCE_CHANGED')
    return dict(status='REVIEW' if views and not unresolved else 'HOLD',approved=False,
                views=views,unresolved=unresolved,sheet_frames=frames,scope='GEOMETRY_CANDIDATES_ONLY')
