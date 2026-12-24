"""Identify unrelated views on a sheet from a directory of raw STEP or IFC files.
No registered views, expected transforms, per-sheet model IDs or saved view bank.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,argparse,json,tempfile,shutil
import ezdxf,numpy as np,shapely as sh
from native14 import read,write,digest,backend
from raw_views import compute
from free_match import solve,segment_bank,correspond,sample
from unlinked import physical,plain,inspected,log_op
from repair_views import merged,uncovered

def derive(files,workers=1):
    sources=[];views=[];errors=[]
    if workers>1:
        with ProcessPoolExecutor(max_workers=workers) as pool:results=list(pool.map(compute,files))
    else:results=[compute(p) for p in files]
    for path,(got,rejected) in zip(files,results):
        hashcode=digest(path)
        if any(d['id']!=hashcode for d in got):raise ValueError('revision changed')
        sources.append(dict(sha256=hashcode,views=[v['view'] for v in got],rejected=rejected))
        if not got:errors.append(hashcode)
        views.extend(got)
    return segment_bank(views),dict(method='raw models / temporary memory only',sources=sources,unusable=errors)
def ownership(doc,name,tol,observed):
    checked=inspected(doc,name,tol)
    if len(checked)!=len(observed) or any(e is not t for (e,_),(t,_) in zip(checked,observed)):raise ValueError('unsupported layer entities')
def check_scope(doc,refs,allow=None):
    result=dict(status='HOLD',certified=False,views=[],proposed=[],applied=[],pending=[])
    name,obs,poses,pending=solve(doc,refs)
    result.update(layer=name,views=[p['info'] for p in poses],pending=pending)
    if not poses:
        from free_match import diagnose_partial
        tentative,hints=diagnose_partial(doc,refs)
        result['tentative_views']=[p['info'] for p in tentative]
        result['unverified_regions']=hints
        result['tentative_only']=True
        for p in tentative:
            for i,g in enumerate(p['geoms']):
                if i not in p['hits']:result['proposed'].append(log_op('add',g))
        return result
    tol=min(p['info']['tolerance_mm'] for p in poses)
    result['tolerance_mm']=tol
    rows=obs['rows']
    ownership(doc,name,tol,rows)
    expect=np.concatenate([p['geoms'] for p in poses])
    hits,used=correspond(expect,obs,tol)
    missing=[i for i in range(len(expect)) if i not in hits]
    extras=[i for i in range(len(rows)) if i not in used]
    result.update(expected=len(expect),observed=len(rows),matched=len(used))
    # Keep an intentional split if it provides exactly the same ink. Never
    # replace a unique overhang or a partly coincident curve with a guess.
    proposals=[];active=set(extras)
    if not missing and not extras and not pending:
        result['status']='MATCHED_SCOPE';return result
    if missing and extras:
        other=sh.STRtree([rows[j][1] for j in extras])
        unaccounted=[]
        for i in missing:
            g=expect[i]
            touching=[extras[j] for j in other.query(g,predicate='dwithin',distance=.000004) if extras[j] in active]
            fragments=[j for j in touching if rows[j][1].length<g.length and rows[j][1].difference(g.buffer(.000004)).length<.000004]
            if len(fragments)>=2 and abs(sum(rows[j][1].length for j in fragments)-g.length)<.00001:
                if not uncovered(g,merged([rows[j][1] for j in fragments]),.00001):
                    active.difference_update(fragments);continue
            unaccounted.append(i)
        missing=unaccounted
    for j in missing:proposals.append(log_op('add',expect[j]))
    boxes=[]
    for p in poses:
        a,b,c,d=sh.total_bounds(p['geoms'])
        boxes.append(sh.box(a,b,c,d).buffer(.32*max(c-a,d-b)))
    tree=sh.STRtree(expect)
    isolated=[]
    # A missing source file must not turn the remaining fragments of a
    # separate view into deletable linework. Distinguish translated source
    # edges from unexplained clusters, without looking at a fault manifest.
    lost=[expect[j] for j in missing]
    lengths=np.array([g.length for g in lost])
    for j in sorted(active):
        e,g=rows[j]
        near=tree.query(g,predicate='dwithin',distance=tol)
        overlap=[int(i) for i in near if abs(g.length-expect[i].length)<.00001 and sh.hausdorff_distance(g,expect[i])<.00001]
        duplicate=bool(overlap)
        if duplicate:
            if not any(i in hits and rows[hits[i]][0].dxftype()==e.dxftype() and plain(rows[hits[i]][0]) for i in overlap):
                pending.append('PROTECTED_COINCIDENCE')
        elif not any(zone.covers(g.centroid) for zone in boxes):
            pending.append('OUTSIDE_MATCHED_VIEWS')
        elif any(g.intersection(expect[i]).length>tol or (abs(g.length-expect[i].length)<=tol and sh.hausdorff_distance(g,expect[i])<=tol) for i in near):
            pending.append('PARTIAL_OVERLAP_OR_NEAR_PAIR')
        if not duplicate:
            from shapely.affinity import translate
            explained=False
            for h in np.flatnonzero(abs(lengths-g.length)<tol*.03):
                old=lost[h]
                dx=g.centroid.x-old.centroid.x;dy=g.centroid.y-old.centroid.y
                if sh.hausdorff_distance(g,translate(old,dx,dy))<=tol*.03:
                    explained=True;break
            if not explained:isolated.append(g)
        if not plain(e):pending.append('PROTECTED_OBJECT')
        proposals.append(log_op('redundant' if duplicate else 'remove',g,e))
    result['proposed']=proposals
    if isolated:
        lengths=sum(a.length for a in isolated)
        if len(isolated)>max(3,len(poses)*3) or lengths>.095*sum(q.length for q in expect):
            pending.append('UNEXPLAINED_GROUP')
        tree2=sh.STRtree(isolated)
        if any(len(tree2.query(g,predicate='dwithin',distance=tol))>=3 for g in isolated):
            pending.append('POSSIBLE_FOREIGN_VIEW')
        result['unexplained_entities']=len(isolated)
    if not proposals and not pending:result['status']='MATCHED_SCOPE';return result
    if len(active)>.50*len(rows):pending.append('UNEXPLAINED_CONTENT')
    if len(missing)>.58*len(expect):pending.append('EXCESSIVE_LOSS')
    # A self-consistent local shift can be an intentional revision. Only a
    # confirmed authoritative model permits bulk replacement on generated layers.
    if allow!=name:pending.append('MODEL_AUTHORITY_AND_OWNERSHIP_REQUIRED')
    result['pending']=sorted(set(pending))
    if pending:return result
    m=doc.modelspace();factor=physical(doc)
    for op in proposals:
        if op['op']=='add':
            pts=np.array(op['path'])/factor
            if len(pts)==2:m.add_line(*pts,dxfattribs={'layer':name})
            else:m.add_lwpolyline(pts,dxfattribs={'layer':name})
        else:m.delete_entity(doc.entitydb[op['handle']])
    result.update(status='REPAIRED_REVIEW',applied=proposals)
    return result

def protected(doc,layer):
    from repair_dwg import protect
    from model_reference import LAYERS
    if layer in LAYERS or any(e.dxf.layer in LAYERS for e in doc.modelspace()):raise ValueError('use registered workflow')
    if any(b.block.dxf.flags&12 for b in doc.blocks):raise ValueError('external references')
    specials=[]
    for e in doc.modelspace():
        if e.dxf.layer==layer:e.dxf.layer=LAYERS[0]
        elif e.dxftype()=='CIRCLE':
            d=e.dxf
            specials.append((d.layer,d.color,d.linetype,d.lineweight,tuple(round(k,6) for k in d.center),round(d.radius,6)))
            d.layer=LAYERS[0]
    return (protect(doc),sorted(specials))
def recheck(source,fresh,refs,report):
    layer=report['layer'];after=ezdxf.readfile(fresh)
    verification=check_scope(after,refs)
    previous=sorted((v['source_sha256'],v['view'],v['type']) for v in report['views'])
    now=sorted((v['source_sha256'],v['view'],v['type']) for v in verification['views'])
    if verification['status']!='MATCHED_SCOPE' or verification['layer']!=layer or previous!=now:
        raise ValueError('residual mismatch or changed association '+str(verification['pending'][:3]))
    for p in report['views']:
        alt=[s for s in verification['views'] if (s['source_sha256'],s['view'],s['type'])==(p['source_sha256'],p['view'],p['type'])]
        if not any(np.linalg.norm(np.subtract(s['origin_mm'],p['origin_mm']))<=p['tolerance_mm']*.1 and
                   abs(s['scale']-p['scale'])<1.e-5 and (p.get('equivalent_pose') or abs((s['angle_deg']-p['angle_deg']+180)%360-180)<.001) for s in alt):
            raise ValueError('pose drift on re-open')
    if protected(ezdxf.readfile(source),layer)!=protected(after,layer):raise ValueError('protected fields changed')
    return dict(status=verification['status'],post_edits=0,protected_fields_equal=True,views=verification['views'])
def run_dxf(src,out,refs,layer=None):
    src=Path(src);out=Path(out);out.mkdir(exist_ok=False,parents=True)
    first=digest(src)
    report={}
    try:
        doc=ezdxf.readfile(src);report=check_scope(doc,refs,layer)
        if report['status']=='REPAIRED_REVIEW':
            with tempfile.TemporaryDirectory(dir=out) as folder:
                path=Path(folder)/'candidate.dxf';doc.saveas(path)
                report['reopened']=recheck(src,path,refs,report)
                if digest(src)!=first:raise ValueError('input changed')
                with path.open('rb') as s,(out/'candidate.dxf').open('xb') as dst:shutil.copyfileobj(s,dst)
                report['output_sha256']=digest(out/'candidate.dxf')
    except Exception as exc:report.update(status='HOLD',pending=[str(exc)],applied=[],certified=False)
    report['input_sha256']=first
    write(out/'review.json',report)
    return report
def run_dwg(src,out,refs,layer,plan,dll):
    from repair_dwg import mt
    src=Path(src);out.mkdir(exist_ok=False,parents=True);key=digest(src)
    try:
        inp=out/'input';dst=out/'candidate'
        backend(src,inp,plan,dll,recheck=True)
        if digest(inp/'sheet.dwg')!=key:raise ValueError('DWG input copy changed')
        result=run_dxf(inp/'readback.dxf',out/'checked',refs,layer)
        if result['status']=='REPAIRED_REVIEW':
            backend(out/'checked/candidate.dxf',dst,plan,dll)
            result['native']=recheck(inp/'readback.dxf',dst/'readback.dxf',refs,result)
            if mt(inp)!=mt(dst) or digest(src)!=key:raise ValueError('dimension or source change')
            result['output_dwg_sha256']=digest(dst/'sheet.dwg')
    except Exception as exc:result=dict(status='HOLD',pending=[str(exc)],applied=[],certified=False)
    result['input_dwg_sha256']=key;write(out/'review.json',result);return result
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('models',type=Path);ap.add_argument('drawing',type=Path)
    ap.add_argument('--out',type=Path,required=True);ap.add_argument('--workers',type=int,choices=range(1,9),default=1)
    ap.add_argument('--model-authoritative-layer',help='Only for exclusive generated layer with approved model revision')
    ap.add_argument('--plot-factor',type=float);ap.add_argument('--dll',type=Path)
    args=ap.parse_args()
    files=sorted(p for p in args.models.iterdir() if p.suffix.lower() in ('.step','.stp','.ifc'))
    if not files:ap.error('no raw model files')
    args.out.mkdir(exist_ok=False,parents=True)
    try:
        refs,log=derive(files,args.workers);write(args.out/'sources.json',log)
        permission=None if log['unusable'] else args.model_authoritative_layer
        ext=args.drawing.suffix.lower()
        if ext=='.dwg':
            if not args.plot_factor or not np.isfinite(args.plot_factor) or args.plot_factor<=0:raise ValueError('positive plot factor required')
            plan=dict(scale=args.plot_factor,rows=[],frames=[],widths=[],table=[0,0])
            r=run_dwg(args.drawing,args.out/'sheet',refs,permission,plan,args.dll)
        elif ext=='.dxf':r=run_dxf(args.drawing,args.out/'sheet',refs,permission)
        else:raise ValueError('DWG or DXF only')
    except Exception as e:r=dict(status='HOLD',pending=[str(e)],certified=False)
    write(args.out/'summary.json',dict(status=r['status'],pending=r.get('pending',[]),certified=False))
    print(r['status'],r.get('pending',[])[:3])
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
