"""1.7.0 model-first bounded bilingual machining briefs to STEP and native AutoCAD review drawings."""
from pathlib import Path
import argparse,json
from brief161parse import parse,need


def record(path,payload):
    with path.open('x',encoding='utf8') as f:json.dump(payload,f,ensure_ascii=False,indent=1,allow_nan=False)


def verify(source,out,key,projection):
    root=Path(out)
    # Missing sidecars must never downgrade a new job into a legacy check.
    if (root/'recipe.json').exists() or (root/'before.json').exists():
        from triangle170 import review
        return review(source,root,key,projection)
    from brief161check import audit
    from native14 import read
    text=Path(source).read_text('utf-8-sig').strip()
    request=parse(text,key,projection)
    root=Path(out)
    need(request==read(root/'spec.json'),'SPEC_OR_REQUEST_CHANGED')
    need(text==(root/'request.txt').read_text('utf8').strip(),'TEXT_CHANGED')
    from intent170 import drawing
    need(drawing(text,root/'page',key,projection)['revision']=='1.6.1','MISSING_MODEL_GATE')
    result=audit(request,root)
    if (root/'audit.json').exists():
        old=read(root/'audit.json')
        need(all(result[t]==old[t] for t in ['step_sha256','dwg_sha256','pdf_sha256','dxf_sha256']),'ARTIFACT_CHANGED')
    return result


def execute(source,out,key,projection,dll=None,plan_only=False):
    root=Path(out);root.mkdir(parents=True,exist_ok=False)
    status=dict(status='HOLD',profile=key,projection=projection,version='1.7.0-local',approved=False)
    try:
        text=Path(source).read_text('utf-8-sig').strip()
        (root/'request.txt').write_text(text,'utf8')
        req=parse(text,key,projection)
        record(root/'spec.json',req)
        import intent170
        from triangle170 import recipe
        intent170.read_source(text,key,projection)
        record(root/'recipe.json',recipe(req))
        status.update(features=len(req['features']),source=req['request_sha256'])
        if plan_only:status.update(status='PLAN_ONLY')
        else:
            need(dll is not None,'DLL_REQUIRED')
            from brief161model import model
            from projection170 import export
            from native14 import digest
            step=root/'plate.step'
            model(req,step)
            before=intent170.model(text,step,key,projection)
            need(before['status']=='REVIEW' and digest(step)==before['step_sha256'],'MODEL_GATE')
            record(root/'before.json',before)
            export(req,step,root/'page','PLATE  '+key.split('-')[0],dll)
            result=verify(source,root,key,projection)
            record(root/'audit.json',result)
            status.update(status=result['status'],reason=result['reason'])
    except Exception as error:
        status.update(reason=str(error)[:350],error=type(error).__name__)
    record(root/'status.json',status)
    return status


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('text',type=Path)
    p.add_argument('--profile',required=True)
    p.add_argument('--projection',required=True,choices=('first','third'))
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dll',type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--plan-only',action='store_true');mode.add_argument('--verify',action='store_true')
    args=p.parse_args()
    if args.verify:
        try:result=verify(args.text,args.out,args.profile,args.projection)
        except Exception as exc:result=dict(status='HOLD',approved=False,reason=str(exc)[:350])
    else:result=execute(args.text,args.out,args.profile,args.projection,args.dll,args.plan_only)
    print(json.dumps(result,ensure_ascii=False))
    raise SystemExit({'REVIEW':2,'PLAN_ONLY':0}.get(result['status'],1))
