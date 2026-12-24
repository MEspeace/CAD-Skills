from pathlib import Path
import json,sys
dest=Path(sys.argv[1])
catalog=json.loads((dest/'catalog.json').read_text('utf8'))
template=Path(__file__).with_suffix('.html').read_text('utf8')
(dest/'index.html').write_text(template.replace('__CATALOG__',json.dumps(catalog,ensure_ascii=False).replace('<',r'\u003c')),'utf8')
