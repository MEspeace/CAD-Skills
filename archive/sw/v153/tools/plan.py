from precision import *
from native_gap import write
def plan(folder,out):
 views,v,ref=model(folder);d=ezdxf.readfile(folder/'drawing.dxf');ent=[[] for _ in views]
 raw=decompose(d,views,ent)[0];check(not raw[1],'hidden edge set')
 curves=[p for p,e in zip(raw[0],ent[0]) if e.dxftype()=='SPLINE']
 a=pairs(curves,ref)
 check(not a['miss'] and a['count']==len(curves) and a['max']<.03,'unmatched or excessive deviation')
 lines=[]
 for idx,error in zip(a['indices'],a['errors']):
  q=ref[idx];t=np.asarray([sh.line_interpolate_point(q,d,normalized=True).coords[0] for d in np.linspace(0,1,33)])
  lines.append(dict(index=idx,previous=error,paper=t.tolist(),repair=error>.01))
 check(sum(r['repair'] for r in lines)>0,'no adverse splines')
 write(out,dict(id=folder.name,view=v['view'],frame=v['transform'],files={p.name:sha(p) for p in folder.glob('*.SLD*')},curves=lines))
if __name__=='__main__':plan(Path(sys.argv[1]),Path(sys.argv[2]))
