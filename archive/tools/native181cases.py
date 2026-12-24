"""Isolated field files, independent of project conventions. No mutation parameters reach the reviewer."""
import pathlib,sys,ezdxf,traceback
from native14 import backend,write,read,digest
from ezdxf import bbox
h=pathlib.Path(sys.argv[1]);dll=h/'bin/CadReview14.dll'
for label in ('R00','R02'):
    src=h/'foreign'/label;f=src/'source.dwg';dst=src/'probe2'
    try:
        if not (dst/'readback.dxf').exists():backend(f,dst,dict(census180=True,probe181=True,scale=1),dll,plot=False,recheck=True)
        doc=ezdxf.readfile(dst/'readback.dxf')
        env=bbox.extents(doc.modelspace(),fast=False);x,y,z=env.extmin;X,Y,Z=env.extmax
        scale=max((X-x)/393,(Y-y)/271)
        plot=[(X+x-420*scale)/2,(Y+y-297*scale)/2]
        plan=dict(paper=[420,297],scale=scale,plotOrigin181=plot,census180=True,probe181=True)
        if not (src/'plot.json').exists():write(src/'plot.json',plan)
        if not (src/'clean/sheet.dwg').exists():backend(f,src/'clean',plan,dll,recheck=True)
        print('CLEAN',label,len(doc.modelspace()),doc.units,flush=True)
        candidates=sorted([e for e in doc.modelspace().query('LINE') if not doc.layers.get(e.dxf.layer).is_locked()],key=lambda e:e.dxf.start.distance(e.dxf.end))
        if candidates:
            e=candidates[-1];key=e.dxf.handle;layer=e.dxf.layer
            if not (src/'duplicate/sheet.dwg').exists():backend(f,src/'duplicate',dict(plan,managedLayers181=[layer],changes180=[dict(action='copyTest',layer=layer,handle=key)]),dll,recheck=True)
            if not (src/'removed/sheet.dwg').exists():backend(f,src/'removed',dict(plan,managedLayers181=[layer],changes180=[dict(action='erase',layer=layer,handle=key)]),dll,recheck=True)
            print('FAULTS',label,layer,key,flush=True)
        assert digest(f)==digest(src/'clean/sheet.dwg')
    except Exception:traceback.print_exc()
