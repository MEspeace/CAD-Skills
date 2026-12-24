"""Reconcile sampled native drawing edges, HLR and reopened DXF. All lengths are paper mm."""
from curves import *
from report_cycle import ink
def transform(points,tr):
 m=np.asarray(tr,float)
 return np.array(points)@m[:9].reshape(3,3)*m[12]+m[9:12]
def native_edges(folder,view):
 result=[]
 for e in read(folder/'edges.json'):
  samples=transform(e['pts'],e['tx'])
  marks=transform([e['a'],e['b']],e['tx'])
  q=transform(samples,view['transform'])[:,:2]*1000
  p=transform(marks,view['transform'])[:,:2]*1000
  result.append((e['name'],sh.LineString(q),p))
 return result
def pairs(paths,ref,tol=.00001):
 ends=np.array([[r.coords[0],r.coords[-1]] for r in ref]);errors=[];targets=[];miss=[]
 for i,p in enumerate(paths):
  a=np.array([p.coords[0],p.coords[-1]])
  dist=np.minimum(np.abs(ends-a).max(axis=(1,2)),np.abs(ends-a[::-1]).max(axis=(1,2)))
  match=np.flatnonzero(dist<tol)
  if len(match)!=1:miss.append((i,float(dist.min())));continue
  k=int(match[0]);check(k not in targets,'repeated ref')
  targets.append(k);errors.append(float(sh.hausdorff_distance(ref[k],p,densify=.25)))
 return dict(indices=targets,errors=errors,miss=miss,max=max(errors or [0]),count=len(targets),over=sum(v>.01 for v in errors))
def inspect(root,folder):
 views,v,ref=model(root);edges=native_edges(folder,v);paths=[q[1] for q in edges]
 print('native',len(paths),flush=True)
 for method in [0,1]:
  seq=paths if method==0 else [sh.LineString(q[2]) for q in edges]
  pairs0=pairs(seq,ref)
  print('sample' if not method else 'vertex',pairs0['count'],pairs0['max'],pairs0['miss'][:1],flush=True)
 print('first',edges[0][2],np.asarray(paths[0].coords)[[0,-1]],flush=True)
 for scale in [650,750,800]:
  f=(folder/('v'+str(scale)+'.dxf')) if scale!=650 else root/'drawing.dxf'
  if not f.exists():continue
  data=read(folder/('view'+str(scale)+'.json'))['views'] if scale!=650 else views
  d=ezdxf.readfile(f);ent=[[] for _ in data];raw=decompose(d,data,ent)[0]
  v1=data[0];s=v1['scale']/v['scale'];pts1=np.array(v1['transform'])[9:11]*1000;pts0=np.array(v['transform'])[9:11]*1000
  mapped=[sh.LineString((np.array(r.coords)-pts0)*s+pts1) for r in ref]
  matches=pairs([line for line,e in zip(raw[0],ent[0]) if e.dxftype()=='SPLINE'],mapped)
  print('scale',scale,matches['count'],matches['max'],matches['over'],flush=True)
if __name__=='__main__':inspect(Path(sys.argv[1]),Path(sys.argv[2]))
