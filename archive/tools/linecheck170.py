"""Reopen external control sheets and all damaged copies without rendering or using draft entities."""
from pathlib import Path
from corpus170 import CASES
from corpus163 import read,save
import sys
from audit157 import geometry

def test(h,k,kind):
    src=h/'master'/k;spec=read(src/'status.json')
    leaf=src/'1/native' if kind=='master' else h/'faults'/k/'native'
    if not (leaf/'readback.dxf').exists():return
    try:
        evidence=geometry(h/'samples'/(k+'.step'),leaf,spec['profile'],spec['projection'],read(src/'route.json'))
        result=dict(status='PASS',evidence=evidence)
    except Exception as err:result=dict(status='FAIL',reason=str(err)[:220])
    print(k,kind,result['status'],result.get('reason',''),flush=True)
    save(h/'recheck'/kind/(k+'.json'),result)

if __name__=='__main__':
    h=Path(sys.argv[1])
    for k in sys.argv[2:] or sum((list(x) for x in CASES.values()),[]):
        test(h,k,'master');test(h,k,'fault')
