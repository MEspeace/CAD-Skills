"""Check the saved configuration states independently of SOLIDWORKS.
Run this after Native.exe variant, update, or assemble. Input files are read-only.
"""
import itertools
from silhouette import *
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

def metric(s):
 m=GProp_GProps();BRepGProp.VolumeProperties_s(s,m,1.e-9)
 return m.Mass(),np.array(m.CentreOfMass().Coord())

def close(a,b,k,eps=1e-10):
 check(math.isfinite(a) and math.isfinite(b) and abs(a-b)<=eps,k+f' {a} != {b}')

def verify_variant(job,folder,update=False):
 original=job['original'];variant=job['variant'];factor=25.4 if job['unit']=='in' else 1.
 model=folder/Path(job['file']).name
 check(model.is_file() and sha(model)!=job['hash'],'missing part')
 def state(tag):return read(folder/(tag+'.json'))
 def dim(s):return {d['key']:d for d in s['dims']}
 summary=[]
 for conf,suffix in [(original,'A'),(variant,'B')]:
  base=state('source'+suffix if update else 'source')
  start=dim(base);seen=[];maximum=0.
  if not update:check(base['configs']==[original] and base['eqs']==[],'seed part')
  for test in (['source'] if update else ['seed','reopen'])+['updated','result']:
   s=state(test+suffix)
   applied=test in ['updated','result']
   check(s['conf']==conf and sorted(s['configs'])==sorted([original,variant]),'configuration mismatch')
   d=dim(s);check(set(d)==set(start) and len(d)==len(s['dims']),'changed dimension set')
   for k,v in start.items():
    target=v['value']
    if k==job['length'] and suffix=='B' and (not update or applied):target=job['changed']*factor/1000
    if k==job['driven']:target=job['final' if applied else 'initial']*factor/1000
    maximum=max(maximum,abs(d[k]['value']-target)*1000)
    # Two successive 8-decimal inch evaluations may add about 0.38 nm.
    close(d[k]['value'],target,k,5e-10 if factor==25.4 else 1e-10)
    check(d[k]['owner']==v['owner'] and d[k]['type']==v['type'],'dimension owner')
   check(d[job['driven']]['driven']==1 and d[job['length']]['driven']==2,'controller mismatch')
   eqs=sorted(s['eqs'],key=lambda e:e['global'])
   check(len(eqs)==2 and eqs[1]['global'] and not eqs[0]['global'] and all(i['option']==2 for i in eqs),'equations')
   val=job['final' if applied else 'initial']
   close(eqs[1]['value']*factor,val*factor/job['multiplier'],'controller display',.000003)
   close(eqs[0]['value']*factor,val*factor,'display',.000003)
   seen.append(s['volume'])
  if not update:close(seen[0],seen[1],'first reopen',1e-5)
  close(seen[-1],seen[-2],'final reopen',1e-5)
  check(abs(seen[-1]-seen[0])>.001,'no material change')
  shape,vol=load(folder/(suffix+'.step'))
  rel=abs(vol/s['volume']-1);check(rel<.0002,'STEP volume '+str(rel))
  summary.append(dict(configuration=conf,max_deviation_mm=maximum,direct_mm=d[job['length']]['value']*1000,driven_mm=d[job['driven']]['value']*1000,dimensions=len(d),native_volume_mm3=s['volume'],step_volume_mm3=vol,relative=rel))
 return dict(name=job['name'],states=summary)

def verify_assembly(job,folder,manifest):
 name=job['name'];members=job['members'];n=len(members)
 data=[read(folder/(f+'.json')) for f in ['built','reopened','regen','saved']]
 expected=[]
 def occurrences(record):
  return sorted([(e['source'],e['configuration'],e['id'],e['faces'],e['fixedPlacement'],tuple(e['transform'])) for e in record['members']])
 base=occurrences(data[0])
 for z in data:
  check(len(z['members'])==n and z['rebuild']==0 and z['unit']==(3 if job['inch'] else 0),'state')
  check(occurrences(z)==base,'changed occurrence or configuration')
  close(z['volume'],data[0]['volume'],'native assembly volume change',1e-4)
 for member in members:
  f=manifest.parent/member['file']
  check(sha(f)==member['hash']==sha(folder/f.name),'child revision changed')
  suffix=next(x for x in ['A','B'] if read(f.parent/('result'+x+'.json'))['conf']==member['configuration'])
  body,vol=load(f.parent/(suffix+'.step'))
  _,centroid=metric(body);centre=centroid @ np.array(member['rotation']).reshape(3,3)+member['xyz']
  expected.append((vol,centre))
 r=STEPControl_Reader();check(r.ReadFile(str(folder/'assembly.step'))==IFSelect_RetDone and r.TransferRoots()>0,'assembly STEP')
 shape=r.OneShape();it=TopExp_Explorer(shape,TopAbs_SOLID)
 parts=[];total=0
 while it.More():
  child=it.Current();it.Next();parts.append(child);check(BRepCheck_Analyzer(child).IsValid(),'invalid assembly member')
  vol,centre=metric(child);total+=vol
  match=[i for i,(v,c) in enumerate(expected) if abs(v/vol-1)<1e-6 and np.linalg.norm(c-centre)<.0001]
  check(len(match)==1,'wrong centroid or component volume '+str((vol,centre,expected)))
  expected.pop(match[0])
 check(not expected and len(parts)==n,'missing bodies')
 check(abs(total/data[-1]['volume']-1)<.0002,'assembly volume')
 overlaps=[]
 for a,b in itertools.combinations(parts,2):
  inter=BRepAlgoAPI_Common(a,b);check(inter.IsDone(),'boolean failed')
  mass,_=metric(inter.Shape());check(abs(mass)<.00001,'volumetric intersection');overlaps.append(mass)
 doc=read(folder/'drawing.json');views=doc['views'];d=ezdxf.readfile(folder/'drawing.dxf')
 check(len(views)==2 and d.units==(1 if job['inch'] else 4),'assembly sheet unit')
 groups=decompose(d,views)
 check(all(len(v[0])>0 for v in groups),'empty assembly view')
 result=compare(project(shape,views[0]),groups[0],views[0]['mode'])
 fitted=None
 if any(m[1] for m in result.values()):
  from fit import run
  run(folder);fitted=read(folder/"verified.json")
  check(not any(m[1] for m in fitted["after"].values()),"unresolved geometry after refit")
 return dict(name=name,corrected_dxf=("verified.dxf" if fitted else None),member_count=n,volume_mm3=total,intersections_mm3=overlaps,visible_entities=[len(g[0]) for g in groups],front_check=result)

if __name__=='__main__':
 mode,manifest,root=sys.argv[1:4];root=Path(root);manifest=Path(manifest)
 check(mode in ['variant','update','assemble'],'unknown mode')
 rows=[]
 for job in read(manifest):
  folder=root/job['name']
  if len(sys.argv)>4 and job['name'] not in sys.argv[4:]:continue
  result=verify_assembly(job,folder,manifest) if mode=='assemble' else verify_variant(job,folder,mode=='update')
  print(job['name'],result,flush=True);rows.append(result)
 check(rows,'empty batch')
 with (root/'audit.json').open('x',encoding='utf8') as f:json.dump(rows,f,indent=1,ensure_ascii=False,allow_nan=False)
