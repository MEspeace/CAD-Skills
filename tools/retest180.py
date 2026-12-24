"""Second-pass candidate for a straight-line endpoint change, with a new post-edit receipt."""
import os,sys,shutil
from pathlib import Path
from mechanical180 import auto
from native14 import digest,write
from score180 import pixels
import checkpoint180 as cp
h=Path(sys.argv[1]);k=sys.argv[2]
os.environ['CAD180_DLL']=str(h/'bin-final/CadReview14.dll')
root=h/'endpoint';shutil.copytree(h/'review'/k,root)
before=cp.status(root);review=auto(root,h/'opinions'/k/'out.jsonl',True)
res=review['repair'];print(res,flush=True);assert res['status']=='REVIEW'
d=cp.current(root);c=h/'verified/51752B69';delta=pixels(c,d)
print(delta,flush=True)
assert cp.init(h/'review'/('Z'+k),d)['status']=='READY'
r=cp.rollback(root,res['revision'])
assert r['snapshot']==before['snapshot'] and digest(cp.current(root)/'sheet.dwg')==digest(h/'verified'/k/'sheet.dwg')
write(h/'endpoint.json',dict(before=before,receipt=res,rollback=r,pixels=delta))
