from pathlib import Path
import json,sys
dest=Path(sys.argv[1])
template=Path(__file__).with_suffix('.html').read_text('utf8')
for token,filename in [('__CATALOG__','catalog.json'),('__REGISTERS__','registers.json')]:
    raw=json.loads((dest/filename).read_text('utf8'))
    template=template.replace(token,json.dumps(raw,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c'))
(dest/'index.html').write_text(template,'utf8')
