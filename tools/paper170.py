from pathlib import Path
from corpus170 import CASES
from corpus163 import read,save
from mechanical170 import verify_details
from ingest170 import verify
import sys,traceback
FIX={'YAT35','YAT64','YMJ41','YVU302'}

def check(h,k):
    src=h/'master'/k
    if not (src/'status.json').exists():return
    spec=read(src/'status.json')
    if spec['enlargement_required'] and not (h/'details'/k/'result.json').exists():return
    try:
        model=verify(h/'samples'/(k+'.step'),src)
        detail=verify_details(src,h/'details'/k,h/'strip'/k)
        save(h/'paper'/(k+'.json'),dict(model=model,detail=detail,approved=False))
        print('OK',k,detail,flush=True)
    except Exception:
        print('FAIL',k,flush=True);traceback.print_exc()
if __name__=='__main__':
    base=Path(sys.argv[1])
    for k in sys.argv[2:] or sum((list(x) for x in CASES.values()),[]):
        check(base/('unique' if k in FIX else 'fresh'),k)
