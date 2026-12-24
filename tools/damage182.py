"""Independent fault injector. Not imported by the engine. Preserve originals and separate blind ID truth."""
import hashlib,sys,traceback,json
from pathlib import Path
from native14 import read,write,digest,backend
import ezdxf
jobs=[('W4000','285'),('W1000','2FE'),('W4000','27B'),('W1000','303'),('W4000','292'),('W4000','276'),
      ('W4000','29E'),('W1003','303'),('W4000','28B,285'),('W1001','2AD'),('W4000','288'),('W4000','285,292')]
h=Path(sys.argv[1])
for source,ids in jobs:
    tag=hashlib.sha256((source+'try182'+ids).encode()).hexdigest()[:9].upper()
    try:
        home=h/'field'/source;out=h/'damaged'/tag
        if (out/'sheet.dwg').is_file():continue
        f=home/'source.dwg';d=ezdxf.readfile(home/'bound/readback.dxf')
        ops=[]
        for key in ids.split(','):
            e=d.entitydb[key];action={'LINE':'erase','CIRCLE':'omitCircleTest','ARC':'omitArcTest'}[e.dxftype()]
            ops.append(dict(action=action,layer=e.dxf.layer,handle=key))
        cfg=read(home/'plot.json')
        backend(f,out,dict(cfg,managedLayers181=list({o['layer'] for o in ops}),census180=True,probe181=True,changes180=ops),h/'testbin/CadReview14.dll',recheck=True)
        doc=ezdxf.readfile(out/'readback.dxf')
        assert not {e.dxf.handle for e in doc.modelspace()}.intersection(ids.split(','))
        assert digest(f)==read(home/'source.json')['sha256']
        (h/'truth').mkdir(exist_ok=True)
        write(h/'truth'/(tag+'.json'),dict(id=tag,original=source,removed=ids.split(','),sha=digest(out/'sheet.dwg')))
        print(tag,source,ids,len(doc.modelspace()),[(e.dxf.handle,e.dxf.associative) for e in doc.modelspace().query('HATCH') if e.dxf.pattern_name!='SOLID'],flush=True)
    except Exception:traceback.print_exc()
