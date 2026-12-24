"""Render a local comparison using genuine post-reopen SOLIDWORKS PDF plots."""
from pathlib import Path
import json,subprocess,sys
root=Path(sys.argv[1]).resolve()
source=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
data=json.loads((root/'validation.json').read_text('utf8'))
dest=root/'preview';dest.mkdir(exist_ok=True)
def render(input,name):
    if not (dest/(name+'.png')).exists():
        subprocess.run(['pdftoppm','-singlefile','-scale-to','2000','-png',input,dest/name],check=True,capture_output=True)
for row in data['cases']:
    key=row['name'];render(root/'models'/key/(key+'.pdf'),key)
    if source and key.endswith('_B'):render(source/key/'wrong.pdf',key+'_wrong')
template=Path(__file__).with_name('gallery.html').read_text('utf8')
(root/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),'utf8')
