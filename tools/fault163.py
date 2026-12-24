"""Adversarial native copies of inclined support and true section drawings."""
import sys,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import ezdxf,numpy as np
from native14 import backend,read
from axischeck163 import ink
from draft154 import save

CASES=[('core','CN_0','DELETE_REAR','MISSING_REAR'),('core','ISO_0','DELETE_CUT','MISSING_CUT'),
       ('core','US_0','WRONG_INCH','UNIT'),('core','UK_0','FALSE_ANGLE','VALUE_TO FACE'),
       ('core','JP_0','NO_AXIS','CENTRELINE'),('core','EN_0','SHIFT_WITNESS','DIAMETER_WITNESS'),
       ('core','DE_0','NO_ELLIPSE','FACE_PATH_COUNT'),('core','XVU263_0','EXTRA_SEGMENT','LENGTH_CUT'),
       ('nested','NAT31_R0','LOST_FILL','MISSING_CUT_OR_HATCH'),('nested','XVU473_A0','MIRROR_LABEL','VALUE_U')]


def source(h,k):
    if k in ('NAT31','NUM82'):return h.parent/'1.6.0/samples'/(k+'.step')
    return (h/'mixed' if k in ('CN','ISO','EN','DE','UK','US','JP') else h/'corpus/samples')/(k+'.step')


def change(doc,how):
    m=doc.modelspace()
    def layer(name):return next(t for t in m if t.dxf.layer==name)
    if how=='DELETE_REAR':m.delete_entity(layer('V02-BACK'))
    if how=='DELETE_CUT':m.delete_entity(layer('V02-CUT'))
    if how=='EXTRA_SEGMENT':m.add_entity(layer('V02-CUT').copy())
    if how=='WRONG_INCH':doc.units=4
    if how=='NO_ELLIPSE':m.delete_entity(min([e for e in m if e.dxf.layer=='V01' and e.dxftype()=='LWPOLYLINE'],key=lambda e:abs(np.ptp(np.asarray(e.get_points('xy')),axis=0).max()-10)))
    if how=='FALSE_ANGLE':next(e for e in m.query('TEXT') if e.dxf.text.startswith('TO FACE NORMAL')).dxf.text='TO FACE NORMAL    40   DEG'
    if how=='MIRROR_LABEL':next(e for e in m.query('TEXT') if e.dxf.text.startswith('U   ')).dxf.text='U   0.00000   0.00000   0.00000'
    if how=='NO_AXIS':m.delete_entity(next(e for e in m.query('LINE') if e.dxf.layer=='center'))
    if how=='LOST_FILL':
        for e in list(m.query('HATCH')):m.delete_entity(e)
    if how=='SHIFT_WITNESS':
        e=next(e for e in m.query('DIMENSION') if e.dxf.text not in ('<>',''))
        e.dxf.defpoint2+=(0,.20,0)


def trial(h,group,key,how,reason):
    src=h/group/key;req=read(src/'request.json');p=src/'1'
    step=source(h,req['sample']);dest=h/('nested_controls' if group=='nested' else 'faults')/key
    correct=ink(step,req,ezdxf.readfile(p/'native/readback.dxf'))
    from print163 import voids
    voids(ezdxf.readfile(p/'native/readback.dxf'),p/'native/sheet.pdf')
    if not (dest/'native/readback.dxf').exists():
        draft=ezdxf.readfile(p/'draft.dxf')
        change(draft,how);dest.mkdir(exist_ok=False,parents=True);draft.saveas(dest/'fault.dxf')
        backend(dest/'fault.dxf',dest/'native',read(p/'proof.json')['native'],h.parent/'1.5.7/bin/CadReview14.dll',plot=False)
    observed=ezdxf.readfile(dest/'native/readback.dxf')
    try:ink(step,req,observed)
    except ValueError as e:
        detail=str(e)
        if reason not in detail:raise
    else:raise ValueError('MISSED '+key)
    result=dict(sample=key,feature=correct['feature'],control=True,code=how,detected=True,detector=detail)
    if not (dest/'test.json').exists():save(dest/'test.json',result)
    else:assert read(dest/'test.json')==result
    return result


if __name__=='__main__':
    errors=[]
    for case in CASES:
        try:print(trial(Path(sys.argv[1]),*case),flush=True)
        except Exception:
            traceback.print_exc();errors.append(case[1])
    if errors:raise ValueError('FAIL '+str(errors))
