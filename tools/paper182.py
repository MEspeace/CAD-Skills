"""Independent visual receipts on re-plotted originals. No score or fault key in the request."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from review190.ledger import read
from review190.run import case
from review190.visual import collect
import sys,time,traceback
h=Path(sys.argv[1])
def one(k):
    try:
        source=h/'draw/cases'/k;dest=h/'sheets'/k;live=h/'live-sheets'/k
        if live.exists():return
        for _ in range(180):
            if (source/'ready.json').is_file():break
            time.sleep(3)
        if not dest.exists():case(source,dest,skip_projection=True)
        result=collect(dest,live,sys.argv[2],batch=16)
        print(k,result['ai'],flush=True)
    except Exception:traceback.print_exc()
if __name__=='__main__':
    keys=read(h/'draw/selection.json')['all_ids'][::3][int(sys.argv[3]) if len(sys.argv)>3 else 0:]
    with ThreadPoolExecutor(4) as ex:list(ex.map(one,keys))
