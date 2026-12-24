"""Local host tools. Bind a project, produce a new review sheet or reconcile a private reviewer log."""
import argparse,json,sys,os
from pathlib import Path
from native14 import read,write,digest
from prepare180 import must,prepare

def auto(ws,stream,repair=False):
    from opinion180 import receipt
    from checkpoint180 import current,status
    from repair180 import preview,apply
    data=receipt(ws,stream)
    c=data['coverage']
    if repair and data['flags']:
        if c['errors'] or c['missing'] or c['unknown'] or set(c['flags'])!=set(data['program']['flags']):
            data['repair']=dict(status='HOLD',reason='OPINIONS_NOT_ALIGNED')
            return data
        must(status(ws)['revision']==data['revision'],'STALE')
        proposal=preview(current(ws),data['revision'])
        data['repair']=proposal
        if proposal['status']=='PROPOSED':
            data['repair']=apply(ws,proposal['revision'],proposal['plan'])
            data['new_review_required']=data['repair']['status']=='REVIEW'
    return data
def main():
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest='mode',required=True)
    for mode,required,optional in [
        ('bind','workspace','task dxf prior portable'),
        ('freeze','step route contract',''),
        ('draw','step contract out dll',''),
        ('capture','step contract dwg workspace dll',''),
        ('reconcile','workspace stream','')]:
        sub=sp.add_parser(mode)
        for k in (required+' '+optional).split():sub.add_argument('--'+k,type=Path,required=k in required.split())
        if mode=='freeze':
            for key in ['name','profile','angle','revision']:sub.add_argument('--'+key,required=True)
        if mode=='reconcile':sub.add_argument('--auto-repair',action='store_true')
    a=p.parse_args()
    try:
        if a.mode=='bind':
            from drafting180 import bind
            result=bind(a.workspace,task=a.task,dxf=a.dxf,prior=a.prior,portable=a.portable)
        elif a.mode=='capture':
            from sheet180 import freeze
            job=read(a.contract)
            must(job==freeze(a.step,job['route'],job['profile'],job['angle'],job['name'],job['revision'],job['note']),'CONTRACT')
            result=prepare(a.step,a.contract,a.dwg,a.workspace,a.dll)
        elif a.mode=='freeze':
            from sheet180 import freeze
            job=freeze(a.step,read(a.route),a.profile,a.angle,a.name,a.revision)
            write(a.contract,job);result=dict(status='CONFIGURED',approved=False,sha256=digest(a.contract))
        elif a.mode=='draw':
            from sheet180 import publish_review
            must(not a.out.exists(),'NEW_OUTPUT_ONLY')
            result=publish_review(a.step,a.contract,a.out,a.dll)
        else:result=auto(a.workspace,a.stream,a.auto_repair)
    except Exception as err:result=dict(status='HOLD',reason=str(err)[:250],approved=False)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    return int(result.get('status')=='HOLD')
if __name__=='__main__':raise SystemExit(main())
