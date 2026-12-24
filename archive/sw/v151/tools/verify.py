"""Verify local run results from a job manifest. Does not connect to a live CAD system."""
from silhouette import *
from restore import propose,proposals
from collections import Counter
from PIL import Image
import subprocess,io,re,json,copy,time
from decimal import Decimal
from concurrent.futures import ProcessPoolExecutor

def same(a,b,eps=1e-7):return abs(a-b)<eps
def normalize(s):
 return ''.join(s.split()).replace('%%c','Ø').replace('<MOD-DIAM>','Ø').replace(',','.')
def measured(d):
 check(not d['hard'] and d['show'],'overridden dimension')
 words=normalize(''.join(d['text']));lead=normalize(d['prefix'])
 check(words.startswith(lead),'prefix mismatch')
 txt=words[len(lead):]
 check(re.fullmatch(r'-?(?:\d+(?:\.\d+)?|\.\d+)',txt),'display not a simple linear measurement')
 return txt,words
def model_pair(b,a,job):
 check(b['tree']==a['tree'] and b['config']==a['config']==job['configuration'],'tree or configuration drift')
 check(not b['eqs'] and not a['eqs'] and not b['depend'] and not a['depend'],'external dependencies or equations')
 check(len(b['solid'])==len(a['solid'])==b['configCount']==a['configCount']==1,'unsupported body or configuration count')
 check(not any(f['err'] or f['warning'] for f in a['tree']),'feature error')
 check(b['unit']==a['unit'] and a['unit'] in (0,3),'model units')
 check(b['volume']>0 and a['volume']>0,'body volume')
 orig={d['key']:d for d in b['dims']};edits={}
 for x in job['changes']:
  key=x['selector']
  if '@' not in key:
   matches=[q for q in orig if q.split('@')[0]==key]
   check(len(matches)==1,'driver lookup')
   key=matches[0]
  check(key not in edits and orig[key]['candidate'] and x['unit'] in ('mm','in'),'not a driver')
  scale=.001 if x['unit']=='mm' else .0254
  check(same(orig[key]['si'],x['from']*scale,1e-9),'wrong source value')
  edits[key]=x['to']*scale
 check(len(orig)==len(a['dims'])==len(b['dims']),'changed driver count')
 for d in a['dims']:
  key=d['key']
  check(same(d['si'],edits.get(key,orig[key]['si']),1e-9),'wrong restored value')
  check(d['candidate']==orig[key]['candidate'] and d['type']==orig[key]['type'],'driver lost')
 return edits
def dimensions(model,draw,dxf):
 check(draw['unit']==model['unit'] and dxf.units==(1 if draw['unit']==3 else 4),'drawing units')
 native={d['key']:d for d in model['dims']};l=[]
 factor=Decimal('25.4' if draw['unit']==3 else '1')
 for v in draw['views']:
  check(model['config']==v['configuration'],'wrong drawing configuration')
  for d in v['dims']:
   driver=native[d['key']]
   check(driver['type']==0 and same(driver['si'],d['si'],1e-9),'incorrect reference')
   txt,words=measured(d)
   n=len(txt.split('.')[1]) if '.' in txt else 0
   target=Decimal(str(driver['si']))*1000/factor
   check(abs(target-Decimal(txt))<=Decimal('0.5').scaleb(-n)+Decimal('1e-9'),'wrong displayed value')
   l.append((words,d['si']*1000))
 refs=list(l)
 for dim in dxf.modelspace().query('DIMENSION'):
  txt=normalize(''.join(e.text for e in dim.virtual_entities() if e.dxftype()=='MTEXT'))
  val=dim.get_measurement()*float(factor)
  match=next((i for i,(t,v) in enumerate(refs) if txt==t and same(v,val,1e-5)),None)
  check(match is not None,'unmatched DXF dimension '+str((txt,val)))
  refs.pop(match)
 check(not refs,'lost DXF dimension')
 return len(l)
def ink(pdf,properties,refs):
 result=subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',str(pdf)],capture_output=True,check=True,timeout=45)
 with Image.open(io.BytesIO(result.stdout)) as image:
  A=np.asarray(image)
 h,w=A.shape
 check(abs(w-properties[5]*10000)<2 and abs(h-properties[6]*10000)<2,'wrong paper')
 total=0;miss=0;longest=0.
 for ref in refs.values():
  for path in ref[0]:
   n=max(2,math.ceil(path.length/.08)+1)
   points=sh.get_coordinates(sh.line_interpolate_point(path,np.linspace(0,path.length,n)))
   x=np.floor(points[:,0]*10).astype(int); y=np.floor(h-points[:,1]*10).astype(int)
   check(x.min()>=1 and y.min()>=1 and x.max()<w-1 and y.max()<h-1,'unplottable')
   hits=np.minimum.reduce([A[y+i,x+j] for i in (-1,0,1) for j in (-1,0,1)])<200
   total+=n;miss+=int(n-hits.sum())
   run=max(np.diff(np.r_[-1,np.flatnonzero(hits),n])-1)*path.length/(n-1)
   longest=max(longest,float(run))
 return dict(samples=total,uninked=miss,longest_blank_mm=longest)
