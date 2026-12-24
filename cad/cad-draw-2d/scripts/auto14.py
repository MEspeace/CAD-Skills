"""Auto selection is a review proposal. Never reroute a specified path."""
from derive14 import load, choose, cut, projection, np
from pathlib import Path
from native14 import digest

def serial(v):
    if isinstance(v,np.ndarray):return v.round(8).tolist()
    if isinstance(v,np.generic):return v.item()
    raise TypeError(type(v).__name__)

def derive(file,kind,explicit=None,tries=6):
    shape,solids=load(file)
    base=dict(stem=Path(file).stem,source_sha256=digest(Path(file)),kind=kind,solids=len(solids))
    if kind=='assembly':
        from derive14 import unit
        return dict(**base,proj=projection(shape,unit([1,-1,.76]),unit([1,1,0])))
    if len(solids)!=1:raise ValueError('part requires a single solid')
    attempts=[]
    for i in range(1 if explicit else tries):
        plan=explicit or choose(solids[0],kind,i)
        if plan['kind']!=kind:raise ValueError('different cut type')
        try:
            rings,behind,info=cut(solids[0],plan)
            u,v,z=np.array(plan['axes'])
            return dict(**base,plan=plan,rings=rings,behind=behind,info=info,proj=projection(solids[0],z,u),rejected=attempts)
        except (ValueError,RuntimeError) as e:
            attempts.append(dict(path=plan['path'],error=str(e)))
            if explicit:raise
    raise ValueError('REVIEW: no verified route '+str(attempts))
