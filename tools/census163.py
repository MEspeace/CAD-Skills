"""Independent face accounting for all unfamiliar specimen masters, including assemblies."""
from pathlib import Path
import sys,json
from concurrent.futures import ProcessPoolExecutor
from corpus163 import CASES
from native14 import read,digest
import draft163

def one(job):
    h,k=job
    step=h/'corpus/samples'/(k+'.step')
    info=draft163.inspect(step);root=h/'corpus'
    src=(root/'fixed/master'/k if (root/'fixed/master'/k/'status.json').exists() else root/'master'/k)
    st=read(src/'status.json')
    assert st['status']=='NATIVE_REVIEW' and st['source_sha256']==info['source']==digest(step)
    assert st['faces']==info['total'] and len(info['models'])==st['solids']
    print(k,info['total'],len(info['queue']),flush=True)
    return dict(key=k,profile=st['profile'],bodies=st['solids'],faces=info['total'],candidates=len(info['queue']),
                inclined_planes=sum(len(b['planes']) for b in info['models']),
                holds=sum(len(b['held']) for b in info['models']),source=info['source'],
                potential_features=[dict(id=t['id'],mode=t['view'],kind=t['kind']) for t in info['queue']],
                status='PARTIAL',complete_design=False)

if __name__=='__main__':
    h=Path(sys.argv[1])
    with ProcessPoolExecutor(2) as pool:rows=list(pool.map(one,[(h,k) for pair in CASES.values() for k in pair]))
    print('faces',sum(r['faces'] for r in rows))
    (h/'census.json').write_text(json.dumps(rows,indent=1),'utf8')
