"""Identify a drawing layer without model ID or known sheet origin.
Use masked anonymous geometries from reference_bank. No title or file-name matching.
"""
from pathlib import Path
import argparse,sys,math,itertools
from collections import defaultdict,Counter
import numpy as np
import ezdxf,shapely as sh
from ezdxf import units
from native14 import read,write,digest
from outline_guard import _paths
from repair_views import uncovered,lines,merged,clear

ALLOWED=('LINE','LWPOLYLINE','SPLINE','ELLIPSE','CIRCLE','ARC')
def physical(doc):
    if doc.units not in (units.MM,units.IN):raise ValueError('unconfirmed drawing units')
    return 25.4 if doc.units==units.IN else 1.
def geometry(e,scale,tol):
    if e.dxftype() not in ALLOWED:raise ValueError('unsupported object on selected layer')
    seq=list(_paths(e,scale,tol))
    if len(seq)!=1:raise ValueError('segmented bulges require separate check')
    g=seq[0]
    if not g.is_valid or g.length<1.e-7:raise ValueError('degenerate entity')
    return g
def layers(doc):
    groups=defaultdict(list);factor=physical(doc)
    for e in doc.modelspace():
        if e.dxftype() not in ALLOWED:continue
        layer=doc.layers.get(e.dxf.layer)
        if layer.is_off() or layer.is_frozen() or not layer.dxf.plot or e.dxf.invisible:continue
        if e.dxf.hasattr('extrusion') and not e.dxf.extrusion.isclose((0,0,1)):continue
        for path in _paths(e,factor,.01):
            if path.length>1.e-7:groups[e.dxf.layer].append(np.asarray(path.coords))
    return {n:g for n,g in groups.items() if len(g)>=6}

def anchors(paths):
    # Unique vertices keep the signature stable under reversal and equivalent splits.
    # Bound each curve's vote so dense circles do not drown out an entire view.
    pts=np.vstack([p if len(p)<=12 else p[np.linspace(0,len(p)-1,12).astype(int)] for p in paths])
    return np.unique(np.round(pts,5),axis=0)
def orient(a,quarter,reflection):
    x,y=a.T
    if reflection:x=-x
    return np.stack([(x,y),(-y,x),(-x,-y),(y,-x)][quarter],axis=1)
def poses(paths):
    # Vote for translations with rare matching segment lengths, independent of handles.
    d=defaultdict(list)
    for g in paths:
        if len(g)!=2:continue
        length=round(math.dist(g[0],g[1]),4)
        d[length].append((g[0]+g[1])/2)
    return d
def shifts(db,lib):
    pairs=[]
    common=sorted(set(db)&set(lib),key=lambda u:(len(db[u])*len(lib[u]),-u))
    for x in common:
        if len(db[x])*len(lib[x])>200:continue
        pairs.extend((a,b) for a in db[x] for b in lib[x])
        if len(pairs)>80:break
    return pairs
def identify(doc,entries):
    observed=layers(doc)
    candidates=[]
    for layer,items in observed.items():
        pts=anchors(items);db=poses(items)
        extent=np.ptp(pts,axis=0)
        for entry in entries:
            tol=entry['tol']
            if not (0<tol<=.05):raise ValueError('invalid reference tolerance')
            g=[np.asarray(p) for p in entry['paths']];samples=anchors(g)
            target=np.ptp(samples,axis=0)
            if np.min(target)<=tol:continue
            pairs=shifts(db,poses(g))
            extreme=np.any(np.sort(extent)<np.sort(target)*.64) or np.any(np.sort(extent)>np.sort(target)*1.45)
            # Outlying spurious curves can distort a thin section's bounding box.
            # In that case require an independent three-segment translation vote.
            if extreme and len(pairs)<3:continue
            src,dst=(np.array(t) for t in zip(*pairs)) if pairs else (None,None)
            space=sh.STRtree(sh.points(pts))
            for mirror in [False,True]:
                for turn in range(4):
                    cloud=orient(samples,turn,mirror)
                    if len(pairs)<3 and np.any(abs(extent-np.ptp(cloud,axis=0))>.42*target.max()):continue
                    pos=[(pts.max(0)+pts.min(0)-cloud.max(0)-cloud.min(0))/2]
                    if pairs:
                        dif=src-orient(dst,turn,mirror)
                        votes=Counter(map(tuple,np.round(dif,4)))
                        if extreme and votes.most_common(1)[0][1]<3:continue
                        pos += [np.asarray(t) for t,c in votes.most_common(3) if c>=2]
                    def score(t):
                        ix,iy=space.query(sh.points(cloud+t),predicate='dwithin',distance=tol*.5)
                        both=min(len(np.unique(ix)),len(np.unique(iy)))
                        return 2*both/(len(pts)+len(samples))
                    ranked=[]
                    for delta in pos:
                        if any(math.dist(delta,d)<tol*.1 for _,d in ranked):continue
                        ranked.append((score(delta),delta))
                    for sc,delta in ranked:
                        candidates.append(dict(id=entry['id'],layer=layer,score=float(sc),turn=turn,mirror=mirror,translation_mm=delta.tolist()))
    candidates.sort(key=lambda x:-x['score'])
    if not candidates or candidates[0]['score']<.68:return None,candidates[:3],'NO_SUPPORTED_MATCH'
    if len(candidates)>1 and candidates[0]['score']-candidates[1]['score']<.085:return None,candidates[:3],'AMBIGUOUS'
    if candidates[0]['mirror']:return None,candidates[:3],'MIRROR_REVIEW'
    return candidates[0],candidates[:3],None

