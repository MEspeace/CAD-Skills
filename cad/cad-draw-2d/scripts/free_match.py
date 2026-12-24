"""Independent planar similarities on a mixed sheet, without stored view registrations."""
from pathlib import Path
from collections import defaultdict
import math
import numpy as np
import shapely as sh
from ezdxf import units
from registered import pieces
from repair_views import lines,uncovered,merged
from unlinked import ALLOWED,geometry,plain,physical,inspected

def complex_xy(a):
    v=np.asarray(a)
    return v[...,0]+1j*v[...,1]
def xy(a):return np.stack((a.real,a.imag),axis=-1)
def features(paths):
    ends=np.asarray([[a[0],a[-1]] for a in paths])
    z=complex_xy(ends)
    return z.mean(1),z[:,1]-z[:,0]
def segment_bank(views):
    out=[]
    for v in views:
        paths=list(pieces(v['geom']))
        if len(paths)<5:continue
        cloud=np.vstack(paths);c=(cloud.max(0)+cloud.min(0))*.5
        paths=[p-c for p in paths];mid,vec=features(paths)
        eligible=abs(vec)>v['tol']*3
        if eligible.sum()<3:continue
        out.append(dict(id=v['id'],view=v['view'],tol=v['tol'],paths=paths,
                        mid=mid[eligible],vec=vec[eligible],span=float(np.ptp(cloud,axis=0).max())))
    return out
def shape_layers(doc):
    layers=defaultdict(list);circles=[];scale=physical(doc)
    for e in doc.modelspace():
        rec=doc.layers.get(e.dxf.layer)
        if rec.is_off() or rec.is_frozen() or rec.dxf.plot==0 or e.dxf.invisible:continue
        if e.dxftype()=='CIRCLE':
            circles.append((e.dxf.layer,complex(e.dxf.center.x,e.dxf.center.y)*scale,e.dxf.radius*scale))
        if e.dxftype() not in ALLOWED:continue
        if e.dxftype()=='LWPOLYLINE' and (e.has_arc or e.has_width):continue
        try:
            g=geometry(e,scale,.01)
            layers[e.dxf.layer].append((e,g))
        except ValueError:continue
    return {k:v for k,v in layers.items() if len(v)>=6},circles
def sample(rows):
    paths=[np.asarray(g.coords) for e,g in rows]
    centres,vec=features(paths)
    lengths=np.array([g.length for e,g in rows])
    boxes=sh.bounds([g for _,g in rows]);centres2=(boxes[:,:2]+boxes[:,2:])*.5
    return dict(rows=rows,mid=centres,vec=vec,length=lengths,tree=sh.STRtree(sh.points(centres2)),box=centres2)
def proposals(v,obs,scope,detail=False):
    # Each non-degenerate chord votes for both directions of a complex
    # similarity. Full-scale model space is physical. Detail scale is unknown.
    sm=v['mid'];sv=v['vec'];om=obs['mid'][scope];ov=obs['vec'][scope]
    tol=v['tol'];span=max(v['span'],1.)
    if len(om)<3:return
    if detail:
        ii,jj=np.where((abs(ov)[:,None]>abs(sv)[None,:]*.2)&(abs(ov)[:,None]<abs(sv)[None,:]*30))
    else:
        ii,jj=np.where(abs(abs(ov)[:,None]-abs(sv)[None,:])<tol*.15)
    if len(ii)<3:return
    for mirror in (False,True):
        a=np.conj(sv[jj]) if mirror else sv[jj]
        b=np.conj(sm[jj]) if mirror else sm[jj]
        z=ov[ii]/a
        if not detail:z=z/abs(z)
        w=np.concatenate([z,-z]);offset=np.concatenate([om[ii]-b*z,om[ii]+b*z])
        # Integer hashes are a shortlist only. Score every retained pose
        # directly against the geometries before accepting it.
        grid=max(.00002,tol*.04,span*.0000008)
        bins=(np.rint(w.real*2e5).astype('int64')*73856093 +
              np.rint(w.imag*2e5).astype('int64')*19349663 +
              np.rint(offset.real/grid).astype('int64')*83492791 +
              np.rint(offset.imag/grid).astype('int64')*49979687)
        keys,ix,num=np.unique(bins,return_index=True,return_counts=True)
        for h in np.argsort(-num)[:5]:
            if num[h]<3:break
            sel=np.where(bins==keys[h])[0]
            if len(set(ii[sel%len(ii)]))<3 or len(set(jj[sel%len(ii)]))<3:continue
            off=np.median(offset[sel].real)+1j*np.median(offset[sel].imag)
            m=np.median(w[sel].real)+1j*np.median(w[sel].imag)
            if abs(m)<.19 or not np.isfinite(m+off) or np.max(abs(w[sel]-m))>1.e-5 or np.max(abs(offset[sel]-off))>grid*2:continue
            if not detail:m=m/abs(m)
            yield m,off,mirror,int(num[h])
