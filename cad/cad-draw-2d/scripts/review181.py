"""CAD Skills 1.8.3. Host CLI only. Fixed input evidence, separate workspaces, no write-back."""
import argparse,json,sys,tempfile,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
STUDIO=HERE.parents[2]
for folder in (STUDIO/'shared',HERE.parents[1]/'shared',STUDIO.parent/'EngineeringTokens'):
    if (folder/'engtokens/template.json').is_file():sys.path.insert(0,str(folder));break

def handoff(out,*,human_review=False,claude=None,**kw):
    """Run local checks and route AI observations separately from the human option."""
    try:
        from review190.run import review
        from review190.workflow import finish
        info=finish(out,review(out,**kw),human_review=human_review,claude=claude)
        return {k:info[k] for k in ('status','approved','checks','scope','revision','ai','human_review')}
    except Exception as err:
        result=dict(status='HOLD',approved=False,reason=type(err).__name__+': '+str(err)[:200])
        p=Path(out)
        if not p.exists():
            p.mkdir(parents=True);(p/'failure.json').write_text(json.dumps(result,ensure_ascii=False),'utf8')
        return result

def raw_dwg(dwg,out,dll,step=None,contract=None):
    """Reopen a copy. Unknown plots use a fresh fit-to-model diagnostic page."""
    from native14 import backend,digest,write,read
    from review190.run import capture
    import ezdxf
    from ezdxf import bbox
    out.mkdir(exist_ok=False,parents=True);before=digest(dwg)
    if contract:
        job=read(contract);plan=dict(scale=job['scale']/job['mm_per_unit'],paper=job['paper'])
    else:
        backend(dwg,out/'probe',dict(census180=True,probe181=True,scale=1),dll,plot=False,recheck=True)
        doc=ezdxf.readfile(out/'probe/readback.dxf')
        bounds=bbox.extents(doc.modelspace());x,y,_=bounds.extmin;X,Y,_=bounds.extmax
        scale=max((X-x)/393,(Y-y)/271)
        if not (.000001<scale<1e6):raise ValueError('PLOT_EXTENT')
        plan=dict(paper=[420,297],scale=scale,plotOrigin181=[(X+x-420*scale)/2,(Y+y-297*scale)/2])
    write(out/'plot.json',plan)
    backend(dwg,out/'native',dict(plan,census180=True,probe181=True),dll,recheck=True)
    if before!=digest(dwg) or before!=digest(out/'native/sheet.dwg'):raise ValueError('DWG_DRIFT')
    return capture(out/'native',out/'engine',step=step,contract=contract,blind=not contract)

