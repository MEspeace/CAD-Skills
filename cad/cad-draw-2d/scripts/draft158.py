"""STEP to a review set with indexed local details. Never issue production approval."""
from pathlib import Path
import argparse,json
from draft157 import build,finish
from model157 import inventory,plan,decode
from draft_sources import require
from draft154 import save
from native14 import read,digest
from detail158 import run as details
from audit158 import audit
from reading157 import run as full


def execute(step,root,key,projection,title,route,dll):
    root.mkdir(exist_ok=False,parents=True)
    status=dict(version='1.5.8-local',status='HOLD',approved=False)
    try:
        require(key in ('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M'),'MECHANICAL_PROFILE')
        source=inventory(step)
        require(route.get('source')==digest(step),'ROUTE_SOURCE')
        decode(source,route)
        folder=root/'master'
        work=build(step,folder,key,title,projection,dll,route,revision='1.5.8')
        require(work['status']=='PENDING_AUDIT',work.get('reason','DRAFT_FAILED'))
        report=finish(step,folder,key,projection,route,'1.5.8')
        require(report['status']=='NATIVE_REVIEW',report.get('reason','MASTER_FAILED'))
        details(step,folder,root/'plates',dll)
        check=audit(step,folder,root/'plates')
        save(root/'plates/audit.json',check)
        full(folder,root/'full',dll)
        require(read(root/'full/layout.json')['status']=='REVIEW','FULL_VIEW_CHECK')
        require(digest(step)==report['source_sha256'],'STEP_CHANGED')
        status.update(status='REVIEW',source=report['source_sha256'],profile=key,projection=projection,
                      mode=check['mode'],pages=len(report['pages'])+4)
    except Exception as error:
        status.update(reason=str(error)[:360],error=type(error).__name__)
    save(root/'status.json',status)
    return status


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path);p.add_argument('--profile',required=True)
    p.add_argument('--projection',required=True,choices=['first','third'])
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dll',type=Path,required=True)
    p.add_argument('--title',required=True);p.add_argument('--route',type=Path)
    p.add_argument('--legs',type=int,default=3);p.add_argument('--variant',type=int,default=0)
    a=p.parse_args()
    basis=read(a.route) if a.route else plan(inventory(a.step),a.variant,a.legs)
    result=execute(a.step,a.out,a.profile,a.projection,a.title,basis,a.dll)
    print(json.dumps(result,ensure_ascii=False))
    raise SystemExit(2 if result['status']=='REVIEW' else 1)