def moved(path,m,off,mirror):
    z=complex_xy(path)
    return xy((np.conj(z) if mirror else z)*m+off)

def render(v,m,off,mirror,clip=None):
    world=[moved(p,m,off,mirror) for p in v['paths']]
    g=sh.linestrings(np.vstack(world),indices=np.repeat(np.arange(len(world)),[len(p) for p in world]))
    if clip is not None:
        keep=sh.intersection(g[sh.intersects(g,clip)],clip)
        g=np.array([q for s in keep for q in lines(s) if q.length>1.e-5],dtype=object)
    return g
def correspond(src,obs,tol):
    if not len(src):return {},set()
    bb=sh.bounds(src)
    x,y=obs['tree'].query(sh.points((bb[:,:2]+bb[:,2:])*.5),predicate='dwithin',distance=tol)
    sizes=sh.length(src);used=set();hits={};candidates=[]
    for i,j in zip(x,y):
        if abs(sizes[i]-obs['length'][j])>tol:continue
        d=sh.hausdorff_distance(src[i],obs['rows'][j][1])
        if d<=tol:candidates.append((float(d),int(i),int(j)))
    # Do not let an identical duplicate claim a different sub-tolerance
    # source edge. Only separate them with exact, unique source evidence.
    exact={}
    for distance,i,j in candidates:
        if distance<=1.e-6:exact.setdefault(j,set()).add(i)
    for distance,i,j in sorted(candidates):
        if j in exact and i not in exact[j]:continue
        if i not in hits and j not in used:used.add(j);hits[i]=j
    return hits,used
def stability(geoms,hits,obs):
    """Independent orientation and translation fit from all matched endpoints.
    Constrain residuals in physical units, not by a count of matching objects.
    """
    p=[];q=[]
    for i,j in hits.items():
        a=complex_xy(np.array(geoms[i].coords)[[0,-1]])
        b=complex_xy(np.array(obs['rows'][j][1].coords)[[0,-1]])
        if np.linalg.norm(a-b[::-1])<np.linalg.norm(a-b):b=b[::-1]
        p.extend(a);q.extend(b)
    x=np.array(p);y=np.array(q)
    h=x-x.mean();target=y-y.mean()
    if np.linalg.norm(h)<1.e-9:return None
    z=np.vdot(h,target)/np.vdot(h,h)
    delta=y.mean()-x.mean()*z
    rms=math.sqrt(np.mean(abs(x*z+delta-y)**2))
    motion=np.max(abs(x*z+delta-x))
    return dict(rms_mm=float(rms),max_correction_mm=float(motion),rotation_delta_deg=math.degrees(np.angle(z)),scale_correction=float(abs(z)))
def locate(bank,obs,scope,circle=None,diagnostic=False):
    proposals_all=[]
    if len(scope)<3:return []
    clip=None
    if circle is not None:
        centre,radius=circle
        clip=sh.Point(centre.real,centre.imag).buffer(radius,quad_segs=256)
    for v in bank:
        for m,off,mirror,votes in proposals(v,obs,scope,clip is not None):
            if clip is not None and abs(off-centre)>v['span']*abs(m)+radius:continue
            proposals_all.append((votes,v,m,off,mirror))
    scored=[]
    for votes,v,m,off,mirror in sorted(proposals_all,key=lambda x:-x[0])[:90]:
        geoms=render(v,m,off,mirror,clip)
        if len(geoms)<5:continue
        # First reject coincidental repeated pitches using bound centres.
        bb=sh.bounds(geoms)
        mids=(bb[:,:2]+bb[:,2:])*.5
        a,b=obs['tree'].query(sh.points(mids),predicate='dwithin',distance=v['tol'])
        if len(np.unique(a))<max(4,len(geoms)*(.095 if diagnostic else .25)):continue
        hits,used=correspond(geoms,obs,v['tol'])
        if len(used)<4:continue
        size=sh.length(geoms);support=size[list(hits)].sum()
        coverage=float(support/size.sum());frac=len(used)/len(geoms)
        anchors=np.asarray([obs['box'][j] for j in used])
        area=sh.convex_hull(sh.multipoints(anchors)).area
        if area<max(v['tol']**2,np.prod(np.ptp(mids,axis=0))*.025):continue
        if coverage<(.12 if diagnostic else .30) or frac<(.10 if diagnostic else .26):continue
        fit=(coverage+frac)/2
        score=float(math.sqrt(len(used)*support)*fit)
        estimate=stability(geoms,hits,obs)
        if estimate is None:continue
        info=dict(fit=estimate,source_sha256=v['id'],view=v['view'],type='detail' if clip is not None else 'full',
            angle_deg=math.degrees(np.angle(m))%360,scale=float(abs(m)),origin_mm=[float(off.real),float(off.imag)],
            reflected=mirror,votes=votes,matched=len(used),expected=len(geoms),coverage=coverage,score=score,
            tolerance_mm=v['tol'])
        if circle:info['circle_mm']=[float(centre.real),float(centre.imag),float(radius)]
        scored.append(dict(info=info,geoms=geoms,used=used,hits=hits))
    return sorted(scored,key=lambda s:-s['info']['score'])
