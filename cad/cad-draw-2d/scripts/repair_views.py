"""Bidirectional edge review on two registered, generated layers. Only edits a new copy."""
from pathlib import Path
import argparse,math,sys,json
import numpy as np
import shapely as sh
import ezdxf
from ezdxf import units
from native14 import read,write,digest
from model_reference import LAYERS,witness
from outline_guard import _paths

def lines(g):
    if g.is_empty or g.length<1e-7:return []
    if g.geom_type in ('LineString','LinearRing'):return [g]
    return [c for e in g.geoms for c in lines(e)]
def merged(values):
    return sh.union_all(values,grid_size=.000001)
def uncovered(src,other,tol):
    # Removing coincident support first keeps the neighbourhood query local on large plans.
    diff=sh.difference(src,other,grid_size=1.e-6)
    if diff.is_empty:return []
    tree=sh.STRtree(lines(other))
    result=[]
    for g in lines(diff):
        close=tree.geometries.take(tree.query(g,predicate='dwithin',distance=tol*1.1))
        piece=g if not len(close) else g.difference(sh.union_all(close).buffer(tol))
        result.extend(lines(piece))
    return lines(sh.line_merge(merged(result))) if result else []
def views(doc,view):
    code={'mm':units.MM,'in':units.IN}[view['unit']]
    if doc.units!=code:raise ValueError('unit mismatch')
    factor=units.conversion_factor(doc.units,units.MM)
    result={l:[] for l in LAYERS}
    for layer in LAYERS:
        record=doc.layers.get(layer)
        if record.is_off() or record.is_frozen() or record.is_locked() or record.dxf.plot==0:raise ValueError('ineligible layer '+layer)
    for e in doc.modelspace():
        if e.dxf.layer not in result:continue
        if e.dxftype() not in ('LINE','LWPOLYLINE') or e.dxf.invisible or (e.dxftype()=='LWPOLYLINE' and (e.has_arc or e.dxf.const_width)):
            raise ValueError('nonlinear, hidden or unsupported managed entity '+e.dxf.handle)
        if (e.dxftype()=='LINE' and max(abs(e.dxf.start.z),abs(e.dxf.end.z))>1e-8) or (e.dxftype()=='LWPOLYLINE' and abs(e.dxf.elevation)>1.e-8):
            raise ValueError('non-planar geometry')
        for path in _paths(e,factor,.001):
            if path.length>1.e-7:result[e.dxf.layer].append((e,path))
    return result,factor

def locate(g):
    return dict(start_mm=list(g.coords[0]),end_mm=list(g.coords[-1]),length_mm=g.length,bounds_mm=list(g.bounds))
def measure(doc,view,refs,tol):
    entities,factor=views(doc,view)
    gaps={};report={}
    for name in LAYERS:
        site=merged([g for e,g in entities[name]])
        if site.is_empty:raise ValueError('empty view, check registration')
        miss=uncovered(refs[name],site,tol);extra=uncovered(site,refs[name],tol)
        gaps[name]=(miss,extra)
        report[name]=dict(missing=list(map(locate,miss)),extra=list(map(locate,extra)),
            reference_mm=refs[name].length,drawn_mm=site.length)
    return report,gaps,entities,factor
def clear(report):
    return all(not (info['missing'] or info['extra']) for info in report.values())
def endpoint(a,b,points,tol):
    direction=a-b;direction=direction/np.linalg.norm(direction);d=points-a
    along=d@direction
    transverse=abs(d[:,0]*direction[1]-d[:,1]*direction[0])
    # At a tangency the tolerance buffer may hide a surprisingly long tail.
    # Prefer a collinear model vertex or an existing break endpoint over an arc sample.
    reach=min(tol*120,np.linalg.norm(a-b)*.45)
    choices=np.flatnonzero((along>=-1.e-5)&(along<reach)&(transverse<max(.000025,tol*.001)))
    if not len(choices):choices=np.flatnonzero((along>=-1.e-5)&(along<tol*5)&(transverse<tol*.45))
    if not len(choices):return a
    # Recover the exact endpoints which were clipped by the matching buffer.
    i=min(choices,key=lambda k:abs(along[k])+2*transverse[k])
    return points[i]
def reassess(layer,items,reference,second,tol):
    # Escalate large changes. Two section calculations must agree and the
    # remaining ink must locate at least three non-collinear reference points.
    if second is None:return False
    peer=second()[layer]
    if uncovered(reference,peer,tol) or uncovered(peer,reference,tol):return False
    same=reference.intersection(merged([path for _,path in items]).buffer(tol))
    if same.length<.6*reference.length:return False
    return same.convex_hull.area>.55*reference.convex_hull.area>tol*tol

