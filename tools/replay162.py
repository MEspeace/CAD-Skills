"""Recheck the 1.6.2 local hole drawings with their native models."""
from cases162 import *
from borecheck162 import check
from draft154 import save
from native14 import read
import traceback
from concurrent.futures import ProcessPoolExecutor

def case(job):
    h,k=job;step,m,r,b=paths(h,k)
    folder=final(h,k)
    try:
        x=check(step,m,r,folder,b)
        file=folder/'audit.json'
        if file.exists():
            import json
            if json.loads(json.dumps(x))!=read(file):raise ValueError('CHANGED '+k)
        else:save(file,x)
        a=x['summary']
        print(k,'REVIEW',a['new'],a['inherited'],len(a['previous']),flush=True);return True
    except Exception as exc:
        print(k,'FAIL',str(exc)[:120],flush=True)
        (h/(k+'_audit.err')).write_text(traceback.format_exc(),'utf8')
        return False

if __name__=='__main__':
    h=Path(sys.argv[1])
    with ProcessPoolExecutor(3) as pool:
        ok=list(pool.map(case,[(h,k) for k in (sys.argv[2:] or KEYS)]))
    if not all(ok):sys.exit(1)
