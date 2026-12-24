"""Scoped recovery from physical evidence. Never promotes a partial sheet to a complete one.
One of two documented cases: two rotated full views with an empty circular detail,
or an indexed drawing with more than one plausible storey in a single IFC.
"""
from pathlib import Path
import argparse,sys,math,tempfile,shutil,collections,json
import ezdxf,numpy as np,shapely as sh
from native14 import read,write,digest,backend
from intent_review import load_models,source_candidates,reconstruct,propose
from intent_marks import circles_and_cut,need
from extent_match import match_pair
from raw_review import protected
from unlinked import log_op,physical,plain
from repair_dwg import mt

def signature(op):
    """Exact path at report precision. Never infer consensus from proximity alone."""
    pts=tuple(tuple(v) for v in op['path'])
    return (op['view'],op['op'],op.get('handle',''),min(pts,pts[::-1]))
def intersect_changes(options):
    need(len(options)>=2,'NEED_MULTIPLE_CANDIDATES')
    counts=[collections.Counter(map(signature,x)) for x in options]
    common=counts[0].copy()
    for values in counts[1:]:common &= values
    result=[];disputed=[]
    for j,ops in enumerate(options):
        left=common.copy();diff=[]
        for op in ops:
            token=signature(op)
            if left[token]>0:
                left[token]-=1
                if not j:result.append(op)
            else:diff.append(op)
        disputed.append(diff)
    return result,disputed

def floors(doc,models):
    regions,marks=circles_and_cut(doc)
    name,obs,pairs,_=source_candidates(doc,models,regions,marks)
    if len(pairs)==1:
        # Explicit level, unambiguous witness or a later review after
        # disambiguation. Never select the first member of a tie.
        need(marks['level_mm'] is not None,'UNIQUE_VIEW_USE_INTENT_REVIEW')
    h=pairs[0][1]
    need(all(row[1]==h and row[0].suffix.lower()=='.ifc' for row in pairs),'COMPETING_MODELS')
    need(len({row[4]['view'] for row in pairs})==1,'COMPETING_COMPANION_VIEWS')
    options=[];descriptions=[]
    for pair in pairs:
        # No failing candidate is silently dropped.
        view=reconstruct(name,obs,pair,'verified storey alternative',regions,marks)
        r=propose(doc,marks,regions,view)
        blockers=set(r['pending'])-{'CHECK_MODEL_REVISION_AND_LAYER_OWNER','NEED_TRUSTED_MODEL_AND_ANNOTATIONS'}
        need(not blockers,'UNSAFE_SOURCE_ALTERNATIVE '+str(sorted(blockers)))
        options.append(r['proposed'])
        descriptions.append(dict(view=r['evidence']['parent'],source=h,
            level_mm=r['evidence']['parent_topology']['plane']['level_mm'],
            expected=r['expected'],views=r['views'],companion=r['evidence']['related']))
    if len(pairs)>1:
        changes,diffs=intersect_changes(options)
        pending=['STOREY_NOT_UNIQUE']
    else:
        changes=options[0];diffs=[[]];pending=[]
    for info,diff in zip(descriptions,diffs):info['withheld']=diff
    return dict(mode='storeys',layer=name,marks=marks,authorities=[h],alternatives=descriptions,
                proposed=changes,pending=pending)

def outlines(doc,models):
    name,pair,detail=match_pair(doc,[v for _,_,vs in models for v in vs])
    changes=[];info=[]
    for i,q in enumerate(pair):
        label='full'+str(i+1)
        info.append(dict(**q['info'],role=label,bounds=q['bounds'].tolist()))
        for j,g in enumerate(q['geoms']):
            if j not in q['hits']:changes.append(dict(view=label,**log_op('add',g)))
    return dict(mode='extents',layer=name,authorities=sorted({q['source'] for q in info}),
                views=info,empty_detail=detail,pending=['UNLOCATED_DETAIL_NO_ORIGIN_SCALE_OR_ANGLE'],proposed=changes)