def swset(folder,et,out,witness_dir=None,normalize=False,*,human_review=False,claude=None):
    from review190.solid import inspect_sw
    from review190.workflow import finish
    from review190.ledger import write
    out.mkdir(exist_ok=False,parents=True)
    results={}
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() not in ('.sldprt','.sldasm'):continue
        tag=f.stem;args=dict(source=f,et=et/(tag+'.et.json'))
        for key,end in [('step','.step'),('tree','-tree.json')]:
            target=f.with_name(tag+end)
            if target.exists():args[key]=target
        if f.with_suffix('.SLDDRW').exists():
            args.update(drawing=f.with_suffix('.SLDDRW'),views=f.with_name(tag+'-views.json'),pdf=f.with_suffix('.pdf'),dxf=f.with_suffix('.dxf'))
        if 'drawing' in args and witness_dir:
            args.update(witness=witness_dir/(tag+'.json'),normalize=normalize)
        info=finish(out/tag,inspect_sw(out/tag,**args),human_review=human_review,claude=claude)
        results[tag]={k:info[k] for k in ('status','counts','revision','checks','notes','ai','human_review')}
    if not results:raise ValueError('EMPTY_NATIVE_SET')
    report=dict(status='REVIEW' if all(v['status']=='REVIEW' for v in results.values()) else 'HOLD',approved=False,documents=results)
    write(out/'summary.json',report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='action',required=True)
    for name,req,opt in [
      ('review','out','step dxf pdf measure reference contract et prior native'),
      ('detail','folder out dll',''),('reopen','dwg out dll','step contract'),('case','folder out',''),('sw','folder et out',''),
      ('respond','folder response out',''),('visual','folder out claude',''),('combine','folder session out',''),('verify','folder',''),
      ('bind','folder out','contract step plot reference'),('preview','workspace',''),
      ('edit','workspace dll',''),('rollback','workspace','')]:
        cmd=sp.add_parser(name)
        for k in (req+' '+opt).split():cmd.add_argument('--'+k,type=Path,required=k in req.split())
        if name in ('review','case','reopen','sw'):
            cmd.add_argument('--human-review',action='store_true',help='Also prepare a human checklist for this run')
            cmd.add_argument('--claude',type=Path,help='Authorized external Claude executable for this job only')
        if name=='sw':
            cmd.add_argument('--witness-dir',type=Path)
            cmd.add_argument('--normalize',action='store_true')
        if name in ('review','case'):cmd.add_argument('--blind',action='store_true')
        if name in ('bind','preview','edit'):cmd.add_argument('--mode',choices=['model','inferred','approved','duplicate','internal'],required=True)
        if name in ('edit','rollback'):cmd.add_argument('--revision',required=True)
        if name=='edit':cmd.add_argument('--token',required=True)
    a=p.parse_args();kw=vars(a).copy();op=kw.pop('action')
    for k in ('folder','out','workspace','step','dll','claude','contract','plot','reference','et','native','witness_dir'):
        if kw.get(k):kw[k]=kw[k].resolve()
    try:
        from review190 import run,ledger
        if op in ('review','case','reopen','sw'):
            from review190.workflow import finish
            options={k:kw.pop(k) for k in ('human_review','claude')}
        if op=='review':res=run.review(**kw)
        elif op=='case':res=run.case(kw['folder'],kw['out'],blind=a.blind)
        elif op=='detail':
            from review190.detail182 import details
            res=details(**kw)
        elif op=='reopen':res=raw_dwg(**kw)
        elif op=='sw':
            if a.normalize and not a.witness_dir:raise ValueError('NATIVE_VIEW_EVIDENCE_REQUIRED')
            res=swset(**kw,**options)
        elif op=='respond':
            from review190.workflow import answer
            res=answer(a.folder,ledger.read(a.response))
            ledger.write(a.out,res)
        elif op=='verify':res=ledger.load(a.folder)[0]
        elif op=='visual':
            from review190.visual import collect
            res=collect(a.folder,a.out,a.claude.resolve(strict=True))
        elif op=='combine':
            from review190.visual import verify
            res=verify(a.folder,a.session)
            if a.out.exists():raise ValueError('NEW_RESULT_ONLY')
            ledger.write(a.out,res)
        else:
            from review190 import patch
            if op=='bind':
                opts={k:v for k,v in kw.items() if k in ('contract','step','plot','reference') and v}
                if a.mode=='internal' and set(opts)!={'plot'}:raise ValueError('INTERNAL_ONLY_REQUIRES_PLOT')
                if a.mode=='inferred':
                    import geom190
                    if not a.step or a.contract:raise ValueError('INFER_REQUIRES_MODEL_ONLY')
                    dxf=a.folder/'readback.dxf';reg=geom190.register(a.step,dxf)
                    reg.update(step=ledger.file_hash(a.step),dxf=ledger.file_hash(dxf))
                    with tempfile.TemporaryDirectory() as tmp:
                        path=Path(tmp)/'registration.json';ledger.write(path,reg)
                        res=patch.initialize(a.out,a.folder,registration=path,**opts)
                else:res=patch.initialize(a.out,a.folder,**opts)
            elif op=='preview':res=patch.preview(a.workspace,a.mode)
            elif op=='edit':
                res=patch.apply(a.workspace,a.mode,a.revision,a.token,a.dll)
                if res['status']=='REVIEW':res.update(scope='EDIT_ONLY',independent_review_required=True)
            else:res=patch.cp.rollback(a.workspace,a.revision)
        if op in ('review','case','reopen'):
            folder=kw['out']/'engine' if op=='reopen' else kw['out']
            res=finish(folder,res,**options)
    except Exception as err:res=dict(status='HOLD',approved=False,reason=str(err)[:350])
    if 'statistics' in res:res={k:res[k] for k in ('status','approved','revision','checks','counts','statistics','notes','ai','human_review','ai_error') if k in res}
    print(json.dumps(res,ensure_ascii=False,allow_nan=False))
    return 2 if res['status']=='HOLD' else 0
if __name__=='__main__':raise SystemExit(main())