def plain(e):
    d=e.dxf
    if e.xdata or e.has_reactors() or e.has_extension_dict or e.has_hyperlink():return False
    if d.color!=256 or d.linetype.upper()!='BYLAYER' or d.lineweight!=-1 or d.invisible:return False
    if any(d.hasattr(x) for x in ('true_color','transparency','material_handle','plotstyle_handle')):return False
    if (d.hasattr('thickness') and abs(d.thickness)>1e-9) or abs(d.get('ltscale',1)-1)>1e-9:return False
    return True
def inspected(doc,layer,tol):
    rec=doc.layers.get(layer)
    if rec.is_locked() or rec.is_off() or rec.is_frozen() or not rec.dxf.plot:raise ValueError('layer not editable')
    rows=[]
    for e in doc.modelspace():
        if e.dxf.layer!=layer:continue
        d=e.dxf;t=e.dxftype()
        if t not in ALLOWED or e.dxf.invisible:raise ValueError('unsafe layer content')
        if t=='LWPOLYLINE' and (e.has_arc or e.has_width or abs(d.elevation)>1e-8):raise ValueError('variable width, bulge or elevation')
        if d.hasattr('extrusion') and not d.extrusion.isclose((0,0,1)):raise ValueError('non-XY extrusion')
        if (t=='LINE' and (abs(d.start.z)>1.e-8 or abs(d.end.z)>1.e-8)) or (t in ('ARC','CIRCLE','ELLIPSE') and abs(d.center.z)>1.e-8):raise ValueError('nonplanar object')
        if t=='SPLINE' and any(abs(p[2])>1.e-8 for p in itertools.chain(e.control_points,e.fit_points)):raise ValueError('3D spline')
        rows.append((e,geometry(e,physical(doc),tol)))
    return rows
def certified_paths(refs):
    # Distinguish nearly coincident source paths from an unreferenced copy.
    # Match to distinct source entities, well below the drawing tolerance.
    tree=sh.STRtree(refs)
    def find(g):
        candidates=[(sh.hausdorff_distance(g,refs[i]),int(i)) for i in tree.query(g,predicate='dwithin',distance=.000013)
                    if abs(refs[i].length-g.length)<.00002]
        close=[i for distance,i in candidates if distance<=.000012]
        return close[0] if len(close)==1 else None
    return find

def redundant(rows,tol=.01,source=None,notes=None):
    """Only entire geometries already drawn elsewhere, never a unique overhang."""
    gs=[g for e,g in rows];tree=sh.STRtree(gs)
    removed=set();issues=[]
    for i in sorted(range(len(rows)),key=lambda j:(gs[j].length,-j)):
        e,g=rows[i];n=g.length
        for j in tree.query(g,predicate='dwithin',distance=tol):
            if j==i or j in removed:continue
            other,h=rows[j]
            if h.length<n-1.e-6:continue
            eq=g.equals(h) or (abs(h.length-n)<.000001 and sh.hausdorff_distance(g,h)<.000001)
            sub=e.dxftype()==other.dxftype()=='LINE' and all(h.distance(sh.Point(a))<=.000001 for a in g.coords)
            if not (eq or sub):
                if n>tol*10 and abs(n-h.length)<=tol and sh.hausdorff_distance(g,h)<=tol:
                    x=source(g) if source else None;y=source(h) if source else None
                    if x is None or y is None or x==y:issues.append('NEAR_DUPLICATE')
                    elif notes is not None:notes.append(dict(kind='NEAR_PAIR_IN_SOURCE',paths=sorted([x,y])))
                if e.dxftype()==other.dxftype()=='LINE' and g.intersection(h).length>.00001:issues.append('PARTIAL_OVERHANG')
                continue
            if not (plain(e) and plain(other)) or e.dxftype()!=other.dxftype():
                issues.append('PROTECTED_COINCIDENCE');continue
            removed.add(i);break
    return removed,sorted(set(issues))