def plan(gaps,entities,refs,tol,second=None):
    actions=[];pending=[]
    delta=sum(g.length for part in gaps.values() for group in part for g in group)
    if delta>.12*sum(g.length for g in refs.values()):
        return [],['CHECK_REGISTRATION_OR_REVISION:sheet']
    # A coherent displacement of a run can indicate a design change. Do not
    # automatically sanction paired, equal-length translations as deletions.
    for name,(miss,extra) in gaps.items():
        for m in miss:
            for x in extra:
                if abs(m.length-x.length)>tol*6:continue
                a,b=np.array(m.coords)[[0,-1]];c,d=np.array(x.coords)[[0,-1]]
                if min(np.linalg.norm((b-a)-(d-c)),np.linalg.norm((b-a)+(d-c)))<=6*tol:
                    return [],['CHECK_TRANSLATED_RUN:'+name]
    for layer,(missing,extra) in gaps.items():
        if not (missing or extra):continue
        ref=refs[layer];items=entities[layer]
        if sum(g.length for g in missing+extra)>.16*ref.length and not reassess(layer,items,ref,second,tol):
            pending.append('CHECK_REGISTRATION_OR_REVISION:'+layer);continue
        if extra:
            err=merged(extra).buffer(.00001)
            sh.prepare(err)
            for e,g in items:
                if not sh.intersects(err,g):continue
                bad=g.intersection(err).length
                if bad<tol*.2:continue
                if (e.dxftype()!='LINE' or bad<g.length*.94 or g.intersection(ref).length>tol or
                     e.dxf.color!=256 or e.dxf.linetype.upper()!='BYLAYER' or bool(e.xdata) or e.has_reactors() or e.has_extension_dict):
                    pending.append('MIXED_OR_PROTECTED:'+e.dxf.handle);continue
                actions.append(dict(op='remove',handle=e.dxf.handle,layer=layer,**locate(g)))
        removals={op['handle'] for op in actions if op['op']=='remove'}
        retained=[g for e,g in items if e.dxf.handle not in removals]
        coords=np.vstack([sh.get_coordinates(ref)]+[sh.get_coordinates(g) for g in retained])
        existing=merged(retained)
        proposed=[]
        for path in missing:
            a,b=np.array(path.coords[0]),np.array(path.coords[-1]);straight=sh.LineString([a,b])
            if path.length<tol*8 or sh.hausdorff_distance(path,straight)>tol*.25:
                pending.append('SMALL_OR_CURVED_GAP:'+layer);continue
            ends=[endpoint(a,b,coords,tol),endpoint(b,a,coords,tol)]
            replacement=sh.LineString(ends)
            if replacement.length<tol or uncovered(replacement,ref,tol):
                pending.append('UNSUPPORTED_EXTENSION:'+layer);continue
            # Even small legitimate openings must remain open. Probe newly
            # covered support at a stricter distance than the search buffer.
            if (uncovered(replacement,ref,tol*.1) or replacement.intersection(existing).length>tol or
                any(replacement.intersection(other).length>tol for other in proposed)):
                pending.append('AMBIGUOUS_GAP_OR_OVERLAP:'+layer);continue
            proposed.append(replacement)
            actions.append(dict(op='add',layer=layer,**locate(replacement)))
    return actions,pending

def restore(source,dest,view,refs,tol,allow=False,second=None):
    source=Path(source);dest=Path(dest)
    if dest.exists():raise FileExistsError(dest)
    first=digest(source);doc=ezdxf.readfile(source)
    before,gaps,entities,factor=measure(doc,view,refs,tol)
    result=dict(before=before,status='MATCHED_SCOPE' if clear(before) else 'HOLD',source_sha256=first,
                tolerance_mm=tol,proposed=[],applied=[],pending=[],certified=False)
    if clear(before):return result
    ops,pending=plan(gaps,entities,refs,tol,second)
    result.update(proposed=ops,pending=pending)
    if not allow or pending or not ops:return result
    stamp='SRC-'+view['source_sha256'][:12]
    marks=[e.dxf.text for e in doc.modelspace().query('TEXT') if e.dxf.text.startswith('MODEL   /   ')]
    if view.get('source_revision')!=stamp or marks!=['MODEL   /   '+stamp]:
        result['pending'].append('UNCONFIRMED_SOURCE_REVISION');return result
    # Work on a disposable in-memory copy. Never modify other layers or overwrite the source.
    m=doc.modelspace()
    for op in ops:
        if op['op']=='remove':m.delete_entity(doc.entitydb[op['handle']])
        else:m.add_line(np.array(op['start_mm'])/factor,np.array(op['end_mm'])/factor,dxfattribs={'layer':op['layer']})
    after=measure(doc,view,refs,tol)[0];result['attempted']=after
    if not clear(after):
        result['pending'].append('RESIDUAL_DIFFERENCE');return result
    if digest(source)!=first:raise ValueError('drawing changed')
    import tempfile,shutil
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        stage=Path(t)/'draft.dxf';doc.saveas(stage)
        result['after']=measure(ezdxf.readfile(stage),view,refs,tol)[0]
        if not clear(result['after']):result['pending'].append('SERIALIZATION_CHANGE');return result
        with stage.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
    result.update(status='REPAIRED_REVIEW',applied=ops,output_sha256=digest(dest))
    return result
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('model',type=Path);ap.add_argument('drawing',type=Path)
    ap.add_argument('--view',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--repair-managed',action='store_true',help='Only for confirmed, exclusively generated layers')
    args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=False)
    try:
        view=read(args.view)
        refs,proof,tol=witness(args.model,view)
        from model_reference import corroborate
        def extra_check():
            proof['second_method']=True
            return corroborate(args.model,view)
        result=restore(args.drawing,out/'repaired.dxf',view,refs,tol,args.repair_managed,extra_check)
        result['model']=proof;result['view_sha256']=digest(args.view)
    except Exception as exc:
        result=dict(status='HOLD',reason=str(exc),certified=False)
    write(out/'review.json',result);print(result['status'])
    return 1 if result['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
