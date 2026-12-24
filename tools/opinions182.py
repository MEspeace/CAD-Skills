from pathlib import Path
import sys,traceback,concurrent.futures
from review190.visual import collect
h=Path(sys.argv[1]);source=h/sys.argv[3];dest=h/('live-'+sys.argv[3])
def run(key):
    if (dest/key).exists():return
    try:
        r=collect(source/key,dest/key,sys.argv[2],batch=16)
        print(key,r['ai'],flush=True)
    except Exception:traceback.print_exc()
with concurrent.futures.ThreadPoolExecutor(4) as workers:list(workers.map(run,sys.argv[4:]))