def stage_files(p,stage,patch=False):
 model=read(p/(stage+'-part.json'));draw=read(p/(stage+'-drawing.json'))
 vs=draw['views'];doc=ezdxf.readfile(p/(stage+'.dxf'))
 solid,vol=load(p/(stage+'.step'))
 check(abs(vol-model['volume'])<=max(.001,.000001*model['volume']),'STEP volume discrepancy')
 count=dimensions(model,draw,doc);drawn=decompose(doc,vs)
 refs={i:project(solid,v) for i,v in enumerate(vs) if orthogonal(v)}
 check(len(refs)>0,'no orthogonal views')
 errors={i:compare(projected,drawn[i],vs[i]['mode']) for i,projected in refs.items()}
 residual={str(i):{k:x for k,x in r.items() if x[1]} for i,r in errors.items() if any(x[1] for x in r.values())}
 plot=ink(p/(stage+'.pdf'),draw['properties'],refs)
 axon={}
 for i,v in enumerate(vs):
  if i in refs:continue
  proj=project(solid,v)
  iso=compare(proj,drawn[i],v['mode'])
  axon[i]={'segments':len(drawn[i][0]),'differences':{k:x for k,x in iso.items() if x[1]}}
 corrected=[]
 if residual and patch:
  output=p/(stage+'-review.dxf')
  if output.exists():
   corrected=read(p/(stage+'-overlay.json'))
   control=decompose(output,vs)
   for j,r in refs.items():check(not any(v[1] for v in compare(r,control[j],vs[j]['mode']).values()),'unverified overlay')
  else:
   corrected=propose(doc,vs,refs,output)
   (p/(stage+'-overlay.json')).write_text(json.dumps(corrected,indent=1),'utf8')
  dimensions(model,draw,ezdxf.readfile(output))
 return dict(orthographic=len(refs),axes=sum(len(drawn[i][0])+len(drawn[i][1]) for i in refs),
      hidden=sum(len(drawn[i][1]) for i in refs),dimensions=count,
      step_volume=vol,volume=model['volume'],native_dxf_residual=residual,ink=plot,oblique=axon,
      corrections=len(corrected),corrected_length=sum(t['mm'] for t in corrected))
def negatives(p,job):
 model=read(p/'after-part.json');before=read(p/'before-part.json');draw=read(p/'after-drawing.json')
 sheet=ezdxf.readfile(p/'after.dxf')
 views=draw['views'];body,_=load(p/'after.step');reference=project(body,views[0])
 tests={}
 def block(name,fn):
  try:fn()
  except ValueError as e:tests[name]=str(e);return
  raise AssertionError(name)
 d=copy.deepcopy(model);d['config']='Unknown'
 block('configuration',lambda:model_pair(before,d,job))
 d=copy.deepcopy(model);d['dims'][0]['si']+=.0003
 block('driver',lambda:model_pair(before,d,job))
 d=copy.deepcopy(draw);next(r for v in d['views'] for r in v['dims'])['hard']=True
 block('override',lambda:dimensions(model,d,sheet))
 d=copy.deepcopy(draw);next(r for v in d['views'] for r in v['dims'])['text']=['1234']
 block('stale_display',lambda:dimensions(model,d,sheet))
 old=sheet.units;sheet.units=4 if old==1 else 1
 block('unit',lambda:dimensions(model,draw,sheet));sheet.units=old
 def check_front():
  cmp=compare(reference,decompose(sheet,views)[0],views[0]['mode'])
  check(not any(d[1] for d in cmp.values()),'projection gaps')
 check_front()
 # Remove a complete projected primitive, replace with an offset copy. Count stays constant.
 m=sheet.modelspace()
 lo,hi=np.array(views[0]['outline']).reshape(2,2)*1000
 f=25.4 if old==1 else 1
 target=None
 for e in m:
  if e.dxf.layer!='0':continue
  if e.dxftype()=='CIRCLE':q=np.asarray(e.dxf.center)[:2]*f
  elif e.dxftype()=='LINE':q=np.asarray(e.dxf.start)[:2]*f
  else:continue
  if np.all(q>lo)&np.all(q<hi):target=e;break
 check(target is not None,'no front object')
 m.unlink_entity(target);block('loss',check_front)
 extra=target.copy();extra.translate(.36/f,.29/f,0);m.add_entity(extra)
 block('same_count',check_front)
 m.delete_entity(extra);m.add_entity(target)
 sheet.layers.get('0').dxf.plot=0;block('plot_off',check_front)
 return tests
def process(task):
 root,job,allow_patch=task
 p=root/job['id']
 try:
  b=read(p/'before-part.json');a=read(p/'after-part.json')
  targets=model_pair(b,a,job)
  check(targets==read(p/'resolved.json') or all(same(t,read(p/'resolved.json')[k],1e-10) for k,t in targets.items()),'manifest')
  result={'id':job['id'],'editable':sum(d['candidate'] for d in a['dims']),
       'features':sum(f['kind'] in ['ProfileFeature','ICE','Extrusion','CirPattern'] for f in a['tree']),
       'sketches':[f['constraint'] for f in a['tree'] if f['constraint']],
       'edits':targets,'before':stage_files(p,'before',allow_patch),'after':stage_files(p,'after',allow_patch),
       'negatives':negatives(p,job)}
  (p/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),'utf8')
  print(job['id'],'OK',result['after']['ink'],result['after']['corrections'],flush=True)
 except Exception as e:
  import traceback
  print(job['id'],'FAIL',type(e).__name__,str(e)[:240],flush=True)
  (p/'audit-failure.txt').write_text(traceback.format_exc(),'utf8')
  return False
 return True
if __name__=='__main__':
 root=Path(sys.argv[1]);jobs=read(Path(sys.argv[2]))
 drawing_jobs=[j for j in jobs if j['drawing']]
 check(bool(drawing_jobs),'No drawing to review')
 for j in drawing_jobs:
  check(re.fullmatch('[A-Za-z0-9_-]+',j['id']),'invalid ID')
  check((root/j['id']/'after.pdf').exists(),'Missing artifact '+j['id'])
  check(not (root/j['id']/'audit.json').exists(),'New review directory required')
 selected=[(root,j,'--repair-dxf' in sys.argv) for j in drawing_jobs]
 with ProcessPoolExecutor(3) as pool:ok=list(pool.map(process,selected))
 if not all(ok):raise SystemExit(1)
