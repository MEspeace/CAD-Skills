"""Single pending snapshot verifier used by the debounced event consumer."""
import sys,json
from pathlib import Path
from accept158 import figure,read,save,sha
from sw_plan158 import prepare
if __name__=='__main__':
    spec,source,snapshot=sys.argv[1:4]
    j=read(Path(spec));path=Path(snapshot)
    row=read(path/'views.json')
    if sha(source)!=j['sha256']:raise ValueError('changed input')
    expected=prepare(Path(source),j['profile'])
    if j['id']!=expected['id'] or j['projection']!=expected['projection']:raise ValueError('case or projection changed')
    j=expected
    result=figure(path,j,row['thickness'],Path(source),diameter=row['diameter'])
    result.update(model=sha(path/(j['id']+'.SLDPRT')),drawing=sha(path/(j['id']+'.SLDDRW')),approval=False)
    save(path/'geometry.json',result)
