"""Offline QA gallery. Render each crop from the two native plots in identical coordinates."""
import json,subprocess,math,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
def read(p):return json.loads(p.read_text('utf8'))
def extract(pair):
    pdf,png,rect=pair
    if png.exists():return
    x0,y0,x1,y1=rect
    width=max(18.,(x1-x0+8),(y1-y0+7)*2.10)
    scale=min(48,1350/width)
    cmd=['pdftoppm','-r',str(25.4*scale),'-x',str(max(0,round((x0+x1-width)*scale/2))),
         '-y',str(max(0,round((297-(y0+y1+width/2.10)*.5)*scale))),'-W',str(round(width*scale)),
         '-H',str(round(width*scale/2.10)),'-singlefile','-png',pdf,png.with_suffix('')]
    subprocess.run(cmd,check=True,capture_output=True,timeout=70)
def render(root,bad):
    payload=read(root/'validation.json');cases=read(root/'samples.json');samples=[]
    snippets=root/'compare';snippets.mkdir(exist_ok=True)
    for row,info in zip(payload['cases'],cases,strict=True):
        assert row['id']==info['id']
        row.update(info);k=row['id']
        # The drawing table is relative to front minima. Convert only for this UI.
        tab=next(x['rows'] for x in read(root/'cases'/k/'1/native/measured.json') if x['kind']=='TABLE')
        unit=25.4 if row['profile']=='US-M' else 1.
        row['legTable']=[[r[0]]+[str(round(float(c.replace(',','.'))*unit,4)) for c in r[1:]] for r in tab[2:]]
        for fault in row['physical']:
            kind=fault['kind'];zone=fault['print_delta'].get('paper_mm')
            if not zone or kind not in ('rear','phantom','turn','display','body','point'):continue
            for state,source in [('good',root/'cases'/k/str(fault['page'])),('bad',bad/k/kind)]:
                samples.append((source/'native/sheet.pdf',snippets/(k+'-'+kind+'-'+state+'.png'),zone))
    with ThreadPoolExecutor(3) as pool:list(pool.map(extract,samples))
    src=Path(__file__).with_suffix('.html')
    if src.exists():
        html=src.read_text('utf8').replace('__DATA__',json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<','\\u003c'))
        (root/'index.html').write_text(html,'utf8')
if __name__=='__main__':render(*map(Path,sys.argv[1:]))
