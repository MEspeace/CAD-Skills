"""Refit only uniquely corresponding exported SPLINE entities to STEP projection.
Native geometry is never edited. Original DXF and all entity handles remain available.
"""
from native_gap import *
from ezdxf.math import global_bspline_interpolation

def run(folder):
 d=ezdxf.readfile(folder/'drawing.dxf');unit=25.4 if d.units==1 else 1.
 data=read(folder/'drawing.json');views=data['views'];v=views[0]
 check(orthogonal(v) and v['mode']==2,'expected visible-only orthographic front')
 entities=[[] for _ in views];g=decompose(d,views,entities)[0];check(not g[1],'unexpected hidden entities')
 r=STEPControl_Reader();check(r.ReadFile(str(folder/'assembly.step'))==IFSelect_RetDone and r.TransferRoots()>0,'assembly STEP')
 body=r.OneShape();ref=project(body,v,.0001)[0]
 current=compare([ref,[]],g,v['mode'])
 edits=[];matched=set()
 for e,path in zip(entities[0],g[0]):
  if not gaps([path],ref)[1]:continue
  check(e.dxftype()=='SPLINE' and not e.closed,'unsupported mismatch')
  pa=np.array([path.coords[0],path.coords[-1]])
  choices=[]
  for k,q in enumerate(ref):
   a=np.array([q.coords[0],q.coords[-1]])
   for sign in [1,-1]:
    if np.max(np.abs(a[::sign]-pa))<.000001:choices.append((k,sign))
  check(len(choices)==1,'multiple or missing supports')
  k,sign=choices[0];check(k not in matched,'duplicate spline');matched.add(k)
  line=ref[k]
  before=sh.hausdorff_distance(line,path,densify=.5);check(before<.03,'large difference')
  curve=global_bspline_interpolation([(*p,0.) for p in np.array(line.coords)[::sign]/unit],degree=3,method='chord')
  e.apply_construction_tool(curve)
  edits.append(dict(handle=e.dxf.handle,previous_max_mm=float(before),index=k))
 check(edits,'no eligible spline')
 path=folder/'verified.dxf';check(not path.exists(),'destination exists')
 d.saveas(path)
 out=ezdxf.readfile(path);final=decompose(out,views)[0]
 check(len(g[0])==len(final[0]),'entity count')
 high=project(body,v,.00004)[0];result=compare([high,[]],final,v['mode'])
 check(all(z[1]==0 for z in result.values()),'residual differences '+str(result))
 for change in edits:
  e=out.entitydb.get(change['handle']);check(e.dxftype()=='SPLINE' and e.dxf.layer=='0','changed entity class')
  curve=sh.LineString(np.array(list(e.flattening(.00005/unit)))[:,:2]*unit)
  refline=ref[change['index']]
  err=sh.hausdorff_distance(curve,refline,densify=.5)
  check(err<=.001,'curve refit residual')
  change['new_max_mm']=float(err)
 summary=dict(before=current,after=result,changed=len(edits),maximum_before_mm=max(e['previous_max_mm'] for e in edits),maximum_after_mm=max(e['new_max_mm'] for e in edits))
 print(summary,flush=True)
 write(folder/'verified.json',dict(**summary,edits=edits))

if __name__=='__main__':run(Path(sys.argv[1]))
