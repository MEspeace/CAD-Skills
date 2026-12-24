"""Independent, reversible readback fault tests. Do not modify original files."""
import os,sys,json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import ezdxf
from audit158 import check_ink,check_window,context,read


def inspect(parent):
    h=parent.parents[1];k=parent.name
    src=h/('recheck' if k=='LVO16' else 'master')/k
    ctx=context(h/'samples'/(k+'.step'),src)
    d=read(parent/'focus.json')
    result={}
    loc=ezdxf.readfile(parent/'1/native/readback.dxf')
    doc=ezdxf.readfile(parent/'2/native/readback.dxf')
    def fail(name,reason,func):
        try:func()
        except ValueError as ex:
            if not str(ex).startswith('B158_'+reason):raise
            result[name]=str(ex)
        else:raise AssertionError('Not detected '+k+' '+name)
    fail('leg','DEPTH',lambda:check_window(ctx,dict(d,leg=(d['leg']%len(ctx['bands']))+1)))
    fail('depth','DEPTH',lambda:check_window(ctx,dict(d,level=d['level']+.2)))
    dim=list(loc.modelspace().query('DIMENSION'))[0]
    prev=dim.dxf.text
    dim.dxf.text=str(dim.get_measurement())
    fail('override','DIM_OVERRIDE',lambda:check_ink(ctx,d,loc,1))
    dim.dxf.text=prev
    unit=doc.units;doc.units=4 if unit==1 else 1
    fail('inch-mm','UNITS',lambda:check_ink(ctx,d,doc,2))
    doc.units=unit
    hatch=list(doc.modelspace().query('HATCH'))[0]
    angle=hatch.pattern.lines[0].angle;hatch.pattern.lines[0].angle=angle+11.
    fail('hatch','HATCH_LOCATION',lambda:check_ink(ctx,d,doc,2))
    hatch.pattern.lines[0].angle=angle
    all_ink=[e for e in doc.modelspace() if e.dxf.layer.startswith('V02')]
    # Translate the entire second detail without changing its total length.
    for e in all_ink:e.translate(.035/ctx['f'],0,0)
    try:fail('registration','GAP_',lambda:check_ink(ctx,d,doc,2))
    finally:
        for e in all_ink:e.translate(-.035/ctx['f'],0,0)
    if 'wave' in d:
        w=next(e for e in doc.modelspace().query('LWPOLYLINE') if e.closed and len(e)>10)
        w.translate(.08/ctx['f'],0,0)
        fail('break','BREAK_SHAPE',lambda:check_ink(ctx,d,doc,2))
        w.translate(-.08/ctx['f'],0,0)
    check_ink(ctx,d,doc,2)
    check_ink(ctx,d,loc,1)
    return k,result


if __name__=='__main__':
    root=Path(sys.argv[1])
    with ProcessPoolExecutor(3) as ex:
        checks=dict(ex.map(inspect,[f.parent for f in sorted((root/'plates').glob('*/draft.json'))]))
    print(len(checks),sum(map(len,checks.values())))
    (root/'tamper.json').write_text(json.dumps(checks,indent=1),'utf8')
