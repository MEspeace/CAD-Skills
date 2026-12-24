"""Compute visible-axis interval repairs; verify both native sketch and reopened DXF."""
from silhouette import *
from restore import proposals
import os
from concurrent.futures import ProcessPoolExecutor
LAYER='SW152-CHECK'
def write(f,d):
 with f.open('x',encoding='utf8') as h:json.dump(d,h,indent=1,ensure_ascii=False,allow_nan=False)
def candidate(args,renew=False):
 root,j=args
 folder=root/j['name']
 before=read(folder/'before.json')
 views=before['views']
 doc=ezdxf.readfile(folder/'before.dxf')
 check((LAYER not in doc.layers or renew) and not any(e.dxf.layer==LAYER for e in doc.modelspace()),'already has native repair layer')
 check(all(not v['segments'] for v in views),'existing repairs')
 solid,_=load(folder/'source.step')
 groups=decompose(doc,views)
 edits=[]
 refs={}
 for i,v in enumerate(views):
  if not orthogonal(v):continue
  exp=project(solid,v)
  refs[i]=exp
  for p,q in proposals(exp[0],groups[i][0]):
   edits.append(dict(view=i,start=p,end=q,mm=math.dist(p,q),frame=v['transform'],config=v['configuration']))
 check(refs,'no supported views')
 unit=25.4 if doc.units==1 else 1.
 for g in edits:
  doc.modelspace().add_line(np.array(g['start'])/unit,np.array(g['end'])/unit,dxfattribs={'layer':'0','linetype':'Continuous'})
 trial=decompose(doc,views)
 for i,exp in refs.items():
  check(all(v[1]==0 for v in compare(exp,trial[i],views[i]['mode']).values()),'residual geometry outside repair scope')
 print(j['name'],'candidate',len(edits),flush=True)
 return dict(**j,gaps=edits)
def verify(args):
 root,base,j=args
 out=root/j['name'];orig=base/j['name']
 before=read(orig/'before.json')
 r=read(out/'after.json')
 for stage in ['before','patched','after']:
  stage_data=read(out/(stage+'.json'));check(before['unit']==stage_data['unit'],'unit')
  check(len(before['views'])==len(stage_data['views']),'view count')
  for a,b in zip(before['views'],stage_data['views']):
   check(a['dims']==b['dims'] and a['configuration']==b['configuration'] and a['mode']==b['mode'],'dimensions or configuration changed')
   check(np.allclose(a['transform'],b['transform'],rtol=0,atol=1e-9),'frame changed')
 views=r['views'];d=ezdxf.readfile(out/'after.dxf')
 check(d.units==(1 if r['unit']==3 else 4),'export unit')
 unit=25.4 if d.units==1 else 1.
 layer=d.layers.get(LAYER)
 check(not(layer.is_off() or layer.is_frozen()) and layer.dxf.plot,'suppressed repair layer')
 added=[e for e in d.modelspace() if e.dxf.layer==LAYER]
 check(len(added)==len(j['gaps'])==sum(len(v['segments']) for v in views),'segments missing on reopen')
 expected=np.array([[t['start'],t['end']] for t in j['gaps']])
 def match(pairs):
  taken=set();errors=[]
  for a in pairs:
   err=np.max(abs(expected-a),axis=(1,2))
   k=int(np.argmin(err));check(k not in taken and err[k]<.00001,'duplicate or displaced patch');taken.add(k);errors.append(err[k])
  check(len(taken)==len(expected),'partial patch')
  return float(max(errors))
 native=match([np.array([s['start'][:2],s['end'][:2]])*1000 for v in views for s in v['segments']])
 coords=match([np.array([e.dxf.start,e.dxf.end])[:,:2]*unit for e in added])
 raw=decompose(d,views)
 for e in added:
  check(e.dxftype()=='LINE' and not e.dxf.invisible and e.dxf.linetype.upper() in ('CONTINUOUS','BYLAYER'),'line style')
  e.dxf.layer='0';e.dxf.linetype='Continuous'
 current=decompose(d,views)
 solid,_=load(out/'source.step');missing=[];second=[];counts=[]
 for i,v in enumerate(views):
  if not orthogonal(v):continue
  reference=project(solid,v,.0002)
  missing.append(compare(reference,raw[i],v['mode'])['missing'][0])
  check(all(a[1]==0 for a in compare(reference,current[i],v['mode']).values()),'remaining error '+str(i))
  second.extend(proposals(reference[0],current[i][0]));counts.append(sum(map(len,current[i])))
 check(not second,'not idempotent')
 a=dict(id=j['name'],orthographic_views=len(counts),entity_counts=counts,changes=len(added),native_error_mm=native,dxf_error_mm=coords,previous_gap_mm=sum(missing),second_pass=0,patched_length_mm=sum(x['mm'] for x in j['gaps']))
 write(out/'audit.json',a)
 print(j['name'],'checked',len(added),flush=True)
 return a
def main():
 mode,root,jobs=sys.argv[1:4];root=Path(root).resolve();file=Path(jobs).resolve()
 with ProcessPoolExecutor(3) as pool:
  if mode=='plan':
   result=list(pool.map(candidate,[(root,j) for j in read(file)]))
   out=Path(sys.argv[4]).resolve()
   for j in result:
    j['file']=os.path.relpath(file.parent/j['file'],out.parent)
    check(j['gaps'],'clean drawing; omit from patch batch')
   write(out,result)
  elif mode=='check':
   base=Path(sys.argv[4]).resolve()
   result=list(pool.map(verify,[(root,base,j) for j in read(file)]))
   write(root/'results.json',result)
  else:raise ValueError('plan or check')
if __name__=='__main__':main()
