"""Local multi-profile test projects. Never overwrite an earlier attempt."""
from pathlib import Path
import sys,traceback
from concurrent.futures import ProcessPoolExecutor
from jobs171 import NAMES

def run(args):
    from mechanical171 import project
    home,group,k=args
    try:
        print('START',k,flush=True)
        project(home/'requests'/(k+'.json'),home/group/k,home/'bin/CadReview14.dll')
        print('FINISH',k,flush=True)
    except Exception:
        print('HOLD',k,flush=True);(home/(group+'-'+k+'.err')).write_text(traceback.format_exc(),'utf8')

if __name__=='__main__':
    h=Path(sys.argv[1]).resolve();g=sys.argv[2]
    with ProcessPoolExecutor(2) as pool:list(pool.map(run,[(h,g,k) for k in sys.argv[3:] or NAMES]))