def compatible(a,b):
    # An equivalent symmetry must not change the proposed physical outline.
    if a['info']['source_sha256']!=b['info']['source_sha256']:return False
    aa=merged(a['geoms']);bb=merged(b['geoms']);tol=min(a['info']['tolerance_mm'],b['info']['tolerance_mm'])
    return not uncovered(aa,bb,tol) and not uncovered(bb,aa,tol)
def independent(ranked):
    accepted=[];pending=[]
    for i,r in enumerate(ranked):
        if any(len(r['used']&z['used'])>.15*len(r['used']) for z in accepted):continue
        info=r['info']
        if info['coverage']<.49 or info['matched']/info['expected']<.41:continue
        equivalent=False
        for alt in ranked[i+1:]:
            if alt['info']['score']<info['score']*.93:break
            if len(alt['used']&r['used'])<.48*min(len(alt['used']),len(r['used'])):continue
            if not compatible(r,alt):
                pending.append('COMPETING_GEOMETRY')
                info['competing']=alt['info'].copy()
                break
            equivalent=True
            if not alt['info']['reflected'] and info['reflected']:r=alt;info=r['info']
        if equivalent:info['equivalent_pose']=True
        if info['reflected']:pending.append('REFLECTION_REVIEW')
        limit=info['tolerance_mm']*.1*min(1.,info['scale'])
        if max(info['fit']['rms_mm'],info['fit']['max_correction_mm'])>limit:pending.append('UNSTABLE_REGISTRATION')
        accepted.append(r)
    return accepted,pending
def solve(doc,bank):
    groups,circles=shape_layers(doc)
    found=[]
    for name,rows in sorted(groups.items(),key=lambda kv:-len(kv[1])):
        obs=sample(rows);scope=np.arange(len(rows));full=np.ones(len(rows),bool)
        rims=[]
        for layer,c,r in circles:
            if layer==name:continue
            inside=abs(obs['mid']-c)<r+1.e-6
            # Large empty or almost empty rims are also evidence of an
            # unverified region. Do not silently drop them on multi-detail pages.
            large=r>=.06*np.ptp(obs['box'],axis=0).max()
            if r>0 and (sum(inside)>=4 or len(circles)==1 or large):
                rims.append((c,r,np.flatnonzero(inside)));full&=~inside
        ranked=locate(bank,obs,scope[full])
        poses,pending=independent(ranked)
        if not poses:continue
        for c,r,ids in rims:
            alts=locate(bank,obs,ids,(c,r))
            sel,issues=independent(alts)
            if len(sel)!=1:pending.append('UNRESOLVED_DETAIL')
            else:
                if abs(sel[0]['info']['scale']-1)<.005:pending.append('POSSIBLE_INDEX_CIRCLE')
                for p in poses:
                    if p['info']['type']=='full' and np.any(sh.distance(p['geoms'],sh.Point(c.real,c.imag))<r):
                        pending.append('CIRCLE_INTERSECTS_FULL_VIEW')
                poses+=sel;pending+=issues
        support=len(set().union(*(p['used'] for p in poses)))
        found.append((support,name,obs,poses,pending))
    found.sort(key=lambda x:-x[0])
    if not found:return None,None,[],['NO_RELIABLE_PLACEMENT']
    count,name,obs,poses,pending=found[0]
    if len(found)>1:pending.append('MULTIPLE_POSSIBLE_LAYERS')
    if count<.34*len(obs['rows']):pending.append('LOW_SUPPORT')
    return name,obs,poses,sorted(set(pending))

def diagnose_partial(doc,bank):
    """Tentative evidence only. Insufficient support always blocks edits."""
    groups,circles=shape_layers(doc);best=[];hints=[]
    for name,rows in sorted(groups.items(),key=lambda x:-len(x[1])):
        obs=sample(rows);mask=np.ones(len(rows),bool)
        for layer,centre,radius in circles:
            if name==layer:continue
            inside=abs(obs['mid']-centre)<radius
            if not inside.any():hints.append(dict(reason='EMPTY_DETAIL_UNVERIFIED',circle_mm=[centre.real,centre.imag,radius]))
            mask&=~inside
        ranked=locate(bank,obs,np.flatnonzero(mask),diagnostic=True)
        proposals=[]
        for i,r in enumerate(ranked):
            info=r['info']
            if info['matched']<6 or info['votes']<4:continue
            if any(len(r['used']&x['used'])>.18*len(r['used']) for x in proposals):continue
            if info['reflected']:continue
            alternatives=[p for p in ranked if p is not r and len(r['used']&p['used'])>.4*len(r['used']) and p['info']['score']>=.85*info['score']]
            if any(not compatible(r,x) for x in alternatives):continue
            proposals.append(r)
        if sum(len(q['used']) for q in proposals)>sum(len(q['used']) for q in best):best=proposals
    return best,hints
