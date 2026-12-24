from pathlib import Path
import sys,traceback,collections
from review181 import raw_dwg
from review190.drawing import base_doc
from review190.ledger import read,file_hash
h=Path(sys.argv[1]);seen=set()
for f in sorted((h/'field').glob('W*/source.dwg')):
 d=f.parent;out=d/'source';sha=file_hash(f)
 if sha in seen:continue
 seen.add(sha)
 try:
    if not (out/'native/sheet.dwg').exists():raw_dwg(f,out,h/'bin/CadReview14.dll')
    doc,entities=base_doc(out/'native/readback.dxf')
    print(d.name,doc.units,len(doc.layouts),collections.Counter(e.dxftype() for e in entities.values()),dict(collections.Counter(e.dxf.layer for e in entities.values()).most_common(10)),flush=True)
    assert file_hash(f)==sha
 except Exception:traceback.print_exc()
