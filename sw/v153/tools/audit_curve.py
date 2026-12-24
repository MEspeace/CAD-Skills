from precision import *
from native_gap import write
def check_views(old,new):
 check(old['unit']==new['unit'] and len(old['views'])==len(new['views']),'views')
 for a,b in zip(old['views'],new['views']):
  check(all(a[t]==b[t] for t in ['configuration','view','mode','dims','scale']),'view metadata')
  check(np.max(abs(np.subtract(a['transform'],b['transform'])))<1.e-9,'moved view')
def audit(root,b,plan):
 views,v,ref=model(root)
 direct=read(b/'drawing.json')
 check_views(read(root/'drawing.json'),direct)
 rows=read(plan)['curves']
 native=read(b/'original_edges.json')
 actual=pairs([sh.LineString(t['points']) for t in native],ref)
 print('native reference',actual['count'],actual['max'],flush=True)
 check(not actual['miss'] and actual['max']<.001,'native truth')
 patch=[sh.LineString(p) for p in read(b/'restored.json')]
 check(len(patch)==sum(r['repair'] for r in rows),'repair count')
 fixed=pairs(patch,ref)
 print('native replacements',fixed['count'],fixed['max'],flush=True)
 check(not fixed['miss'] and set(fixed['indices'])=={r['index'] for r in rows if r['repair']},'correspondence')
 check(fixed['max']<.001,'repaired native spline error')
 source=ezdxf.readfile(root/'drawing.dxf');after=ezdxf.readfile(b/'drawing.dxf')
 check(source.units==after.units==4,'units')
 layer=after.layers.get('SW153-PROFILE')
 check(not layer.is_off() and not layer.is_frozen() and layer.dxf.plot,'hidden repairs')
 change=[];types=Counter()
 for e in after.modelspace():
  if e.dxf.layer!='SW153-PROFILE':continue
  check(not e.dxf.invisible,'invisible')
  types[e.dxftype()]+=1
  e.dxf.layer='0';e.dxf.linetype='Continuous'
  if e.dxftype()=='SPLINE':change.append(sh.LineString(np.asarray(list(e.flattening(.00008)))[:,:2]))
 print('re-exported',types,flush=True)
 check(len(change)==len(patch),'DXF spline count')
 fixed_dxf=pairs(change,ref)
 print('DXF change',fixed_dxf['count'],fixed_dxf['max'],flush=True)
 check(not fixed_dxf['miss'] and fixed_dxf['max']<.001,'repaired DXF error')
 prior=decompose(source,views)
 present=decompose(after,direct['views'])
 check(len(prior)==len(present)==2 and len(prior[0][0])==len(present[0][0]),'duplicate or omitted')
 iso=compare(prior[1],present[1],views[1]['mode'])
 check(all(r[1]==0 for r in iso.values()),'ISO geometry')
 compare_ref=compare([ref,[]],present[0],2)
 print('front',compare_ref,flush=True)
 check(all(r[1]==0 for r in compare_ref.values()),'unresolved projected errors')
 plot=ink(b/'drawing.pdf',[np.asarray(p.coords) for p in ref])
 check(plot['missed_paths']==0,'print gaps')
 result=dict(native_before=actual['max'],native_count=actual['count'],fixed=fixed['count'],native_after=fixed['max'],dxf_after=fixed_dxf['max'],front=compare_ref,iso=iso,ink=plot,original_dxf_max=max(r['previous'] for r in rows))
 print(result,flush=True)
 write(b/'verified.json',result)
if __name__=='__main__':audit(*map(Path,sys.argv[1:]))
