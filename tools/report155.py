"""Offline drawing comparison. Every preview comes from a native PDF."""
from pathlib import Path
import json,subprocess
from requirements155 import ROOT,FIELDS
from reference155 import read

def render(pdf,out):
    if not out.is_file():
        subprocess.run(['pdftoppm','-scale-to','1550','-singlefile','-png',pdf,out.with_suffix('')],check=True,capture_output=True)
def report(root):
    root=Path(root)
    data=read(root/'validation.json')
    jobs=read(root/'jobs.json')
    for row in data['cases']:
        key=row['name'];p=root/'models'/key
        render(p/(key+'.pdf'),p/'preview.png')
        row['params']=read(p/'model.json')['dimensions']
        row['formulas']=read(p/'model.json')['equations']
        row['map']=read(root/'drawings'/key/'mapped.json')['bore_segments']
        for i in range(1,row['cad']['pages']+1):
            folder=root/'drawings'/key/str(i)/'native'
            render(folder/'sheet.pdf',folder/'sheet.png')
    payload=dict(checks=data,jobs=jobs,fields={v:k for k,v in FIELDS.items() if k!=v})
    html=(ROOT/'tools/comparison.html').read_text('utf8').replace('__PAYLOAD__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c'))
    (root/'index.html').write_text(html,'utf8')
if __name__=='__main__':
    import sys
    report(Path(sys.argv[1]))
