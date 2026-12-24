"""Recover empty aligned detail/section studies from drawing evidence and raw models.
Read-only until the user confirms an exclusive layer and an authoritative model.
"""
from pathlib import Path
import argparse,sys,json,tempfile,shutil
from concurrent.futures import ProcessPoolExecutor
import numpy as np,shapely as sh,ezdxf
from raw_views import compute
from native14 import read,write,digest,backend
from registered import pieces
from raw_review import protected
from intent_marks import circles_and_cut,Hold,need,single,close
from section_intent import cut,topology
from unlinked import inspected,plain,physical,log_op
from free_match import sample,correspond
from repair_views import lines

def load_models(paths,workers=1):
    files=list(paths)
    if workers>1:
        with ProcessPoolExecutor(workers) as pool:vv=list(pool.map(compute,files))
    else:vv=[compute(f) for f in files]
    models=[];audit=[]
    for f,(views,errors) in zip(files,vv):
        h=digest(f)
        need(all(v['id']==h for v in views),'SOURCE_CHANGED')
        for v in views:
            v['paths']=list(pieces(v['geom']))
            v['bounds']=np.array(v['geom'].bounds).reshape(2,2)
        audit.append(dict(source_sha256=h,views=[v['view'] for v in views],excluded=errors))
        if views:models.append((f,h,views))
    return models,audit
def placements(geom,box,tolerance):
    limits=np.array(geom.bounds).reshape(2,2)
    if np.max(abs(np.ptp(limits,0)-box['extent']))>tolerance:return None
    off=box['centre']-limits.mean(0)
    test=sh.points(box['witness']-off)
    if np.max(sh.distance(geom,test))>tolerance:return None
    return off
def group_layer(doc,area):
    # Locate the network with actual support inside the dimensioned companion view.
    layer_counts={};scale=physical(doc)
    for e in doc.modelspace().query('LINE LWPOLYLINE'):
        if e.dxftype()=='LWPOLYLINE':
            if e.closed or e.has_arc:continue
            p=np.array(e.get_points('xy'))*scale
        else:p=np.array([list(e.dxf.start)[:2],list(e.dxf.end)[:2]])*scale
        if not len(p):continue
        q=area['bounds']
        if np.all((p>=q[0]-.01)&(p<=q[1]+.01)):
            layer_counts[e.dxf.layer]=layer_counts.get(e.dxf.layer,0)+1
    substantial=[k for k,v in layer_counts.items() if v>=4]
    return single(substantial,'AMBIGUOUS_OR_MISSING_RELATED_LAYER')
def support(paths,observed,tol):
    geoms=[sh.LineString(p) for p in paths];hits,_=correspond(geoms,observed,tol)
    lengths=sh.length(geoms);n=len(hits)
    return dict(objects=n,fraction=float(n/len(paths)),length_fraction=float(sum(lengths[j] for j in hits)/sum(lengths)))
def source_candidates(doc,models,regions,marks):
    main,aux,sec=regions
    name=group_layer(doc,aux);rows=inspected(doc,name,.01);obs=sample(rows)
    pairs=[]
    for f,h,views in models:
        for companion in views:
            tol=companion['tol']
            at=placements(companion['geom'],aux,tol)
            if at is None:continue
            shown=[p+at for p in companion['paths']]
            ev=support(shown,obs,tol)
            if ev['objects']<4 or ev['length_fraction']<.50 or ev['fraction']<.4:continue
            for primary in views:
                if primary is companion:continue
                if primary['meta'].get('plane',{}).get('axis',2)!=2:continue
                if marks['level_mm'] is not None and abs(primary['meta'].get('plane',{}).get('level_mm',float('inf'))-marks['level_mm'])>.0001:continue
                pos=placements(primary['geom'],main,tol)
                if pos is None:continue
                paths=[p+pos for p in primary['paths']]
                found=support(paths,obs,tol)
                pairs.append((f,h,views,primary,companion,paths,shown,pos,at,ev,found))
    need(len(pairs)>0,'NO_DUAL_VIEW_MODEL')
    # Require positive evidence in surviving parent entities. Different storeys
    # may have the same outside dimensions yet different interior members.
    resolved='cut elevation' if marks['level_mm'] is not None else 'paired orthographic envelopes'
    if len(pairs)>1 and len({row[1] for row in pairs})==1:
        box=sh.box(*main['bounds'][0],*main['bounds'][1]).buffer(.00001)
        existing=[g for e,g in rows if box.covers(g)]
        if existing:
            valid=[]
            for pair in pairs:
                ink=sh.union_all([sh.LineString(p) for p in pair[5]])
                if all(g.difference(ink.buffer(pair[3]['tol'])).length<.00001 for g in existing):
                    valid.append(pair)
            if len(valid)==1:
                pairs=valid;resolved='surviving parent geometry'
    return name,obs,pairs,resolved

def place_sources(doc,models,regions,marks):
    name,obs,pairs,resolved=source_candidates(doc,models,regions,marks)
    return reconstruct(name,obs,single(pairs,'AMBIGUOUS_MODEL_REVISION'),resolved,regions,marks)

