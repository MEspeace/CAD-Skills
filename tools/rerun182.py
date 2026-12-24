"""Fresh strict checks, both controls plus typed edits. Separated native processes."""
from concurrent.futures import ThreadPoolExecutor
import sys,time,subprocess
from pathlib import Path
from review190.ledger import read
h=Path(sys.argv[1]);here=Path(__file__).parent
keys=read(h/'draw/selection.json')['all_ids']
if len(sys.argv)>4:keys=keys[3*int(sys.argv[4]):]
def run(key):
    for i in range(140):
        if (h/'draw/cases'/key/'ready.json').is_file():break
        time.sleep(4)
    if not (h/'draw/cases'/key/'ready.json').is_file():print('MISSING',key);return
    args=['batch181.py',str(h),'full',key] if sys.argv[2]=='review' else ['fix181.py',str(h),'repair','model',key]
    subprocess.run([sys.executable,'-B',str(here/args[0]),*args[1:]],check=True,timeout=420)
if __name__=='__main__':
    with ThreadPoolExecutor(int(sys.argv[3])) as workers:list(workers.map(run,keys[::3]+keys[1::3]+keys[2::3] if sys.argv[2]=='review' else keys[1::3]))
