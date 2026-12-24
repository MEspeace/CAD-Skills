from silhouette import *
from collections import Counter
def model(folder):
 r=STEPControl_Reader();check(r.ReadFile(str(folder/'assembly.step'))==IFSelect_RetDone and r.TransferRoots()>0,'assembly STEP')
 body=r.OneShape()
 data=read(folder/'drawing.json');views=data['views'];v=views[0]
 ref=project(body,v,.00004)[0]
 return views,v,ref
def assess(ref,paths):
 ids=[];errs=[];rejected=0
 for i,path in enumerate(paths):
  pa=np.array([path.coords[0],path.coords[-1]])
  choices=[]
  for k,q in enumerate(ref):
   a=np.array([q.coords[0],q.coords[-1]])
   for sign in [1,-1]:
    if np.max(np.abs(a[::sign]-pa))<.00001:choices.append((k,sign))
  if len(choices)!=1:rejected+=1;continue
  k,sign=choices[0]
  before=sh.hausdorff_distance(ref[k],path,densify=.25)
  if before>.005:ids.append([i,k,float(before)])
  errs.append(float(before))
 print('matched',len(errs),'reject',rejected,'err',min(errs or [0]),max(errs or [0]),'bad',len(ids),flush=True)
 return errs,ids
if __name__=='__main__':
 root=Path(sys.argv[1]);views,v,ref=model(root)
 for f in [root/'drawing.dxf',*map(Path,sys.argv[2:])]:
  print(f.name,flush=True)
  if f.suffix=='.dxf':
   d=ezdxf.readfile(f);ent=[[] for q in views];raw=decompose(d,views,ent)[0];g=raw[0]
   print(Counter(e.dxftype() for e in ent[0]),compare([ref,[]],raw,2))
   paths=[p for p,e in zip(g,ent[0]) if e.dxftype()=='SPLINE']
   assess(ref,paths)
  else:
   native=read(f);t=np.array(v['transform']);print(native[0]['pts'][0],native[0]['tx'])
   for mode in (0,1):
    paths=[]
    for e in native:
     p=np.array(e['pts']);m=np.array(e['tx'])
     if mode:p=p@m[:9].reshape(3,3)+m[9:12]
     p=(p@t[:9].reshape(3,3)*t[12]+t[9:12])*1000.
     paths.append(sh.LineString(p[:,:2]))
    assess(ref,paths)