def reconstruct(name,obs,pair,resolved,regions,marks):
    sec=regions[2]
    f,h,views,parent,other,pp,sp,pos,at,ev,found=pair
    need(digest(f)==h,'MODEL_CHANGED')
    level=round(marks['cut_ends_mm'][0][1]-pos[1],7)
    # The arrow tips define the physical cut. No movement to a neighbouring plane.
    geometry,proof=cut(f,views,parent,level)
    tol=parent['tol']
    from shapely.affinity import scale as resize
    if marks['direction']<0:geometry=resize(geometry,xfact=-1,yfact=1,origin=(0,0))
    secpos=placements(geometry,sec,tol)
    need(secpos is not None,'SECTION_BOUNDS_OR_ARROW_CONFLICT')
    # Apply the indicated viewing direction before splitting section curves.
    section=[p+secpos for p in pieces(geometry)]
    spot,dest=np.asarray(marks['centre_mm']),np.asarray(marks['target_mm'])
    circle=sh.Point(dest).buffer(marks['radius_mm'],quad_segs=256)
    window=[]
    for src in pp:
        for part in lines(sh.LineString((src-spot)*marks['zoom']+dest).intersection(circle)):
            if part.length>1.e-5:window.append(np.array(part.coords))
    need(len(window)>=2,'INSUFFICIENT_DETAIL_TOPOLOGY')
    need(digest(f)==h,'MODEL_CHANGED')
    evidence=dict(source_sha256=h,resolved_by=resolved,parent=parent['view'],related=other['view'],related_support=ev,
        parent_support=found,cut=proof,parent_topology=parent['meta'],related_topology=other['meta'],
        detail_objects=len(window),parent_translation_mm=pos.tolist(),related_translation_mm=at.tolist(),
        section_translation_mm=secpos.tolist(),detail_parent_mm=(spot-pos).tolist())
    return name,obs,[pp,sp,section,window],evidence,tol
def evaluate(doc,models,allowed_layer=None,approved_revisions=None):
    regions,marks=circles_and_cut(doc)
    placement=place_sources(doc,models,regions,marks)
    return propose(doc,marks,regions,placement,allowed_layer,approved_revisions)

def propose(doc,marks,regions,placement,allowed_layer=None,approved_revisions=None):
    name,obs,views,evidence,tol=placement
    if approved_revisions is not None:
        need(evidence['source_sha256'] in approved_revisions,'UNAPPROVED_MODEL_REVISION')
    rows=obs['rows']
    keys=['parent','related','section','detail']
    labels=[keys[i] for i,q in enumerate(views) for _ in q]
    projected=[sh.LineString(p) for q in views for p in q]
    hits,used=correspond(projected,obs,tol)
    actions=[];pending=[]
    report=dict(status='HOLD',certified=False,marks=marks,evidence=evidence,layer=name,
        tolerance_mm=tol,matched=len(used),observed=len(rows),expected=len(projected),
        applied=[],pending=pending,proposed=actions,views={})
    for i,title in enumerate(keys):
        ids=[j for j,v in enumerate(labels) if v==title]
        report['views'][title]=dict(total=len(ids),present=sum(j in hits for j in ids),
            bounds_mm=sh.total_bounds([projected[j] for j in ids]).tolist())
    extra=[j for j in range(len(rows)) if j not in used]
    for i,g in enumerate(projected):
        if i not in hits:actions.append(dict(view=labels[i],**log_op('add',g)))
    zones=[sh.box(*p['bounds'][0],*p['bounds'][1]) for p in regions]
    index=sh.STRtree(projected)
    for j in extra:
        e,g=rows[j]
        near=index.query(g,predicate='dwithin',distance=tol)
        if not plain(e) or e.dxftype()!='LINE':pending.append('PROTECTED_OR_NONLINEAR_EXTRA')
        if any(g.intersection(projected[t]).length>tol or sh.hausdorff_distance(g,projected[t])<=tol*2 for t in near):
            pending.append('OVERLAPPING_OR_NEARBY_GEOMETRY')
        z=[k for k,zone in enumerate(zones) if zone.buffer(.10*max(regions[k]['extent'])).covers(g.centroid)]
        if len(z)!=1:pending.append('OUTSIDE_SUPPORTED_VIEWS')
        actions.append(dict(view=keys[z[0]] if len(z)==1 else 'unknown',**log_op('remove',g,e)))
    if len(extra)>3:pending.append('UNEXPLAINED_GEOMETRY')
    if not actions and not pending:
        report['status']='MATCHED_SCOPE';return report
    if allowed_layer!=name:pending.append('CHECK_MODEL_REVISION_AND_LAYER_OWNER')
    if approved_revisions is None:pending.append('NEED_TRUSTED_MODEL_AND_ANNOTATIONS')
    if pending:
        report['pending']=sorted(set(pending));return report
    factor=physical(doc);m=doc.modelspace()
    for action in actions:
        if action['op']=='add':
            pts=np.asarray(action['path'])/factor
            if len(pts)==2:m.add_line(*pts,dxfattribs={'layer':name})
            else:m.add_lwpolyline(pts,dxfattribs={'layer':name})
        else:m.delete_entity(doc.entitydb[action['handle']])
    report.update(status='REPAIRED_REVIEW',applied=actions)
    return report
