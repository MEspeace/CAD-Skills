"""Render an offline review dashboard with paired native printed excerpts."""
from pathlib import Path
import json,sys
def load(path):return json.loads(path.read_text('utf-8-sig'))
def render(out):
    data=load(out/'validation.json')
    cases=load(out/'samples.json')
    for x,case in zip(data['cases'],cases,strict=True):
        assert x['id']==case['id']
        x.update(case);x['notes']=load(out/'cases'/x['id']/'audit.json')['section']
    page=(Path(__file__).with_name('report156.html')).read_text('utf8')
    (out/'index.html').write_text(page.replace('__JSON__',json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c')),'utf8')
if __name__=='__main__':render(Path(sys.argv[1]))
