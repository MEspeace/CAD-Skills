"""Independent HLR, guarded damage fixtures and model-driven replacement validation."""
from silhouette import *
from ink154 import ink
from proof154 import gaps,compare
import traceback,contextlib
from collections import Counter

def write(path,item):
 with path.open('x',encoding='utf8') as fp:json.dump(item,fp,ensure_ascii=False,indent=1,allow_nan=False,default=lambda a:a.tolist())
def ends(q):
 return np.array([q.coords[0],q.coords[-1]])
def nearest(points,refs,tol=.00008):
 if not len(refs):return []
 a=np.array(refs)
 d=np.minimum(abs(a-points).max(axis=(1,2)),abs(a-points[::-1]).max(axis=(1,2)))
 return list(map(int,np.flatnonzero(d<tol)))
def distance(a,b):
 return float(sh.hausdorff_distance(a,b,densify=.25))
def source(folder,view):
 r=STEPControl_Reader()
 check(r.ReadFile(str(folder/'source.step'))==IFSelect_RetDone and r.TransferRoots()>0,'unreadable STEP')
 s=r.OneShape();check(BRepCheck_Analyzer(s).IsValid(),'invalid export')
 return project(s,view,.00008)[0]
def baseline(folder,views):
 doc=ezdxf.readfile(folder/'before.dxf');ent=[[] for v in views]
 raw=decompose(doc,views,ent)
 return raw,[e.dxftype() for e in ent[0]]
def options(x,refs,raw,types,view):
 er=np.asarray([ends(q) for q in refs]);ed=np.asarray([ends(q) for q in raw]);out=[]
 nedges=np.asarray([[t['a'],t['b']] for t in x])
 for t in x:
  p=np.array([t['a'],t['b']])
  j=nearest(p,er);k=nearest(p,ed)
  if len(j)!=1 or len(k)!=1 or len(nearest(p,nedges))!=1:continue
  j,k=j[0],k[0];src=refs[j];line=t['kind']=='line'
  if src.length<1. or src.length>155 or (line and types[k]!='LINE'):continue
  err=distance(src,raw[k])
  if err>.05:continue
  deviation=distance(src,sh.LineString(p))
  if not line and deviation<.015:continue
  if line and deviation>1.e-5:continue
  pts=ends(src) if line else sh.get_coordinates(sh.line_interpolate_point(src,np.linspace(0,1,49),normalized=True))
  tform=np.array(view['transform'])
  # Use sheet coordinates only for the current revision. Later revisions resolve the original geometry from scratch.
  out.append(dict(index=t['index'],owner=t['name'],source=t['kind'],kind='line' if line else 'spline',paper=pts,
    ref=j,drawn=k,dxftype=types[k],before_mm=err,length=src.length,curvature=deviation))
 return out
def choose(candidates,inject):
 curves=sorted([q for q in candidates if q['kind']=='spline'],key=lambda a:(a['source']!='spline',-a['before_mm'],-a['length']))
 lines=sorted([q for q in candidates if q['kind']=='line'],key=lambda a:-a['length'])
 if inject:
  return lines[:2]+curves[:2]
 return [q for q in curves if q['before_mm']>.01][:32]
def relink(candidates,current,frame,base):
 # Recover the same edges in the new model frame, not the longest edges of the next state.
 # The current driver is scaling around the model origin, position is retained by the assembly.
 seen=set();out=[];old=np.array(base['frame']);now=np.array(frame)
 check(np.max(abs(old[:9]-now[:9]))<1.e-8,'view rotated')
 for a in base['paths']:
  points=(np.array(a['paper'])-old[9:11]*1000)/(old[12]*base['factor'])
  target=points*current*now[12]+now[9:11]*1000
  found=[]
  for q in candidates:
   if q['source']!=a['source'] or q['owner']!=a['owner'] or q['kind']!=a['kind']:continue
   if distance(sh.LineString(q['paper']),sh.LineString(target))<.003:found.append(q)
  check(len(found)==1 and found[0]['index'] not in seen,'changed or ambiguous source geometry')
  item=found[0]
  item['prior_index']=a['index']
  item['moved_mm']=distance(sh.LineString(item['paper']),sh.LineString(a['paper']))
  seen.add(item['index']);out.append(item)
 return out