def same_evidence(source,output,base,models):
    doc=ezdxf.readfile(output);v=evaluate(doc,models)
    need(v['status']=='MATCHED_SCOPE' and not v['proposed'],'RESIDUAL_AFTER_REOPEN')
    for key in ('source_sha256','parent','related'):
        need(v['evidence'][key]==base['evidence'][key],'CHANGED_SOURCE_ASSOCIATION')
    need(v['layer']==base['layer'],'CHANGED_GEOMETRY_LAYER')
    p=protected(ezdxf.readfile(source),v['layer'])
    need(p==protected(doc,v['layer']),'PROTECTED_FIELDS_CHANGED')
    return dict(status=v['status'],protected=sum(map(len,p)),second_pass_changes=0,views=v['views'])
def repair(source,output,models,approved=None,approved_revisions=None):
    source=Path(source);out=Path(output);out.mkdir(exist_ok=False,parents=True)
    initial=digest(source);r={}
    try:
        doc=ezdxf.readfile(source);r=evaluate(doc,models,approved,approved_revisions)
        if r['status']=='REPAIRED_REVIEW':
            with tempfile.TemporaryDirectory(dir=out) as temp:
                check=Path(temp)/'candidate.dxf';doc.saveas(check)
                r['reopened']=same_evidence(source,check,r,models)
                need(digest(source)==initial,'DRAWING_CHANGED')
                dest=out/'candidate.dxf'
                with check.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
                r['output_sha256']=digest(dest)
    except Exception as exc:
        r.update(status='HOLD',applied=[],pending=[str(exc)],certified=False)
    r['input_sha256']=initial
    write(out/'review.json',r);return r
def dwg(file,out,models,plan,dll,approved=None,approved_revisions=None):
    from repair_dwg import mt
    out.mkdir(exist_ok=False,parents=True)
    first=digest(file);src=out/'original';dst=out/'repaired'
    try:
        backend(file,src,plan,dll,recheck=True)
        need(digest(src/'sheet.dwg')==first,'DWG_COPY_CHANGED')
        result=repair(src/'readback.dxf',out/'checked',models,approved,approved_revisions)
        if result['status']=='REPAIRED_REVIEW':
            backend(out/'checked/candidate.dxf',dst,plan,dll)
            result['native']=same_evidence(src/'readback.dxf',dst/'readback.dxf',result,models)
            need(mt(src)==mt(dst) and first==digest(file),'DIMENSION_OR_SOURCE_CHANGE')
            result['output_dwg_sha256']=digest(dst/'sheet.dwg')
    except Exception as exc:result=dict(status='HOLD',pending=[str(exc)],applied=[],certified=False)
    result['input_dwg_sha256']=first;write(out/'review.json',result);return result
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('models',type=Path);ap.add_argument('drawing',type=Path);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--workers',type=int,choices=range(1,9),default=1)
    ap.add_argument('--approved-layer');ap.add_argument('--plot-factor',type=float);ap.add_argument('--dll',type=Path)
    ap.add_argument('--trusted-revisions',type=Path,help='JSON list of approved model SHA-256 values. Use only with trusted remaining annotations.')
    args=ap.parse_args();args.out.mkdir(exist_ok=False,parents=True)
    try:
        files=sorted(p for p in args.models.iterdir() if p.suffix.lower() in ('.step','.stp','.ifc'))
        need(bool(files),'NO_RAW_MODELS')
        models,log=load_models(files,args.workers);write(args.out/'sources.json',log)
        need(len(models)==len(files),'INCOMPLETE_MODELS')
        revisions=read(args.trusted_revisions) if args.trusted_revisions is not None else None
        need(revisions is None or (isinstance(revisions,list) and all(isinstance(s,str) and len(s)==64 for s in revisions)),'INVALID_APPROVAL_LIST')
        if args.drawing.suffix.lower()=='.dxf':
            r=repair(args.drawing,args.out/'sheet',models,args.approved_layer,revisions)
        elif args.drawing.suffix.lower()=='.dwg':
            need(args.plot_factor and np.isfinite(args.plot_factor) and args.plot_factor>0,'PLOT_FACTOR_REQUIRED')
            plan=dict(scale=args.plot_factor,frames=[],widths=[],rows=[],table=[0,0])
            r=dwg(args.drawing,args.out/'sheet',models,plan,args.dll,args.approved_layer,revisions)
        else:raise Hold('UNSUPPORTED_FORMAT')
    except Exception as exc:r=dict(status='HOLD',pending=[str(exc)],certified=False)
    write(args.out/'summary.json',dict(status=r['status'],pending=r['pending'],certified=False))
    print(r['status'],r['pending'][:3])
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
