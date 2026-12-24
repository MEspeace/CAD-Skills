"""Read-only symmetry and duplicate screening on unregistered native DXFs.
The opposite side is a hypothesis. No mirrored geometry is written here.
"""
from collections import Counter, defaultdict
import math
import ezdxf
import numpy as np
from ezdxf import path,disassemble
from sheet_relations import physical,visible

def primitives(doc):
    f=physical(doc);skipped=Counter()
    rows=[]
    for entity in doc.modelspace():
        if not visible(doc,entity):
            skipped['hidden']+=1
            continue
        if entity.dxftype() not in ('INSERT','LINE','ARC','CIRCLE','LWPOLYLINE','SPLINE'):
            skipped[entity.dxftype()]+=1
            continue
        if entity.dxftype()=='INSERT':
            block=entity.block()
            if block is None or block.block.dxf.flags & 12:
                skipped['XREF']+=1
                continue
        for e in disassemble.recursive_decompose([entity]):
            t=e.dxftype();d=e.dxf
            if t not in ('LINE','ARC','CIRCLE','LWPOLYLINE','SPLINE') or not visible(doc,e):
                skipped[t]+=1
                continue
            if d.hasattr('extrusion') and not d.extrusion.isclose((0,0,1)):
                skipped['EXTRUSION']+=1
                continue
            if t=='CIRCLE':
                g=np.array([d.center]);r=d.radius*f
            elif t=='LINE':
                g=np.array([d.start,d.end]);r=0.
            else:
                g=np.array(list(path.make_path(e).flattening(.005/f,segments=4)));r=0.
            if len(g)==0 or not np.isfinite(g).all() or abs(g[:,2]).max()>1.e-5:
                skipped['NONPLANAR_OR_EMPTY']+=1
                continue
            p=g[:,:2]*f
            if r==0 and len(p)<2:continue
            rows.append((entity.dxf.handle,e.dxf.layer,t,p,r))
            if len(rows)>30000:raise ValueError('SCAN_LIMIT')
    return rows,dict(skipped)

def signature(layer,t,p,r):
    a=tuple(map(tuple,np.round(p,4)))
    return layer,t,round(float(r),4),min(a,a[::-1])

def translated(rows):
    """Read-only correlated copy detection. Decide direction from
    connectivity to original endpoints, never from handle order."""
    inc=Counter();parts=defaultdict(list);source_count=Counter(r[0] for r in rows)
    allxy=[]
    def ends(points):
        return {tuple(x) for x in points[[0,-1]].round(4)}
    for h,l,t,p,r in rows:
        inc.update(ends(p));allxy.extend([p.min(0),p.max(0)])
        if source_count[h]!=1:continue
        c=(p.min(0)+p.max(0))*.5
        k=signature(l,t,p-c,r)
        parts[k].append((h,p,c))
    if not allxy:return []
    limit=float(max(np.ptp(np.array(allxy),axis=0)))*.01
    candidates=defaultdict(list)
    for k,objects in parts.items():
        if not 2<=len(objects)<=160:continue
        for j,(h,p,c) in enumerate(objects):
            for other,q,d in objects[:j]:
                v=(d-c).round(4)
                if min(abs(v))<1e-4 or np.linalg.norm(v)>limit:continue
                pair=[(h,p),(other,q)]
                if v[0]<0:v=-v;pair.reverse()
                candidates[tuple(v)].append((pair,k))
    result=[]
    for shift,items in candidates.items():
        if len({k for _,k in items})<4:continue
        freq=Counter(h for pair,k in items for h,p in pair)
        if max(freq.values())>1:continue
        votes=[0,0]
        for pair,k in items:
            a,b=[sum(inc[pt]>1 for pt in ends(p)) for h,p in pair]
            if a!=b:votes[int(b>a)]+=1
        if max(votes)<3 or min(votes)*5>max(votes):continue
        i=int(votes[0]>votes[1])
        for pair,k in items:
            h,p=pair[i]
            if any(inc[pt]>1 for pt in ends(p)):continue
            result.append(dict(handle=h,other=pair[1-i][0],shift_mm=list(map(float,shift if i==1 else np.negative(shift))),endpoint_votes=votes))
    affected=Counter(r['handle'] for r in result)
    return [r for r in result if affected[r['handle']]==1]

def scan(doc):
    rows,skipped=primitives(doc)
    ids=defaultdict(list);meta={};families=defaultdict(list)
    for h,l,t,p,r in rows:
        s=signature(l,t,p,r);ids[s].append(h);meta[s]=(l,t,p,r)
    duplicates=[dict(handles=h,layer=s[0],kind=s[1],count=len(h)-1)
                for s,h in ids.items() if len(set(h))>1]
    for s,(l,t,p,r) in meta.items():
        c=(p.min(0)+p.max(0))*.5
        families[(l,t,round(float(r),4),len(p),*np.ptp(p,axis=0).round(4))].append(c)
    votes=Counter()
    for family in families.values():
        if len(family)<2 or len(family)>180:continue
        for j,c in enumerate(family):
            for d in family[:j]:
                for i in (0,1):
                    if abs(c[1-i]-d[1-i])<1.e-4 and abs(c[i]-d[i])>1.e-4:
                        votes[i,round(float((c[i]+d[i])/2),5)]+=1
    axes=[];hints=[]
    for (i,v),count in votes.most_common(10):
        if count<3:break
        paired=set();missing=[]
        for s,(l,t,p,r) in meta.items():
            q=p.copy();q[:,i]=2*v-p[:,i]
            other=signature(l,t,q,r)
            if other==s:continue
            if other in ids:
                paired.add(s)
            else:missing.append((s,q))
        support=len(paired)/max(1,len(paired)+len(missing))
        if support<.42 or len(paired)<6:continue
        axes.append(dict(coordinate='xy'[i],value_mm=v,support=support,matched=len(paired)))
        # Do not aggregate votes from alternative axes. A suggested entity
        # could just as easily be a legitimate exception or an extra.
        if len(axes)==1:
            for s,q in missing:
                l,t,_,r=meta[s]
                hints.append(dict(source_handle=ids[s][0],layer=l,kind=t,points_mm=q.tolist(),radius_mm=r))
    from wall_evidence import hints as wall_hints
    return dict(shifted=translated(rows),wall_candidates=wall_hints(doc),screened=len(rows),skipped=skipped,duplicates=duplicates,axes=axes,
                mirrored_candidates=hints,unresolved='NO_APPROVED_EQUALITY_OR_HAND. Suggestions only.')
