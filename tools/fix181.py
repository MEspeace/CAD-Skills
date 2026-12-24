"""Reopen and roll back each planned edit on a private, versioned DWG copy."""
import sys,traceback,shutil
from review190.patch import *
h=Path(sys.argv[1]);round=sys.argv[2];mode=sys.argv[3]
def run(k):
    base=h/round/k;root=base/'transaction';base.mkdir(exist_ok=True,parents=True)
    if (base/'ticket.json').exists():return
    if mode in ('duplicate','approved'):
        p=h/'foreign'/k;source=p/('duplicate' if mode=='duplicate' else 'removed')
        args=dict(plot=p/'plot.json')
        if mode=='approved':args.update(reference=p/'clean/readback.dxf')
    else:
        p=h/'draw/cases'/k;source=p/'native';args=dict(step=p/'model.step')
        if mode=='inferred':
            cfg=read(p/'contract.json')
            # Plot settings only, no view transforms, expected text or dimension targets.
            write(base/'paper.json',dict(scale=cfg['scale']/cfg['mm_per_unit'],paper=cfg['paper']))
            reg=read(h/'geometry/batch4'/(k+'.json'))
            reg.update(step=reg['step_sha256'],dxf=reg['dxf_sha256'])
            write(base/'registration.json',reg)
            args.update(registration=base/'registration.json',plot=base/'paper.json')
        else:args.update(contract=p/'contract.json')
    before=initialize(root,source,**args)
    require(before['status']=='READY',str(before))
    plan=preview(root,mode);data=dict(before=before,plan=plan)
    print(k,plan['status'],plan.get('reason') or [x['action'] for x in plan['changes']],flush=True)
    if plan['status']=='PROPOSED':
        result=apply(root,mode,plan['revision'],plan['token'],h/'bin/CadReview14.dll')
        print(k,result['status'],result.get('reason'),flush=True)
        data['result']=result
        if result['status']=='REVIEW':
            shutil.copytree(cp.current(root),base/'verified')
            restore=cp.rollback(root,result['revision'])
            require(restore['snapshot']==before['snapshot'] and restore['status']=='ROLLED_BACK','ROLLBACK')
            data['restore']=restore
    require(file_hash(source/'sheet.dwg')==file_hash(cp.current(root)/'sheet.dwg'),'DAMAGED_ORIGINAL')
    write(base/'ticket.json',data)
for k in sys.argv[4:]:
    try:run(k)
    except Exception:traceback.print_exc()
