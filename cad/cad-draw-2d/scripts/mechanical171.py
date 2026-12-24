"""Project entry point for the paired A3/A1 fixture demonstrator. Skill startup is compulsory."""
from pathlib import Path
import argparse,json
from startup171 import read,write,freeze,check,require,sha


def project(source,root,dll=None,plan_only=False):
    source,root=Path(source),Path(root)
    task=read(source);root.mkdir(parents=True,exist_ok=False)
    cfg=freeze(task,root)
    if plan_only:return cfg
    require('sheets' not in task,'SELECT_GEOMETRY_ADAPTER')
    require(dll and Path(dll).is_file(),'NATIVE_DLL_REQUIRED')
    require(all(task[r]['paper']==paper and task[r]['orientation']=='landscape' and task[r]['scale']==ratio
        for r,paper,ratio in [('part','A3','1:1'),('assembly','A1','2:1')]),'NO_VALIDATED_PAIRED_LAYOUT')
    from model171 import build
    from draw171 import export
    build(task,root)
    for role in ('part','assembly'):
        require(read(source)==task,'TASK_CHANGED')
        export(task,root,role,dll)
    return dict(status='PENDING_AUDIT',approved=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--dll',type=Path)
    p.add_argument('--engineering-tokens',type=Path,help='Export shared ET snapshots after full verification to a fresh directory')
    m=p.add_mutually_exclusive_group()
    m.add_argument('--verify',action='store_true');m.add_argument('--plan-only',action='store_true')
    a=p.parse_args()
    if a.plan_only and a.engineering_tokens:p.error('ET snapshots require a verified model and drawing')
    if not a.verify and a.out.exists():p.error('Fresh directory required')
    try:
        result=None if a.verify else project(a.source,a.out,a.dll,a.plan_only)
        if not a.plan_only:
            from audit171 import review
            if a.verify and a.dll:
                import tempfile
                from rescan171 import copy_readback
                cfg=check(read(a.source),a.out)
                with tempfile.TemporaryDirectory() as tmp:
                    for role in ('part','assembly'):
                        copy_readback(a.out/role,Path(tmp)/role,a.dll,cfg['sheets'][role])
                    result=review(a.source,a.out,Path(tmp))
                    if a.engineering_tokens:
                        from engineering_tokens import export_pair
                        result['engineering_tokens']=export_pair(a.source,a.out,result,a.engineering_tokens,Path(tmp))
            else:result=review(a.source,a.out)
        if a.engineering_tokens and 'engineering_tokens' not in result:
            from engineering_tokens import export_pair
            result['engineering_tokens']=export_pair(a.source,a.out,result,a.engineering_tokens)
    except Exception as error:result=dict(status='HOLD',reason=str(error)[:450],approved=False)
    if not a.verify and a.out.is_dir():write(a.out/'decision.json',result)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    return {'REVIEW':2,'CONFIGURED':0}.get(result['status'],1)
if __name__=='__main__':raise SystemExit(main())
