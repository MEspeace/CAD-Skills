"""No STEP, no clean file and no recipe passed to inference. Scoring is performed separately."""
from pathlib import Path
import sys,traceback,shutil
from review190.patch import cp,initialize,preview,apply,read,write,file_hash,require
from review190.recover182 import infer
h=Path(sys.argv[1])
for p in list(sorted((h/'damaged').glob('*')))+list(sorted((h/'field').glob('W*/bound'))):
    k=p.parent.name if p.name=='bound' else p.name
    dst=h/(sys.argv[2] if len(sys.argv)>2 else 'internal')/k
    if (dst/'review.json').exists():continue
    try:
        dst.mkdir(exist_ok=True,parents=True)
        proof=infer(p/'readback.dxf',p/'measured.json')
        summary=dict(analysis=proof)
        if proof['status']=='PROPOSED':
            job=read(p/'plan.json')
            write(dst/'print.json',{x:job[x] for x in ('scale','paper','plotOrigin181')})
            ws=dst/'workspace';before=initialize(ws,p,plot=dst/'print.json')
            require(before['status']=='READY','BIND')
            q=preview(ws,'internal')
            require(q['status']=='PROPOSED','NO_PLAN')
            result=apply(ws,'internal',q['revision'],q['token'],h/'bin182/CadReview14.dll')
            summary.update(start=before,plan=q,result=result)
            if result['status']=='REVIEW':
                shutil.copytree(cp.current(ws),dst/'recovered')
                restore=cp.rollback(ws,result['revision'])
                require(restore['snapshot']==before['snapshot'] and file_hash(cp.current(ws)/'sheet.dwg')==file_hash(p/'sheet.dwg'),'NOT_RESTORED')
                summary.update(rollback=restore)
        write(dst/'review.json',summary)
        print(k,len(proof['candidates']),summary.get('result',proof)['status'],summary.get('result',{}).get('reason',''),flush=True)
    except Exception as e:
        traceback.print_exc()
        write(dst/'review.json',dict(status='HOLD',approved=False,error=str(e)[:140]))
