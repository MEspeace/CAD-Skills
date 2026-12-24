"""Re-open native local reports, including fault copies. Needs original 1.6.0 STEP corpus."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import ezdxf
from native14 import read
from draft154 import save
from inspect161 import check,main_ink
from verify159 import reference,tokens
from plane161 import verify
from draft_sources import require
from fault161 import CASES


def replay(job):
    h,group,key=job;t=h.parent/'1.6.0'
    k='NVU320' if group=='contrast' else key
    out=h/group/key;src=(h/'chain/pilot' if group=='pilot' else t/'master')/k
    step=t/'samples'/(k+'.step')
    reg=h/'register.json' if group=='pilot' else t/'sizes'/k/'1/machining159.json'
    if group=='planes':
        j={'NVU320':44,'NAT40':82}[k]
        a=verify(step,src,j,out);saved=read(out/'audit.json')
        require(all(saved[n]==x for n,x in a.items()),'FACE_REPLAY')
    else:
        req=read(h/(key+'.json')) if group=='contrast' else {}
        a=check(step,src,out,reg if reg.exists() else None,req,replay_master=(group!='contrast'))
        saved=read(out/'audit.json')
        if 'reading' not in saved:saved['reading']=a['reading']
        require(saved==a,'CHANGED_AUDIT')
    if group=='revision':
        fault=h/'faults'/k
        layout=read(out/'layout.json')
        d=ezdxf.readfile(fault/'native/readback.dxf')
        try:
            if CASES[k] in ('LOST_DETAIL','FALSE_HATCH'):
                ctx=reference(step,src,layout);ctx['revision']='1.6.1';tokens(ctx,layout,d,2)
            else:main_ink(step,src,layout,d,read(reg) if reg.exists() else {},{})
        except ValueError as exc:require(str(exc)[:155]==read(fault/'test.json')['detector'],'UNEXPECTED_DETECTOR')
        else:raise ValueError('MISSED_FAULT')
    print(group,key,'REVIEW',flush=True)
    return dict(group=group,id=key,audit=a)


if __name__=='__main__':
    h=Path(sys.argv[1]);jobs=[]
    for tag,keys in [('revision',CASES),('pilot',['NVC225']),('contrast',['datum','pitch','span']),('planes',['NAT40','NVU320'])]:
        jobs.extend((h,tag,k) for k in keys)
    with ProcessPoolExecutor(3) as pool:result=list(pool.map(replay,jobs))
    save(h/'final.json',result)
