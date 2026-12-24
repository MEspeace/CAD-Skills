"""Validate live revisions, readback coverage and controlled rejection trials without SOLIDWORKS."""
from live import *
from collections import Counter
from shapely.affinity import translate
import copy
def adjudicate(folder,negative=False):
 event=read(folder/'event.json');plan=read(folder/'plan.json');start=read(folder/'views.json');after=read(folder/'reopened.json')
 check(sha(folder/'source.step')==plan['source'],'different source')
 for a,b in zip(start['views'],after['views'],strict=True):
  check(all(a[x]==b[x] for x in ['view','configuration','dims','scale','mode']),'view or override')
  check(np.allclose(a['transform'],b['transform'],rtol=0,atol=1.e-8),'changed transform')
 ref=source(folder,after['views'][0]);targets=[ref[q['ref']] for q in plan['paths']]
 native=[sh.LineString(o['points']) for o in read(folder/'native.json')]
 original,_=baseline(folder,start['views']);raw,points,kinds=gather(folder,after['views'])
 missing=decompose(folder/'missing.dxf',start['views'])[0][0]
 lost=[gaps([x],missing)[0] for x in targets]
 check(all(x>.001 for x in lost),'fixture ineffective')
 errors=check_target(native,targets);exported=check_target(points,targets)
 iso=compare(original[1],raw[1],2);change=compare(original[0],[raw[0][0]+points,[]],2)
 check(not any(t[1] for t in iso.values()),'isometric view drift')
 check(not any(t[1] for t in change.values()),'outside-target change')
 paper=ink(folder/'after.pdf',[np.array(p.coords) for p in targets],508,2)
 check(not paper['missed_paths'],'PDF gap')
 total=compare([ref,[]],[raw[0][0]+points,[]],2)
 check(event['saves']>0 and event['rebuilt']>0,'no COM event')
 scales=event.get('scales',[event['requested']]*3)
 check(abs(event['volume']/event['baseline']-np.prod(scales))<.00005,'unexpected model change')
 data=dict(line=kinds.count('LINE'),spline=kinds.count('SPLINE'),native=max(errors),exported=max(exported),ink=paper['samples'],
  flagged_source=total['missing'][1],flagged_export=total['extra'][1],volume=event['volume'],factor=scales,saved=event['saves'],rebuilt=event['rebuilt'],
  missing_testing=len(targets),moved=sum(q.get('moved_mm',0)>.00001 for q in plan['paths']),maximum_shift=max(q.get('moved_mm',0) for q in plan['paths']))
 if negative:
  records=[]
  def reject(tag,op):
   try:op()
   except (ValueError,IndexError) as ex:
    records.append(dict(tag=tag,message=str(ex)));return
   raise AssertionError('escaped fault '+tag)
  reject('omit',lambda:check_target(points[1:],targets))
  reject('added',lambda:check_target(points+points[:1],targets))
  reject('substitute',lambda:check_target(points[1:]+points[1:2],targets))
  reject('shift',lambda:check_target([translate(points[0],.05,.05)]+points[1:],targets))
  reject('wrong scale',lambda:relink(plan['paths'],1.17,start['views'][0]['transform'],plan))
  wrong=copy.deepcopy(plan['paths']);wrong[0]['owner']='unrelated.SLDPRT'
  reject('wrong component',lambda:relink(wrong,plan['factor'],start['views'][0]['transform'],plan))
  reject('stale view',lambda:relink(plan['paths'],plan['factor'],np.r_[-1.,start['views'][0]['transform'][1:]],plan))
  if data['spline']:
   i=next(i for i,q in enumerate(plan['paths']) if q['kind']=='spline')
   damaged=list(native);p=np.array(native[i].coords)
   a=len(p)//2;normal=np.diff(p[a-1:a+1],axis=0)[0];normal/=np.linalg.norm(normal)
   p[a]+=.1*np.array([-normal[1],normal[0]])
   damaged[i]=sh.LineString(p)
   reject('spline mid-point',lambda:check_target(damaged,targets))
  data['blocked']=records
 return data

def check_case(base):
 history=read(base/'trace.json')
 check(history['skippedDuplicate'],'duplicate')
 exports=[adjudicate(base/('r'+str(i)),True) for i in range(history['revisions'])]
 check(len(exports)>=2 and exports[1]['moved']>0,'unmoved')
 return dict(revisions=exports,saved=history['saved'],rebuilt=history['rebuild'],skipped=history['skippedDuplicate'])

def relocated(root,current):
 event=read(root/'r1/event.json');plan=read(root/'r1/plan.json');model=read(current/'state.json')
 check(model['finalStatus']==model['finalWarning']==0 and model['local'],'relocation')
 check(abs(event['volume']/model['volume']-1)<.00001,'reopened wrong model')
 m=[sh.LineString(o['points']) for o in read(current/'native.json')]
 p=[sh.LineString(o['points']) for o in read(root/'r1/native.json')]
 err=check_target(m,p)
 check(max(err)<.00001,'reopened target moved')
 check(model['hidden']==len(p),'hidden cnt')
 return model

def main():
 root=Path(__file__).resolve().parents[1]
 for line in (root/'SHA256SUMS.txt').read_text('utf8').splitlines():
  expected,name=line.split('  ',1);f=(root/name).resolve()
  check(f.is_relative_to(root) and sha(f)==expected,'checksum '+name)
 summary=read(root/'summary.json')
 for k,v in summary['cases'].items():
  base=root/'evidence'/k
  result=check_case(base)
  check(result==v['results'],'discrepancy '+k)
  relocated(base,root/'current'/k)
  print('PASS',k,flush=True)
 if 'listener' in summary:
  check(check_case(root/'monitor')==summary['listener'],'monitor')
  print('PASS listener')
if __name__=='__main__':main()