def log_op(op,g,e=None):
    d=dict(op=op,path=np.round(g.coords,7).tolist(),length_mm=g.length)
    if e is not None:d.update(handle=e.dxf.handle,entity=e.dxftype())
    return d
def coverage(ref,rows,tol):
    ink=merged([g for _,g in rows])
    if ink.is_empty:raise ValueError('empty selected layer')
    missing=uncovered(ref,ink,tol);surplus=uncovered(ink,ref,tol)
    return dict(missing_mm=sum(g.length for g in missing),extra_mm=sum(g.length for g in surplus),
                missing=[log_op('missing',g) for g in missing],extra=[log_op('extra',g) for g in surplus])
def plan(refs,rows,tol,notes=None):
    ref=merged(refs)
    before=coverage(ref,rows,tol)
    source=certified_paths(refs)
    duplicates,pending=redundant(rows,tol,source,notes)
    ops=[log_op('redundant',rows[i][1],rows[i][0]) for i in sorted(duplicates)]
    if (before['missing_mm']+before['extra_mm'])>.23*ref.length:return before,[],['CHECK_REVISION']
    if len(duplicates)>.13*len(rows):return before,[],['EXCESSIVE_DUPLICATES']
    if not before['missing'] and not before['extra']:return before,ops,pending
    for x in before['missing']:
        for y in before['extra']:
            a,b=np.array(x['path'])[[0,-1]];c,d=np.array(y['path'])[[0,-1]]
            if abs(x['length_mm']-y['length_mm'])<6*tol and min(math.dist(a-b,c-d),math.dist(a-b,d-c))<6*tol:
                pending.append('POSSIBLE_MOVE')
    suspects=sh.STRtree([sh.LineString(x['path']) for x in before['extra']])
    holes=sh.STRtree([sh.LineString(x['path']) for x in before['missing']])
    kept=[]
    for i,(e,g) in enumerate(rows):
        if i in duplicates:continue
        if not len(suspects.query(g,predicate="dwithin",distance=tol)):kept.append(g);continue
        bad=sum(h.length for h in uncovered(g,ref,tol))
        if bad>0:
            if bad<.9*g.length or not plain(e) or g.intersection(ref).length>tol:pending.append('PARTIAL_OR_PROTECTED:'+e.dxf.handle)
            else:ops.append(log_op('remove',g,e));continue
        kept.append(g)
    ink=merged(kept)
    for target in refs:
        if not len(holes.query(target,predicate="dwithin",distance=tol)):continue
        if not uncovered(target,ink,tol):continue
        # Reconstruct the missing segment from the source, preserving the exact
        # endpoints of existing collinear fragments. Do not span an opening.
        if len(target.coords)==2:
            a,b=np.array(target.coords);v=(b-a)/target.length
            support=[]
            for p in kept:
                if len(p.coords)!=2:continue
                xy=np.asarray(p.coords)-a
                if np.max(abs(xy[:,0]*v[1]-xy[:,1]*v[0]))>.00001:continue
                lo,hi=sorted(xy@v);lo=max(0.,lo);hi=min(hi,target.length)
                if hi-lo>.000001:support.append((lo,hi))
            end=0.;pieces=[]
            for lo,hi in sorted(support)+[(target.length,target.length)]:
                if lo-end>tol:pieces.append(sh.LineString([a+end*v,a+lo*v]))
                end=max(hi,end)
        else:
            if target.intersection(ink).length>tol or sum(q.length for q in uncovered(target,ink,tol))<.73*target.length:
                pending.append('PARTIAL_CURVE');continue
            pieces=[target]
        for g in pieces:
            # Detect sub-tolerance overlap even when exact intersection reports zero.
            exposed=sum(segment.length for segment in uncovered(g,ink,tol))
            risk=g.length-exposed>max(tol*6,g.length*.05)
            if risk and len(g.coords)>2:
                # Permit the original composite path only if *each* nearby
                # run is a distinct independent source object. Preserve both.
                nearby=[h for h in kept if h.distance(g)<=tol and h.intersection(g.buffer(tol)).length>tol*3]
                own=source(g)
                if nearby and own is not None and all(source(h) not in (None,own) for h in nearby):
                    risk=False
                    if notes is not None:notes.append(dict(kind='CLOSE_RETURN_IN_SOURCE',index=own))
            if (risk or g.length<tol*6 or uncovered(g,ref,tol*.1) or g.intersection(ink).length>tol):pending.append('UNCERTAIN_GAP')
            else:ops.append(log_op('add',g))
    return before,ops,sorted(set(pending))