def plan(folder,inject):
 views=read(folder/'views.json')['views'];v=views[0]
 check(len(views)==2 and v['mode']==2 and orthogonal(v),'unsupported sheet')
 refs=source(folder,v)
 raw,types=baseline(folder,views)
 edges=read(folder/'edges.json')
 options0=options(edges,refs,raw[0][0],types,v)
 event=read(folder/'event.json')
 if event['revision']==0 and inject:selected=choose(options0,True)
 else:
  base=read(folder.parent/('r0/plan.json' if inject else 'seed.json'))
  check(v['configuration']==base['configuration'] and v['view']==base['view'],'configuration or view identity')
  factors=event.get('scales')
  if factors:
   check(np.allclose(np.asarray(v['transform'][:9]),np.eye(3).flatten(),rtol=0,atol=1.e-8),'nonstandard target view')
  selected=relink(options0,np.array(factors[:2]) if factors else event['requested'],v['transform'],base)
 write(folder/'screen.json',dict(available=dict(Counter(q['source'] for q in options0)),observed=dict(Counter(q['kind'] for q in edges)),
   before=compare([refs,[]],raw[0],2),input=sha(folder/'source.step'),fixture=inject))
 check(selected,'no unique supported candidates')
 write(folder/'plan.json',dict(paths=selected,factor=event['requested'],source=sha(folder/'source.step'),frame=v['transform'],view=v['view'],configuration=v['configuration']))
def gather(folder,views):
 doc=ezdxf.readfile(folder/'after.dxf')
 layer=doc.layers.get('SW154-SYNC');check(not layer.is_off() and layer.dxf.plot and not layer.is_frozen(),'managed layer')
 f=25.4 if doc.units==1 else 1.
 ex=[];kinds=[]
 for e in doc.modelspace():
  if e.dxf.layer!='SW154-SYNC':continue
  check(not e.dxf.invisible,'managed object hidden')
  k=e.dxftype();kinds.append(k)
  if k=='LINE':xyz=np.array([e.dxf.start,e.dxf.end])[:,:2]
  elif k=='SPLINE':xyz=np.array(list(e.flattening(.0001/f)))[:,:2]
  else:raise ValueError('unexpected managed '+k)
  ex.append(sh.LineString(xyz*f))
 return decompose(doc,views),ex,kinds
def check_target(geom,paths):
 hits=[];errors=[]
 for p in paths:
  m=nearest(ends(p),[ends(q) for q in geom],.001)
  check(len(m)==1 and m[0] not in hits,'unresolved replacement')
  hits+=m;errors.append(distance(geom[m[0]],p))
 check(len(hits)==len(geom),'unexpected replacement')
 check(max(errors)<.01,'target exceeds 0.01 mm '+str(max(errors)))
 return errors
def review(folder):
 origin=read(folder/'views.json');views=origin['views'];current=read(folder/'reopened.json')
 for a,b in zip(views,current['views'],strict=True):
  check(all(a[t]==b[t] for t in ['configuration','view','scale','mode','dims']) and np.max(abs(np.subtract(a['transform'],b['transform'])))<1.e-8,'reference changed')
 screen=read(folder/'screen.json');data=read(folder/'plan.json')
 check(sha(folder/'source.step')==data['source']==screen['input'],'source changed')
 refs=source(folder,views[0]);before,_=baseline(folder,views)
 missing=decompose(folder/'missing.dxf',views);raw,ex,kinds=gather(folder,views)
 actual=[sh.LineString(x['points']) for x in read(folder/'native.json')]
 expected=[refs[q['ref']] for q in data['paths']]
 model=check_target(actual,expected);exported=check_target(ex,expected)
 lost=[gaps([q],missing[0][0])[0] for q in expected]
 check(all(x>.001 for x in lost),'hidden edge also drawn elsewhere '+str(lost))
 ref=[refs,[]];after=compare(ref,[raw[0][0]+ex,raw[0][1]],2)
 iso=compare(before[1],raw[1],2)
 delta=compare([before[0][0],[]],[raw[0][0]+ex,[]],2)
 printcheck=ink(folder/'after.pdf',[np.array(p.coords) for p in expected],508,2)
 status=dict(native_error=model,dxf_error=exported,removed_mm=lost,front=after,iso=iso,change=delta,
  ink=printcheck,fixture=screen['fixture'],line=kinds.count('LINE'),spline=kinds.count('SPLINE'),
  all_front_print=ink(folder/'after.pdf',[np.array(p.coords) for p in refs]),source=sha(folder/'source.step'))
 write(folder/'check.json',status)
 check(not printcheck['missed_paths'],'missing print ink')
 check(not any(v[1] for v in iso.values()),'isometric view changed')
 check(not any(v[1] for v in delta.values()),'collateral changes')
if __name__=='__main__':
 for row in sys.stdin:
  try:
   req=json.loads(row);folder=Path(req['dir'])
   with contextlib.redirect_stdout(sys.stderr):
    if req['op']=='plan':plan(folder,req['inject'])
    elif req['op']=='review':review(folder)
    else:raise ValueError(req['op'])
   print('OK',flush=True)
  except Exception:
   traceback.print_exc(file=sys.stderr);print("HOLD",flush=True)
