"""Offline event review. Use the actual reopened drawings, not a synthetic mockup."""
from pathlib import Path
import json,subprocess,sys
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def render(root):
    result=read(root/'validation.json');g=root/'preview';g.mkdir(exist_ok=True)
    jobs=read(root/'jobs.json');files={s['id']:s for s in read(root/'sources.json')}
    for j,item in zip(jobs,result['items'],strict=True):
        k=j['id'];assert k==item['id']
        item['sourceInfo']=files.get(k,{})
        item['features']=dict(edges=len(j['outline']),holes=len(j['holes']),slots=len(j['openings']),faces=j['faces'],level=j['level'],extent=j['extent'])
        views=read(root/'models'/k/'R00/views.json')['views']
        item['features']['centers']=[v['position'][1]*1000 for v in views[:2]]
        item['events']=read(root/'models'/k/'events.json')
        for tag in ['R00','R01','R02','failure']:
            pdf=(root/'models'/k/tag if tag!='failure' else root/'faults'/k)/'sheet.pdf'
            assert pdf.is_file()
            subprocess.run(['pdftoppm','-scale-to','3600','-singlefile','-png',pdf,g/(k+'-'+tag)],check=True,timeout=90,capture_output=True)
    html=(Path(__file__).parent/'gallery.html').read_text('utf8').replace('__REPORT__',json.dumps(result,ensure_ascii=False,allow_nan=False).replace('<','\\u003c'))
    (root/'index.html').write_text(html,'utf8')
if __name__=='__main__':render(Path(sys.argv[1]))
