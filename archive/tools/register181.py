"""Geometry only. Reject registration based on contract metadata."""
from pathlib import Path
from native14 import digest,write
from review190.delta import diff
import geom190,sys,traceback
h=Path(sys.argv[1]);folder=h/'alignment';folder.mkdir(exist_ok=True)
for k in sys.argv[2:]:
    dst=folder/(k+'.json')
    if dst.exists():continue
    p=h/'draw/cases'/k;step=p/'model.step';dxf=p/'native/readback.dxf'
    try:
        meta=geom190.register(step,dxf)
        meta.update(step=digest(step),dxf=digest(dxf))
        e=diff(step,dxf,meta['views'])
        meta['changes']=[(r['layer'],r['reason'],len(r['missing']),len(r['extra'])) for r in e]
        print(k,len(meta['views']),[q['issue'] for q in meta['unresolved']],meta['changes'],flush=True)
        write(dst,meta)
    except Exception:traceback.print_exc()
