"""Check piecewise linear overlays with convex support capsules; no raster or vertex-only acceptance."""
import numpy as np,shapely as sh

def separate(group):
 segments=[];ids=[]
 for i,g in enumerate(group):
  p=np.array(g.coords)
  xy=np.stack([p[:-1],p[1:]],axis=1)
  keep=np.linalg.norm(p[1:]-p[:-1],axis=1)>1.e-10
  segments.extend(xy[keep]);ids.extend([i]*int(sum(keep)))
 return np.array(segments),np.array(ids)

def gaps(a,b,tol=.01):
 if not len(a):return (0.,0,None)
 if not len(b):return (sum(t.length for t in a),len(a),a[0].bounds)
 tests,owner=separate(a)
 targets=sh.linestrings(separate(b)[0]);tree=sh.STRtree(targets)
 residual=[];suspect=set()
 # A segment lies in a convex capsule if both its endpoints do. If the support
 # switches mid-segment, subdivide until proved or mark the remaining fragment.
 for depth in range(25):
  if not len(tests):break
  lo,hi=tests[:,0],tests[:,1]
  p0,p1=sh.points(lo),sh.points(hi)
  rows,cols=tree.query(p0,predicate='dwithin',distance=tol)
  nearby=sh.distance(targets[cols],p1[rows])<=tol
  pending=np.ones(len(lo),bool);pending[rows[nearby]]=False
  if not pending.any():break
  unknown=np.flatnonzero(pending)
  left=np.zeros(len(lo),bool);left[rows]=True
  bad=~left[unknown]
  ok=unknown[~bad]
  dropped=unknown[bad]
  if len(ok):
   r,_=tree.query(p1[ok],predicate='dwithin',distance=tol)
   good=np.zeros(len(ok),bool);good[r]=True
   tiny=np.linalg.norm(lo[ok]-hi[ok],axis=1)<=1.e-7
   split=good&~tiny&(depth<24)
   dropped=np.r_[dropped,ok[~split]];ok=ok[split]
  if len(dropped):
   residual.extend(tests[dropped])
   suspect.update(owner[dropped])
  mid=(lo[ok]+hi[ok])/2
  tests=np.concatenate([np.stack([lo[ok],mid],axis=1),np.stack([mid,hi[ok]],axis=1)])
  owner=np.tile(owner[ok],2)
 if not residual:return (0.,0,None)
 f=np.asarray(residual)
 return (float(np.linalg.norm(f[:,1]-f[:,0],axis=1).sum()),len(suspect),list(map(float,np.r_[f[0].min(0),f[0].max(0)])))
def compare(ref,drawn,mode):
 return dict(missing=gaps(ref[0],drawn[0]),extra=gaps(drawn[0],ref[0]),extra_hidden=gaps(drawn[1],ref[1] if mode==1 else []))
