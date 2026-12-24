from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from corpus170 import main
from corpus163 import FAULTS,read,supplement
from linecheck170 import test
import sys,traceback

def worker(args):
    h,r,k,isasm=args
    main((h,r,k,'model'))
    if not (h/'replays'/(k+'.json')).exists():return
    main((h,r,k,'detail'))
    if isasm:main((h,r,k,FAULTS[r]))
    f=h/'details'/k
    if any(f.glob('*/requires_detail.json')):
        try:supplement(h,k,h.parents[1]/'1.5.7/bin/CadReview14.dll')
        except Exception:traceback.print_exc()
    test(h,k,'master')
    if isasm:test(h,k,'fault')

if __name__=='__main__':
    h=Path(sys.argv[1])
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(worker,[(h,'US','YAT35',False),(h,'CN','YAT64',True),(h,'US','YMJ41',True),(h,'JP','YVU302',False)]))