def plan(doc,models,mode):
    need(mode in ('storeys','extents'),'UNKNOWN_SCOPE')
    result=(floors if mode=='storeys' else outlines)(doc,models)
    result.update(certified=False,applied=[],status='HOLD' if result['pending'] or result['proposed'] else 'MATCHED_SCOPE')
    return result
def apply(doc,result):
    factor=physical(doc);layer=result['layer'];m=doc.modelspace()
    for op in result['proposed']:
        if op['op']=='add':
            pts=np.asarray(op['path'])/factor
            if len(pts)==2:m.add_line(*pts,dxfattribs={'layer':layer})
            else:m.add_lwpolyline(pts,dxfattribs={'layer':layer})
        else:
            e=doc.entitydb[op['handle']]
            need(result['mode']=='storeys' and op['op']=='remove' and e.dxf.layer==layer and plain(e),'UNSAFE_DELETE')
            m.delete_entity(e)
def fingerprint(q):
    if q['mode']=='storeys':
        return sorted((s['source'],s['level_mm'],s['companion'],s['expected'],
                       sorted(signature(z) for z in s['withheld'])) for s in q['alternatives'])
    return sorted((s['source'],s['view'],s['total'],s['role']) for s in q['views'])
def verify(before,after,previous,models):
    doc=ezdxf.readfile(after)
    if 'related_sha256' in previous:
        if previous['mode']=='storeys':
            from intent_review import evaluate
            r=evaluate(doc,models)
            need(r['evidence']['parent']==previous['storey_evidence']['selected'],'STOREY_DRIFT')
        else:
            from raw_review import check_scope
            from free_match import segment_bank
            r=check_scope(doc,segment_bank([v for _,_,vs in models for v in vs]))
            need(len(r['views'])==3 and {v['source_sha256'] for v in r['views']}==set(previous['authorities']),'MODEL_DRIFT')
        need(r['status']=='MATCHED_SCOPE' and not r['proposed'] and r['layer']==previous['layer'],'RESIDUAL_AFTER_REOPEN')
        fields=protected(ezdxf.readfile(before),previous['layer'])
        need(fields==protected(doc,previous['layer']),'PROTECTED_CONTENT_CHANGED')
        return dict(reopened=True,second_pass_changes=0,protected=sum(map(len,fields)),unresolved=[])
    r=plan(doc,models,previous['mode'])
    need(not r['proposed'],'SECOND_PASS_WOULD_EDIT')
    need(previous['layer']==r['layer'] and previous['pending']==r['pending'] and
         fingerprint(previous)==fingerprint(r),'EVIDENCE_CHANGED_ON_REOPEN')
    layer=r['layer'];fields=protected(ezdxf.readfile(before),layer)
    need(fields==protected(doc,layer),'PROTECTED_CONTENT_CHANGED')
    return dict(reopened=True,second_pass_changes=0,protected=sum(map(len,fields)),unresolved=r['pending'])
def review(source,out,models,mode,layer=None,trusted=None,related=None,related_trust=None):
    out=Path(out);out.mkdir(exist_ok=False,parents=True);source=Path(source)
    initial=digest(source);r={}
    try:
        doc=ezdxf.readfile(source);r=plan(doc,models,mode)
        if related is not None:
            from related_evidence import complete
            need(all(digest(p)!=initial for p in related),'RELATED_EQUALS_INPUT')
            complete(doc,models,r,related,related_trust)
        if r['proposed']:
            need(layer==r['layer'],'LAYER_OWNER_CONFIRMATION_REQUIRED')
            need(trusted and set(r['authorities'])<=set(trusted),'UNAPPROVED_SOURCE')
            apply(doc,r)
            with tempfile.TemporaryDirectory(dir=out) as t:
                candidate=Path(t)/'proof.dxf';doc.saveas(candidate)
                check=verify(source,candidate,r,models)
                need(initial==digest(source),'INPUT_CHANGED')
                target=out/'review-copy.dxf'
                with candidate.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b)
                r.update(status='PARTIAL_REVIEW' if r['pending'] else 'REPAIRED_REVIEW',
                         applied=r['proposed'],reopened=check,output_sha256=digest(target))
    except Exception as error:
        r.update(status='HOLD',applied=[],reason=str(error),certified=False)
    r['input_sha256']=initial
    write(out/'review.json',r)
    return r
