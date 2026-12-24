"""Recheck the local 1.6.3 publication candidate. Does not modify drawings."""
import sys,json,traceback
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from fault163 import source
from native14 import digest,read
from axischeck163 import check
from draft163 import ledger
from incline163 import inventory
import enlarge163

REGIONS='CN ISO EN DE UK US JP'.split()
EXTERNAL=['core/XVU263_0','retry/XVU263_A0','nested/XVU473_0','nested/XVU473_A0','core/XAT58_0',
          'nested/XAT58_2','core/XVU86_0','optimized/XVU442_0','core/XAT61_0','more/XAT61_A0',
          'retry/XVU40_0','more/XAT60_0','nested/XVU447_R0','nested/XAT14_0','retry/XVU46_A1',
          'more/XAT10_0','nested/XAT10_A0','more/XVU469_0']
def selected():
    a=[f'{d}/{k}_{i}' for k in REGIONS for i,d in enumerate(('core','optimized'))]
    return a+EXTERNAL+['nested/NAT31_R0']+['nested/NUM82_R'+str(i) for i in range(12)]


def replay(job):
    h,items=job;outputs=[];evidence=[]
    for name in items:
        loc=h/name;r=read(loc/'request.json');k=r['sample'];step=source(h,k)
        a=check(step,loc)
        if k in REGIONS:
            spec=read(h/'mixed'/(k+'.json'));t=r['target']
            if name.endswith('_0'):
                import numpy as np
                P=np.array(spec['centre']);u=np.array(spec['axis'])
                assert abs(t['radius']*2-10)<1e-6 and abs(t['tilt']-spec['tilt'])<1e-6
                assert min(np.linalg.norm(P-x) for x in (t['centre'],t['end']))<1e-5
                assert abs(abs(u@t['direction'])-1)<1e-6 and abs(t['length']-20/u[2])<1e-5
            else:
                assert abs(t['radius']*2-8)<1e-6 and abs(t['length']-20)<1e-5
        if a['thin']:a['enlargement']=enlarge163.verify(step,loc)
        evidence.append((r['target'],loc/'1/native/readback.dxf'))
        outputs.append(dict(folder=name,case=k,audit=a,request=r))
        print(name,'REVIEW',a['paths'],a['thin'],flush=True)
    info=inventory(step)
    book=ledger(step,dict(source=info['source'],models=info['bodies']),evidence)
    return dict(id=k,pages=outputs,ledger=book)


def main(h):
    groups=defaultdict(list)
    for name in selected():groups[name.split('/')[-1].split('_')[0]].append(name)
    errors=[];done=[]
    with ProcessPoolExecutor(2) as pool:
        calls={k:pool.submit(replay,(h,v)) for k,v in groups.items()}
        for k,task in calls.items():
            try:done.append(task.result())
            except Exception as exc:
                print('FAIL',k,str(exc)[:110],flush=True);errors.append(k)
                (h/('replay-'+k+'.err')).write_text(traceback.format_exc(),encoding='utf8')
    if errors:raise ValueError(str(errors))
    out=h/'replay.json'
    if out.exists():
        if json.loads(json.dumps(done))!=read(out):raise ValueError('CHANGED')
    else:out.write_text(json.dumps(done,indent=1),'utf8')
    print(len(done),'cases',sum(len(k['pages']) for k in done),'pages')

if __name__=='__main__':main(Path(sys.argv[1]))
