"""Independent checks on a completed series, including approved dimension owner and printed ink."""
from silhouette import *
from PIL import Image,ImageFilter
import tempfile,re,subprocess
from io import BytesIO
def ink(file,vectors,dpi=254,radius=1):
 with tempfile.TemporaryDirectory() as td:
  stub=Path(td)/'sheet'
  subprocess.run(['pdftoppm','-gray','-singlefile','-r',str(dpi),str(file),str(stub)],check=True,capture_output=True,timeout=120)
  with Image.open(BytesIO(stub.with_suffix('.pgm').read_bytes())) as im:
   w,h=im.size
   check(abs(w-420*dpi/25.4)<3 and abs(h-297*dpi/25.4)<3,'not A3')
   black=np.asarray(im.filter(ImageFilter.MinFilter(2*radius+1)))<190
 count=0;missing=[]
 for i,p in enumerate(vectors):
  length=np.linalg.norm(np.diff(p,axis=0),axis=1)
  samples=np.r_[0,np.cumsum(length)]
  z=np.linspace(0,samples[-1],max(3,int(math.ceil(samples[-1]/.08))+1))
  x,y=[np.interp(z,samples,p[:,j]) for j in [0,1]]
  c=(x*dpi/25.4).astype(int);r=((297-y)*dpi/25.4).astype(int)
  check(np.min(r)>=0 and np.max(r)<h and np.min(c)>=0 and np.max(c)<w,'outside page')
  ok=black[r,c];count+=len(ok)
  if not ok.all():missing.append([i,int((~ok).sum()),float(x[np.argmin(ok)]),float(y[np.argmin(ok)])])
 return dict(samples=count,missed_paths=len(missing),example=missing[:2],dpi=dpi,window_px=radius)
