"""Independent checks on a completed series, including approved dimension owner and printed ink."""
from native_gap import *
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
def drawn_marks(t):
 out=[]
 for v in t['views']:
  for r in v['segments']:out.append(np.ravel([r['start'][:2],r['end'][:2]])*1000)
 return np.array(out)
def display(v):
 x=''.join(v['text']).strip().replace(',','.')
 return float(re.sub('[^0-9.+-]','',x))
def review(b,old,j):
 prior=read(old/'after.json');updated=read(b/'after.json');stale=read(b/'stale.json')
 ch=read(b/'change.json');stat=read(b/'audit.json')
 check(sha(next(old.glob('*.SLDPRT')))==ch['previous'],'part lineage')
 check([v['view'] for v in prior['views']]==[v['view'] for v in updated['views']],'renamed views')
 for a,z in zip(prior['views'],updated['views']):
  check(a['configuration']==z['configuration'] and a['mode']==z['mode'] and a['scale']==z['scale'],'view changed')
  check([r['key'] for r in a['dims']]==[r['key'] for r in z['dims']],'dimension changed')
  for t,s in zip(a['dims'],z['dims']):
   if t['key']!=j['parameter']:check(t==s,'non-target changed')
 target=[p for v in updated['views'] for p in v['dims'] if p['key']==j['parameter']]
 check(len(target)==1 and abs(target[0]['si']*1000-ch['requested_mm'])<1e-6,'display owner')
 inch=j['unit']=='in';check(abs(display(target[0])*(25.4 if inch else 1.)-ch['requested_mm'])<=(.00005*25.4 if inch else .005)+1.e-8,'display text')
 doc=ezdxf.readfile(b/'after.dxf');views=updated['views'];raw=decompose(doc,views)
 a=drawn_marks(prior);s=drawn_marks(stale);z=drawn_marks(updated)
 check(len(a)==len(s)==ch['old_count'] and np.max(abs(s-a))<1.e-5,'unowned segment')
 check(len(z)==stat['changes'],'segment count')
 delta=np.min(np.max(abs(a[:,None,:]-z[None,:,:]),axis=2),axis=1)
 allvis=[np.asarray(t.coords) for v,g in zip(views,raw) if orthogonal(v) for t in g[0]]
 visible=ink(b/'after.pdf',allvis)
 small=ink(b/'after.pdf',[p.reshape(2,2) for p in z],508,2)
 check(small['missed_paths']==visible['missed_paths']==0,'print discrepancy '+str((visible,small)))
 body,vol=load(b/'source.step')
 return dict(**ch,native_changes=stat['changes'],shifted=int(sum(delta>1.e-5)),max_nearest_mm=float(max(delta)),residual=stat['second_pass'],volume_mm3=vol,visible=visible,managed_ink=small,shown=display(target[0]),model_hash=sha(next(b.glob('*.SLDPRT'))),sheet_hash=sha(next(b.glob('*.SLDDRW'))))
def audit(root,manifest):
 data=[]
 for j in read(manifest):
  folder=root/j['name']
  if not folder.exists():continue
  orig=(manifest.parent/j['source']).resolve().parent;prior=orig
  records=[]
  for i,d in enumerate(j['stages']):
   dest=folder/('step'+str(i));result=review(dest,prior,j);records.append(result)
   print(j['name'],i,result['shown'],result['shifted'],flush=True)
   if i==0 and d:check(result['shifted']>0,'no updated endpoints')
   if d==0 and i>0:check(result['shifted']==0,'idempotence')
   if i==1 and d and abs(result['requested_mm']-records[0]['prior_mm'])<1.e-6:
    old=drawn_marks(read(orig/'after.json'));new=drawn_marks(read(dest/'after.json'))
    # Endpoints from independent DXF saves can differ by one 0.00001 mm increment.
    result['return_max_mm']=float(np.max(np.min(np.max(abs(old[:,None,:]-new[None,:,:]),axis=2),axis=1)))
    check(result['return_max_mm']<=.00001+1.e-12,'failed restoration')
   prior=dest
  data.append(dict(id=j['name'],revisions=records))
 check(data,'no test');write(root/'checked.json',data)
if __name__=='__main__':audit(Path(sys.argv[1]),Path(sys.argv[2]))
