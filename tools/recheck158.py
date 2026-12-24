"""Re-run the complete source-dependent audit on a 1.5.8 test batch."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from audit157 import review
from audit158 import audit
from native14 import read
from reading157 import validate
from legibility157 import analyze


def check(folder):
    k=folder.name
    h=folder.parents[1]
    source=h/'samples'/(k+'.step')
    master=h/('recheck' if k=='LVO16' else 'master')/k
    full=h/'full'/k
    st=read(master/'status.json')
    main=review(source,master,st['profile'],st['projection'],read(master/'route.json'),'1.5.8')
    extra=audit(source,master,folder)
    for i,ids in [(1,[0,3]),(2,[2])]:
        page=full/str(i)
        if validate(master,page,ids)!=read(full/'layout.json')['pages'][i-1]:raise ValueError(k+' FULL')
        if analyze(page)['flags']:raise ValueError(k+' FULL_PAPER')
    if extra['source']!=main['source_sha256']:raise ValueError('SOURCE')
    print(k,extra['status'],flush=True)


if __name__=='__main__':
    root=Path(sys.argv[1])
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,[p.parent for p in sorted((root/'plates').glob('*/audit.json'))]))