def review_dwg(file,out,models,mode,plot,dll,layer=None,trusted=None,related=None,related_trust=None):
    out.mkdir(exist_ok=False,parents=True);key=digest(file);src=out/'readback';dst=out/'candidate'
    report={}
    try:
        backend(file,src,plot,dll,recheck=True)
        need(digest(src/'sheet.dwg')==key,'DWG_COPY_CHANGED')
        report=review(src/'readback.dxf',out/'audit',models,mode,layer,trusted,related,related_trust)
        if report.get('applied'):
            backend(out/'audit/review-copy.dxf',dst,plot,dll)
            report['native']=verify(src/'readback.dxf',dst/'readback.dxf',report,models)
            need(mt(src)==mt(dst) and digest(file)==key,'DIMENSION_OR_SOURCE_CHANGE')
            report['result_dwg_sha256']=digest(dst/'sheet.dwg')
    except Exception as e:report.update(status='HOLD',applied=[],reason=str(e),certified=False)
    report['input_dwg_sha256']=key;write(out/'review.json',report)
    return report
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('models',type=Path);cli.add_argument('drawing',type=Path)
    cli.add_argument('--mode',choices=['storeys','extents'],required=True)
    cli.add_argument('--out',type=Path,required=True);cli.add_argument('--workers',type=int,choices=range(1,9),default=1)
    cli.add_argument('--approved-layer');cli.add_argument('--trusted-revisions',type=Path)
    cli.add_argument('--plot-factor',type=float);cli.add_argument('--dll',type=Path)
    cli.add_argument('--related',type=Path,help='Folder of trusted damaged companion DXFs of the same revision')
    cli.add_argument('--trusted-sheets',type=Path,help='Approved SHA-256 list for companion DXFs')
    args=cli.parse_args();args.out.mkdir(exist_ok=False,parents=True)
    try:
        paths=sorted(p for p in args.models.iterdir() if p.suffix.lower() in ('.step','.stp','.ifc'))
        models,audit=load_models(paths,args.workers);write(args.out/'models.json',audit)
        need(paths and len(models)==len(paths),'INCOMPLETE_SOURCE_SET')
        trusted=read(args.trusted_revisions) if args.trusted_revisions else None
        need(trusted is None or (isinstance(trusted,list) and all(isinstance(h,str) and len(h)==64 for h in trusted)),'INVALID_APPROVAL_RECORD')
        related=sorted(args.related.glob('*.dxf')) if args.related else None
        sheet_auth=read(args.trusted_sheets) if args.trusted_sheets else None
        if args.related:need(isinstance(sheet_auth,list) and all(isinstance(h,str) and len(h)==64 for h in sheet_auth),'INVALID_SHEET_APPROVAL')
        dest=args.out/'drawing';ext=args.drawing.suffix.lower()
        if ext=='.dwg':
            need(args.plot_factor and math.isfinite(args.plot_factor) and args.plot_factor>0,'PLOT_FACTOR_REQUIRED')
            plot=dict(scale=args.plot_factor,rows=[],widths=[],frames=[],table=[0,0])
            r=review_dwg(args.drawing,dest,models,args.mode,plot,args.dll,args.approved_layer,trusted,related,sheet_auth)
        else:
            need(ext=='.dxf','UNSUPPORTED_FORMAT')
            r=review(args.drawing,dest,models,args.mode,args.approved_layer,trusted,related,sheet_auth)
    except Exception as exc:r=dict(status='HOLD',reason=str(exc))
    summary=dict(status=r['status'],pending=r.get('pending',[]),reason=r.get('reason'),applied=len(r.get('applied',[])),certified=False)
    write(args.out/'summary.json',summary);print(json.dumps(summary))
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
