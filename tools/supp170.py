import sys,traceback
from pathlib import Path
from corpus163 import supplement,read
h=Path(sys.argv[1])
for p in sorted((h/'details').glob('*/result.json')):
    if read(p)['status']!='REVIEW':continue
    k=p.parent.name
    if (h/'strip'/k).exists() or not any(p.parent.glob('*/requires_detail.json')):continue
    try:print(k,supplement(h,k,h.parents[1]/'1.5.7/bin/CadReview14.dll'),flush=True)
    except Exception:print(k,'FAIL');traceback.print_exc()
