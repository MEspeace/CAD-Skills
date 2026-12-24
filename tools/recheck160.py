"""Re-open evidence for the local 1.6.0 test corpus. Original STEP sources required."""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from fault159 import source
from native14 import read
from audit157 import review
import face160,stationcheck160,verify159,reading157,sizecheck159,tiles159
from legibility157 import analyze


def one(src):
    k=src.name;h=src.parents[1];step=h/'samples'/(k+'.step');st=read(src/'status.json')
    joint=source(h,k);full=h/'full'/k;size=h/'sizes'/k;tiles=h/'tiles'/k
    master=review(step,src,st['profile'],st['projection'],read(src/'route.json'),'1.6.0')
    if master['source_sha256']!=st['source_sha256']:raise ValueError(k+' SOURCE')
    if verify159.check(step,src,joint)!=read(joint/'audit.json'):raise ValueError(k+' DETAILS')
    extra=set()
    for i,ids in enumerate([[0,3],[1,2]],1):
        p=full/str(i)
        if reading157.validate(src,p,ids)!=read(full/'layout.json')['pages'][i-1]:raise ValueError(k+' FULL')
        extra.update(ids[v-1] for v in analyze(p)['tiny_views'])
    if extra:
        cov=read(tiles/'coverage.json')
        if sorted(extra)!=cov['views']:raise ValueError(k+' STRIPS')
        for i,record in enumerate(cov['pages'],1):
            if tiles159.verify(src,tiles/str(i))!=record:raise ValueError(k+' STRIP_SHIFT')
    if st['solids']==1:
        a=read(size/'audit.json')
        value=sizecheck159.check(step,st['profile'],[size/str(j+1) for j in range(a['pages'])],full=True)
        if value!=a:raise ValueError(k+' REGISTER')
        reg=size/'1/machining159.json'
        extra=h/'face'/k
        faces=face160.check(step,st['profile'],[extra/'1'],reg)
        if faces!=read(extra/'audit.json'):raise ValueError(k+' FACE_REPLAY')
        coords=h/('retry' if k=='NFC163' else 'maps')/k
        positions=stationcheck160.check(step,src,reg,sorted(q.parent for q in coords.glob('*/checks.json')))
        if positions!=read(coords/'final.json'):raise ValueError(k+' STATION_REPLAY')
    print(k,'REVIEW',flush=True)


if __name__=='__main__':
    with ProcessPoolExecutor(3) as ex:list(ex.map(one,sorted(p.parent for p in (Path(sys.argv[1])/'master').glob('*/status.json'))))
