"""Negative controls against 1.6.1 compact sets. Writes new test files only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import ezdxf
from native14 import read,backend
from draft154 import save
from inspect161 import main_ink
from verify159 import reference,tokens

CASES={'NVU320':'LOST_DETAIL','NAT25':'FALSE_HATCH','NAT40':'BROKEN_CHAIN',
       'NFC163':'US_VALUE','NVU431':'MOVED_INDEX','NUM67':'LOST_HIDDEN',
       'NVU336':'DOUBLE_EDGE','NAT31':'LOST_SECTION','NVU303':'LOST_AXIS',
       'NVU14':'LOST_OUTLINE','NMJ53':'LOST_ROUTE','NAF335':'SWAPPED_VIEW',
       'NUM82':'WRONG_UNITS','NFC321':'TEXT_OVERRIDE'}


def generate(h,t,k,dll):
    folder=h/'revision'/k;case=CASES[k];src=t/'master'/k
    if not (folder/'audit.json').exists():raise ValueError('UNAUDITED '+k)
    layout=read(folder/'layout.json');reg=t/'sizes'/k/'1/machining159.json'
    detail=case in ('LOST_DETAIL','FALSE_HATCH')
    page=folder/('2' if detail else '1');step=t/'samples'/(k+'.step')
    # A positive control must pass the very same observer first.
    if detail:
        ctx=reference(step,src,layout);ctx['revision']='1.6.1'
        def verify(d):return tokens(ctx,layout,d,2)
    else:
        def verify(d):return main_ink(step,src,layout,d,read(reg) if reg.exists() else {},{})
    clean=ezdxf.readfile(page/'native/readback.dxf');verify(clean)
    dest=h/'faults'/k;dest.mkdir(parents=True,exist_ok=False)
    doc=ezdxf.readfile(page/'draft.dxf');m=doc.modelspace()
    def where(layer):return next(e for e in m if e.dxf.layer==layer)
    def first(name):return next(e for e in m if e.dxftype()==name)
    if case=='LOST_DETAIL':m.delete_entity(next(e for e in m if e.dxf.layer.startswith('V01') and not e.dxf.layer.endswith('HID')))
    elif case=='FALSE_HATCH':first('HATCH').translate(.2,0,0)
    elif case=='BROKEN_CHAIN':m.delete_entity(first('DIMENSION'))
    elif case=='US_VALUE':first('DIMENSION').dxf.defpoint3+=(.05,0,0)
    elif case=='MOVED_INDEX':next(e for e in m.query('TEXT') if e.dxf.text=='B').translate(2,0,0)
    elif case=='LOST_HIDDEN':m.delete_entity(where('V01-HID'))
    elif case=='DOUBLE_EDGE':m.add_entity(where('V03').copy())
    elif case=='LOST_SECTION':m.delete_entity(where('V04-CUT'))
    elif case=='LOST_AXIS':m.delete_entity(next(e for e in m.query('LINE') if e.dxf.layer in ('center','short_axis')))
    elif case=='LOST_OUTLINE':m.delete_entity(where('V01'))
    elif case=='LOST_ROUTE':m.delete_entity(next(e for e in m.query('LWPOLYLINE') if e.dxf.layer=='center'))
    elif case=='SWAPPED_VIEW':where('V01').dxf.layer='V02'
    elif case=='WRONG_UNITS':doc.units=1
    elif case=='TEXT_OVERRIDE':first('DIMENSION').dxf.text='80.01'
    else:raise ValueError(case)
    doc.saveas(dest/'defect.dxf')
    backend(dest/'defect.dxf',dest/'native',read(page/'proof.json')['native'],dll,plot=False)
    bad=ezdxf.readfile(dest/'native/readback.dxf')
    try:verify(bad)
    except ValueError as exc:out=dict(id=k,control=True,kind=case,blocked=True,detector=str(exc)[:155])
    else:out=dict(id=k,control=True,kind=case,blocked=False)
    save(dest/'test.json',out)
    return out


if __name__=='__main__':
    h,t,dll=map(Path,sys.argv[1:4])
    for k in (sys.argv[4:] or CASES):
        try:print(generate(h,t,k,dll),flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