def evaluate(doc,entries,allow=False,claimed_layer=None):
    q,candidates,reason=identify(doc,entries)
    result=dict(status='HOLD',candidates=candidates,applied=[],proposed=[],pending=[],certified=False)
    if not q:
        result['pending']=[reason];return result
    entry=next(entry for entry in entries if entry['id']==q['id'])
    tol=entry['tol'];layer=q['layer']
    paths=[sh.LineString(orient(np.asarray(g),q['turn'],q['mirror'])+q['translation_mm']) for g in entry['paths']]
    rows=inspected(doc,layer,tol)
    result['notices']=[]
    before,ops,pending=plan(paths,rows,tol,result['notices'])
    result.update(match=q,before=before,proposed=ops,pending=pending,tol=tol,source_sha256=entry['source_sha256'])
    if pending:return result
    if not ops:
        if not before['missing'] and not before['extra']:result['status']='MATCHED_SCOPE'
        return result
    if not allow or claimed_layer!=layer:
        result['pending'].append('REVIEW_LAYER_OWNERSHIP');return result
    m=doc.modelspace();factor=physical(doc)
    for op in ops:
        if op['op']=='add':
            points=np.array(op['path'])/factor
            if len(points)==2:m.add_line(*points,dxfattribs={'layer':layer})
            else:m.add_lwpolyline(points,dxfattribs={'layer':layer})
        else:m.delete_entity(doc.entitydb[op['handle']])
    rows=inspected(doc,layer,tol);post=coverage(merged(paths),rows,tol)
    dups,blocks=redundant(rows,tol,certified_paths(paths))
    if post['missing'] or post['extra'] or dups or blocks:
        result['pending'].append('RESIDUAL_AFTER_EDIT');return result
    result.update(status='REPAIRED_REVIEW',applied=ops,after=post)
    return result
def review(src,bank,output,allow=False,layer=None):
    import tempfile,shutil
    output=Path(output);output.mkdir(exist_ok=False,parents=True)
    src=Path(src);first=digest(src)
    try:
        entries=[read(p) for p in sorted(Path(bank).glob('*.json'))]
        if len(entries)<2:raise ValueError('need a candidate library with alternatives')
        doc=ezdxf.readfile(src)
        info=evaluate(doc,entries,allow,layer)
        if info['status']=='REPAIRED_REVIEW':
            with tempfile.TemporaryDirectory(dir=output) as temp:
                tmp=Path(temp)/'test.dxf';doc.saveas(tmp)
                check=evaluate(ezdxf.readfile(tmp),entries)
                if check['status']!='MATCHED_SCOPE' or check['match']['id']!=info['match']['id'] or check['match']['layer']!=info['match']['layer']:
                    raise ValueError('reopened candidate differs, discard')
                if digest(src)!=first:raise ValueError('input changed')
                dst=output/'candidate.dxf'
                with tmp.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b)
                info.update(reopened=check['status'],output_sha256=digest(dst))
    except Exception as exc:info=dict(status='HOLD',pending=[str(exc)],applied=[],certified=False)
    info['input_sha256']=first
    write(output/'review.json',info);return info
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('drawing',type=Path)
    p.add_argument('bank',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--confirmed-layer',help='Explicit consent to edit only this exclusive generated layer on a copy')
    a=p.parse_args()
    r=review(a.drawing,a.bank,a.out,a.confirmed_layer is not None,a.confirmed_layer)
    print(r['status'],r.get('pending',[])[:3],len(r['applied']))
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
