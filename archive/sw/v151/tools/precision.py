"""Generate a separate review DXF with model-driven oblique visible curves.
No writes to the source DXF, SLDDRW or SLDPRT. The comparison uses
an independently sampled pass, but shares the Open Cascade HLR kernel.
"""
from verify import *
from prepare import save
def flattened(curves):
 # Resolve coincident fragments while retaining each visible locus.
 g=sh.line_merge(sh.union_all(curves,grid_size=1e-7))
 return [s for s in sh.get_parts(g) if s.geom_type=='LineString' and s.length>1e-7]
def validate(folder,stage):
 result=read(folder/'audit.json')[stage]
 source=folder/(stage+('-review.dxf' if result['corrections'] else '.dxf'))
 drawing=read(folder/(stage+'-drawing.json'));model=read(folder/(stage+'-part.json'))
 views=drawing['views']
 body,volume=load(folder/(stage+'.step'))
 doc=ezdxf.readfile(source);f=25.4 if doc.units==1 else 1
 original=sha(source)
 visible=[[]for v in views]
 paths=decompose(doc,views,visible)
 changes=[];oracles={}
 for i,view in enumerate(views):
  if orthogonal(view):continue
  check(view['mode']==2 and not view['dims'] and not paths[i][1],'oblique restriction')
  reference=project(body,view)
  oracles[i]=reference
  diff=compare(reference,paths[i],view['mode'])
  if not any(x[1] for x in diff.values()):continue
  newgeometry=flattened(project(body,view,.00012)[0])
  check(not any(v[1] for v in compare(reference,[newgeometry,[]],2).values()),'occlusion conflicts')
  # Never substitute paper-space positions from a second drawing.
  for entity in visible[i]:doc.modelspace().delete_entity(entity)
  for g in newgeometry:
   p=np.array(g.coords)/f
   attrs={'layer':'0','linetype':'Continuous'}
   if len(p)==2:doc.modelspace().add_line(*p,dxfattribs=attrs)
   else:doc.modelspace().add_lwpolyline(p,dxfattribs=attrs)
  changes.append(dict(view=view['view'],prior_count=len(visible[i]),redrawn=len(newgeometry)))
 output=folder/(stage+'-precision.dxf')
 if changes and not output.exists():doc.saveas(output)
 final=output if changes else source
 doc=ezdxf.readfile(final);dimensions(model,drawing,doc)
 after=decompose(doc,views)
 for i,view in enumerate(views):
  ref=oracles[i] if i in oracles else project(body,view)
  cmp=compare(ref,after[i],view['mode'])
  check(not any(q[1] for q in cmp.values()),'unverified '+str(cmp))
 check(sha(source)==original,'source changed')
 return dict(whats_changed=changes,source=source.name,delivery=final.name,sha256=sha(final),physical_mm=.01,views=len(views),
             contours=sum(len(v[0])+len(v[1]) for v in after),errors=0)
def step(task):
 folder,stage=task
 try:
  out=folder/(stage+'-precision.json')
  if out.exists():return True
  record=validate(folder,stage)
  save(out,record)
  print(folder.name,stage,'OK',record['contours'],flush=True)
  return True
 except Exception as e:
  print(folder.name,stage,'FAIL',str(e)[:140],flush=True);return False
if __name__=='__main__':
 jobs=[(f.parent,s) for f in sorted(Path(sys.argv[1]).glob('*/audit.json')) for s in ('after','before')]
 if len(sys.argv)>2:jobs=[q for q in jobs if q[0].name in sys.argv[2:]]
 with ProcessPoolExecutor(3) as pool:ok=list(pool.map(step,jobs))
 if not all(ok):raise SystemExit(1)
