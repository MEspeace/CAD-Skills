"""Fault injection on visible lines extracted from the saved CAD drawing.
Changes are made to the geometry in memory only. Native drawings are never edited.
"""
from native_gap import *

def test(root,j):
 p=root/j['name']
 d=ezdxf.readfile(p/'after.dxf')
 views=read(p/'after.json')['views'];solid,_=load(p/'source.step')
 for e in d.modelspace():
  if e.dxf.layer==LAYER:e.dxf.layer='0';e.dxf.linetype='Continuous'
 groups=decompose(d,views)
 cases=[]
 for i in sorted(set(t['view'] for t in j['gaps'])):
  actual,hidden=groups[i];ref=project(solid,views[i])[0]
  candidates=[(k,g) for k,g in enumerate(actual) if len(g.coords)==2 and g.length>4 and min(np.ptp(g.coords,axis=0))<1e-6]
  for k,line in sorted(candidates,key=lambda kv:-kv[1].length):
   other=actual[:k]+actual[k+1:]
   a,b=np.array(line.coords);mid=(a+b)/2;u=(b-a)/line.length
   normal=np.array([-u[1],u[0]])*.24
   def gap(w):
    return other+[sh.LineString((a,mid-u*w/2)),sh.LineString((mid+u*w/2,b))]
   def err(x):
    return gaps(ref,x)[1],gaps(x,ref)[1]
   extra=sh.LineString([mid+normal-u,mid+normal+u])
   if not proposals(ref,gap(.2)) or not err(other)[0] or not err(actual+[extra])[1]:continue
   for name,paths,expected in [('clean',actual,(False,False,0)),('small_gap',gap(.2),(True,False,1)),('large_gap',gap(2.),(True,False,0)),('removed',other,(True,False,0)),('spurious',actual+[extra],(False,True,0)),('displaced',other+[extra],(True,True,0))]:
    miss,plus=err(paths);edits=proposals(ref,paths)
    got=(miss>0,plus>0,len(edits));check(got==expected,str((i,name,expected,got)))
    if edits:
     check(abs(math.dist(*edits[0])-.2)<1e-6 and err(paths+[sh.LineString(edits[0])])==(0,0),'incorrect recovery')
    cases.append(dict(view=i,type=name,missing=miss,extra=plus,repairs=len(edits),line=list(line.coords)))
   break
  else:raise ValueError('no unambiguous test edge')
 print(j['name'],len(cases),'checks',flush=True)
 return dict(name=j['name'],cases=cases)

if __name__=='__main__':
 root=Path(sys.argv[1]);manifest=Path(sys.argv[2])
 results=[test(root,j) for j in read(manifest) if j['name'] in sys.argv[4:]]
 check(results,'empty challenge set');write(Path(sys.argv[3]),results)
