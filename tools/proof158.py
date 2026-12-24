"""Controlled negative checks. Only writes to a fresh fault directory."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json,sys,copy
import ezdxf,numpy as np
from audit158 import context,check_ink,check_window
from native14 import backend,read
from audit156 import poly


def physical(step,src,parent,out,dll,kind):
    out.mkdir(exist_ok=False,parents=True)
    d=read(parent/'focus.json')
    ctx=context(step,src)
    page=parent/'2'
    doc=ezdxf.readfile(page/'draft.dxf');m=doc.modelspace()
    # Remove a real cut wall, or superimpose a duplicate of that same wall.
    edges=[e for e in m if e.dxf.layer=='V02-CUT']
    edge=max(edges,key=lambda e:np.linalg.norm(np.diff(poly(e),axis=0),axis=1).sum())
    if kind=='missing':m.delete_entity(edge)
    elif kind=='duplicate':m.add_entity(edge.copy())
    else:raise ValueError(kind)
    doc.saveas(out/'fault.dxf')
    backend(out/'fault.dxf',out/'native',read(page/'proof.json')['native'],dll,plot=False)
    damaged=ezdxf.readfile(out/'native/readback.dxf')
    n=sum(e.dxf.layer=='V02-CUT' for e in damaged.modelspace())
    if n!=len(edges)+(-1 if kind=='missing' else 1):raise AssertionError('FAULT_NOT_PRESENT')
    try:check_ink(ctx,d,damaged,2)
    except ValueError as ex:
        if str(ex)!='B158_LENGTH_2_CUT':raise
        return dict(case=parent.name,kind=kind,profile=ctx['profile'],observed=n,before=len(edges),detected=str(ex))
    raise AssertionError('MISS')


def scenario(k):
    h=Path(sys.argv[1]);dst=h/'faults'/k
    m=h/('recheck' if k=='LVO16' else 'master')/k
    kind='missing' if read(m/'status.json')['solids']==1 else 'duplicate'
    r=physical(h/'samples'/(k+'.step'),m,h/'plates'/k,dst,h.parent/'1.5.7/bin/CadReview14.dll',kind)
    (dst/'result.json').write_text(json.dumps(r,indent=1),'utf8')
    print(k,kind,r['detected'],flush=True)


if __name__=='__main__':
    h=Path(sys.argv[1]);ks=[s.parent.name for s in sorted((h/'plates').glob('*/draft.json')) if not (h/'faults'/s.parent.name).exists()]
    with ProcessPoolExecutor(3) as pool:list(pool.map(scenario,ks))
