"""Negative controls against reopened local details. Never edit the delivered original."""
import sys,json,copy
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import ezdxf,numpy as np
from verify159 import reference,tokens
from native14 import read,backend
from audit156 import poly


def source(h,k):
    for group in ['fixed','fix','joint']:
        p=h/group/k
        if (p/'audit.json').exists():return p
    raise ValueError('unaudited '+k)


def refuses(call,prefix):
    try:call()
    except ValueError as exc:
        if not str(exc).startswith(prefix):raise
        return str(exc)
    raise ValueError('MISSED '+prefix)


def largest(doc):
    return max([e for e in doc.modelspace() if e.dxf.layer.startswith('V02') and not e.dxf.layer.endswith('-HID')],
               key=lambda e:np.linalg.norm(np.diff(poly(e),axis=0),axis=1).sum())


def control(job):
    h,k,native=job;folder=source(h,k)
    l=read(folder/'layout.json');src=h/'master'/k
    ctx=reference(h/'samples'/(k+'.step'),src,l)
    index=folder/'1';detail=folder/'2'
    result=dict(id=k,profile=ctx['profile'])
    if native:
        dest=h/'faults'/k
        dest.mkdir(parents=True,exist_ok=False)
        d=ezdxf.readfile(detail/'draft.dxf');m=d.modelspace()
        original=len(m)
        e=largest(d);single=read(src/'status.json')['solids']==1
        if single:m.delete_entity(e)
        else:m.add_entity(e.copy())
        d.saveas(dest/'bad.dxf')
        backend(dest/'bad.dxf',dest/'native',read(detail/'proof.json')['native'],h.parent/'1.5.7/bin/CadReview14.dll',plot=False)
        bad=ezdxf.readfile(dest/'native/readback.dxf')
        before=ezdxf.readfile(detail/'native/readback.dxf')
        def count(doc):return sum(e.dxf.layer.startswith('V02') for e in doc.modelspace())
        if count(bad)-count(before)!=(-1 if single else 1):raise ValueError('Fault missing')
        result.update(before=count(before),after=count(bad),kind='deleted' if single else 'duplicate',
            rejection=refuses(lambda:tokens(ctx,l,bad,2),'B158_LENGTH_2_'))
        (dest/'fault.json').write_text(json.dumps(result,indent=1),'utf8')
    else:
        d=ezdxf.readfile(detail/'native/readback.dxf')
        m=ezdxf.readfile(index/'native/readback.dxf')
        def check():return tokens(ctx,l,d,2)
        def checkmap():return tokens(ctx,l,m,1)
        check();checkmap()
        errors={}
        e=largest(d)
        orig=d.units;d.units=4 if orig==1 else 1
        errors['mm_in']=refuses(check,'JOINT_UNITS');d.units=orig
        factor=d.header['$LTSCALE'];d.header['$LTSCALE']=factor*1.02
        errors['scale']=refuses(check,'JOINT_SCALE');d.header['$LTSCALE']=factor
        lab=next(t for t in m.modelspace().query('TEXT') if t.dxf.text=='C')
        lab.translate(.7*factor,.7*factor,0)
        errors['callout']=refuses(checkmap,'JOINT_LEADER_TARGET');lab.translate(-.7*factor,-.7*factor,0)
        entity=next(iter(m.modelspace().query('DIMENSION')))
        prev=entity.dxf.text;entity.dxf.text=str(entity.get_measurement())
        errors['override']=refuses(checkmap,'JOINT_DIMENSION')
        entity.dxf.text=prev
        src_label=next(t for t in d.modelspace().query('TEXT') if t.dxf.text.startswith('C   /'))
        orig=src_label.dxf.text;src_label.dxf.text='B'+orig[1:]
        errors['detail_id']=refuses(check,'JOINT_LABEL_POSITION')
        src_label.dxf.text=orig
        shift=.05/ctx['f'];e.translate(shift,0,0)
        errors['position']=refuses(check,('B158_GAP_','B158_EXTRA_'))
        e.translate(-shift,0,0)
        d.modelspace().unlink_entity(e)
        errors['missing']=refuses(check,'B158_LENGTH_2_')
        d.modelspace().add_entity(e)
        duplicate=e.copy();d.modelspace().add_entity(duplicate)
        errors['duplicate']=refuses(check,'B158_LENGTH_2_')
        d.modelspace().delete_entity(duplicate)
        if l['zones'][0]['mode']!='EXTERIOR':
            z=l['zones'][0];t=z['level'];z['level']=t+.3
            errors['depth']=refuses(check,'B158_DEPTH');z['level']=t
        if e.dxftype()=='LINE':e.dxf.start,e.dxf.end=e.dxf.end,e.dxf.start
        else:e.set_points(list(reversed(e.get_points('xy'))),format='xy')
        check();checkmap()
        result.update(errors=errors,equivalent='REVERSED_PATH_PASS',clean=True)
    print(k,'passed',flush=True)
    return result


if __name__=='__main__':
    h=Path(sys.argv[1]);native=sys.argv[2]=='native'
    keys=[p.name for p in sorted((h/'master').iterdir()) if p.is_dir() and (not native or not (h/'faults'/p.name).exists())]
    with ProcessPoolExecutor(1 if native else 2) as pool:
        records=list(pool.map(control,[(h,k,native) for k in keys]))
    if not native:(h/'cases159.json').write_text(json.dumps(records,indent=1),'utf8')
