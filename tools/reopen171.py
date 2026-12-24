from pathlib import Path
import traceback,sys
from concurrent.futures import ProcessPoolExecutor
from jobs171 import NAMES
from rescan171 import copy_readback
from startup171 import read

def run(args):
    h,k,role,kind=args
    out='reopen' if kind=='candidate' else 'negative'
    dest=h/out/k/role
    if (dest/'sealed.json').is_file():return
    try:
        src=h/kind/k/role
        spec=read(h/'candidate'/k/'startup.lock.json')['sheets'][role]
        if kind=='faults':
            # Original print settings are the intended negative case for the US assembly.
            spec['paper_mm']=read(src/'native-plan.json')['paper']
        copy_readback(src,dest,h/'bin/CadReview14.dll',spec)
        print(out,k,role,'OK',flush=True)
    except Exception:
        (h/(out+'-'+k+'-'+role+'.err')).write_text(traceback.format_exc(),'utf8')
        print(out,k,role,'FAILED',flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1])
    with ProcessPoolExecutor(2) as pool:list(pool.map(run,[(h,k,role,group) for k in sys.argv[2:] or NAMES for group in ('candidate','faults') for role in ('part','assembly')]))
