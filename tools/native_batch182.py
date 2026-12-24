"""Build isolated native review pages with Core Console. Requires precomputed per-model drafts."""
import time,sys,traceback,concurrent.futures
from draw182native import CASES,make,Path
h=Path(sys.argv[1])
def work(x):
    i,p=x;tag=CASES[i][0]
    try:
        for attempt in range(150):
            if (h/'base'/tag/'draft.dxf').is_file():break
            time.sleep(2)
        time.sleep(.25)
        make(h,i,p)
    except Exception:traceback.print_exc();print('FAIL',x,flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as ex:
    list(ex.map(work,[(i,p) for p in [0,1,2] for i in range(len(CASES)) if (h/'base'/CASES[i][0]/'draft.dxf').is_file()]))
