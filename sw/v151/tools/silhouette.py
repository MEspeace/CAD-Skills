"""Project the exported B-rep with Open Cascade. No SOLIDWORKS session required."""
from pathlib import Path
import numpy as np, shapely as sh, ezdxf, math,json,sys,hashlib
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepLib import BRepLib
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_EDGE,TopAbs_SOLID
from OCP.TopoDS import TopoDS
TOL=.01
def check(ok,msg):
 if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(step):
 r=STEPControl_Reader()
 check(r.ReadFile(str(step))==IFSelect_RetDone and r.TransferRoots()>0,'invalid STEP')
 body=r.OneShape();it=TopExp_Explorer(body,TopAbs_SOLID)
 check(it.More(),'no STEP solid');it.Next();check(not it.More(),'multiple STEP solids')
 check(BRepCheck_Analyzer(body).IsValid(),'invalid boundary representation')
 mp=GProp_GProps();BRepGProp.VolumeProperties_s(body,mp,1e-9)
 return body,mp.Mass()
def project(body,v,sag=.0003):
 t=np.asarray(v['transform'],float)
 u,up,n=t[:9].reshape(3,3).T
 check(np.allclose(np.cross(u,up),n,atol=1e-8,rtol=0),'invalid view frame')
 check(abs(t[12]-v['scale'])<1e-8 and t[12]>0,'incorrect scale')
 tool=HLRBRep_Algo()
 tool.Add(body);tool.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*n),gp_Dir(*u))))
 tool.Update();tool.Hide();r=HLRBRep_HLRToShape(tool)
 groups=[]
 for compounds in [[r.VCompound(),r.OutLineVCompound(),r.Rg1LineVCompound()],[r.HCompound(),r.OutLineHCompound(),r.Rg1LineHCompound()]]:
  edges=[]
  for compound in compounds:
   if compound.IsNull():continue
   BRepLib.BuildCurves3d_s(compound)
   it=TopExp_Explorer(compound,TopAbs_EDGE)
   while it.More():
    edge=TopoDS.Edge(it.Current());it.Next()
    a=GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(edge),sag/t[12])
    check(a.IsDone(),'curve conversion failed')
    if a.NbPoints()<2:continue
    p=np.array([a.Value(i).Coord()[:2] for i in range(1,a.NbPoints()+1)])*t[12]+t[9:11]*1000
    if np.max(np.ptp(p,axis=0))>1e-7:edges.append(sh.LineString(p))
  groups.append(edges)
 return groups
def orthogonal(v):
 t=np.asarray(v['transform'])[:9].reshape(3,3)
 return bool(np.allclose(np.abs(t),np.rint(np.abs(t)),atol=1e-7))
def decompose(drawing,views,entities=None):
 doc=ezdxf.readfile(drawing) if isinstance(drawing,Path) else drawing
 check(doc.units in [1,4],'DXF units')
 f=25.4 if doc.units==1 else 1.
 boxes=[np.array(v['outline']).reshape(2,2)*1000 for v in views]
 result=[[[],[]] for v in views]
 for e in doc.modelspace():
  d=e.dxf
  if d.layer!='0':continue
  layer=doc.layers.get(d.layer)
  check(not d.invisible and not layer.is_frozen() and not layer.is_off() and layer.dxf.plot,'invisible geometry')
  kind=e.dxftype();typ=d.linetype.upper()
  check(typ in ['CONTINUOUS','HIDDEN'],'unrecognized line type '+typ)
  if kind=='LINE':p=np.array([d.start,d.end])[:,:2]*f
  elif kind=='LWPOLYLINE':
   check(not e.has_arc,'unsupported polyline bulge')
   p=np.array(e.get_points('xy'))*f
   if e.closed:p=np.vstack((p,p[0]))
  elif kind in ['ARC','SPLINE','CIRCLE','ELLIPSE']:
   p=np.array(list(e.flattening(.00035/f)))[:,:2]*f
  else:raise ValueError('unsupported DXF '+kind)
  allowed=[i for i,(lo,hi) in enumerate(boxes) if np.all(p>=lo-.01) and np.all(p<=hi+.01)]
  check(len(allowed)==1,'no unique drawing view '+str((kind,allowed,p[0],p[-1])))
  result[allowed[0]][int(typ=='HIDDEN')].append(sh.LineString(p))
  if entities is not None:entities[allowed[0]].append(e)
 return result
def gaps(a,b,tol=TOL):
 if not a:return (0.,0,None)
 if not b:return (sum(t.length for t in a),len(a),a[0].bounds)
 tree=sh.STRtree(b)
 residual=[]
 for g in a:
  near=tree.query(g,predicate='dwithin',distance=tol*1.1)
  if not len(near):residual.append(g);continue
  bunch=tree.geometries.take(near)
  if any(g.equals(v) for v in bunch):continue
  # Snap only computational noise at 1e-8 mm, separately union the
  # reference edges before buffering to prevent slivers from self-overlap.
  merged=sh.union_all(bunch,grid_size=1e-8)
  diff=g.difference(sh.buffer(merged,tol,quad_segs=16))
  if diff.length>1e-6:
   # Prove residual containment directly. Point-to-set distance is
   # 1-Lipschitz along a line, so max(sample distance)+half-step
   # bounds the distance everywhere, including between samples.
   for piece in sh.get_parts(diff):
    if piece.length<=1e-7:continue
    steps=max(1,math.ceil(piece.length/(tol*.25)))
    samples=sh.line_interpolate_point(piece,np.linspace(0,piece.length,steps+1))
    upper=max(sh.distance(samples,merged))+piece.length/(2*steps)
    if upper>tol:residual.append(piece)
 return (sum(s.length for s in residual),len(residual),residual[0].bounds if residual else None)
def compare(ref,drawn,mode):
 v,h=ref;va,ha=drawn
 result=dict(missing=gaps(v,va),extra=gaps(va,v))
 if mode==1:result['missing_hidden']=gaps(h,ha+va)
 result['extra_hidden']=gaps(ha,h if mode==1 else [])
 return result
def run(root,stage='before',show=True):
 doc=read(root/(stage+'-drawing.json'))
 solid,vol=load(root/(stage+'.step'))
 model=read(root/(stage+'-part.json'))
 check((doc['unit']==3)==(ezdxf.readfile(root/(stage+'.dxf')).units==1),'in/mm')
 drawn=decompose(root/(stage+'.dxf'),doc['views'])
 if show:print(root.name,'delta vol',vol-model['volume'])
 for i,v in enumerate(doc['views']):
  if not orthogonal(v):continue
  ref=project(solid,v)
  res=compare(ref,drawn[i],v['mode'])
  if show:print(i,[len(r) for r in ref],[len(r) for r in drawn[i]],{k:t for k,t in res.items() if t[1]},flush=True)
if __name__=='__main__':
 for f in sys.argv[1:]:
  try:run(Path(f))
  except Exception as e:print(f,str(e)[:260])
