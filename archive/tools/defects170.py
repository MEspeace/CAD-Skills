"""Generate new native negative-control copies, never replace a correct sheet."""
from pathlib import Path
import sys,ezdxf
from corpus163 import save,read
from jobs170 import angle,DATA
from native14 import backend
from triangle170 import inspect

def fault(h,k):
    page=h/'good'/k/'page';p=h/'defects'/k
    doc=ezdxf.readfile(page/'draft.dxf');m=doc.modelspace()
    f=25.4 if doc.units==1 else 1.
    cuts=sorted([e for e in m.query('LINE') if e.dxf.layer.endswith('-HID')],key=lambda e:e.dxf.start.distance(e.dxf.end),reverse=True)
    shapes=sorted([e for e in m.query('LINE') if e.dxf.layer in ['V01','V02','V03']],key=lambda e:e.dxf.start.distance(e.dxf.end),reverse=True)
    if k=='CN':m.delete_entity(list(m.query('CIRCLE[layer=="V01"]'))[0]);label='missing circle'
    elif k=='ISO':m.delete_entity(cuts[0]);label='missing hidden'
    elif k=='EN':
        e=list(m.query('ARC[layer=="V01"]'))[0];e.dxf.start_angle,e.dxf.end_angle=e.dxf.end_angle,e.dxf.start_angle
        label='wrong sweep'
    elif k=='DE':m.add_entity(shapes[0].copy());label='duplicate outline'
    elif k=='UK':m.delete_entity(shapes[0]);m.add_entity(shapes[1].copy());label='equal count substitution'
    elif k=='US':
        e=cuts[0];e.dxf.end=e.dxf.end+(e.dxf.start-e.dxf.end).normalize(.147/f);label='hidden gap 0.147 mm'
    else:
        e=shapes[0];e.translate(.35/f,0,0);label='offset 0.35 mm'
    p.mkdir(parents=True,exist_ok=False)
    doc.saveas(p/'draft.dxf')
    backend(p/'draft.dxf',p/'native',read(page/'proof.json')['native'],h.parent/'1.5.7/bin/CadReview14.dll')
    result=inspect((h/'requests'/(k+'.txt')).read_text('utf8').strip(),page.parent/'plate.step',p,k+'-M',angle(k))
    save(p/'result.json',dict(label=label,**result))
    print(k,label,[z['status'] for z in result['rows']],[z.get('reason') for z in result['evidence'].values()],flush=True)

if __name__=='__main__':
    import traceback
    for k in sys.argv[2:] or DATA:
        try:fault(Path(sys.argv[1]),k)
        except Exception:traceback.print_exc()
