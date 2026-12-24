"""Isolate native captures from producer metadata. Bind STEP, drawing, ET and the independent audit."""
import os, json, contextlib, shutil, io, tempfile
from pathlib import Path
from native14 import digest, read, write, backend
import checkpoint180

CAPTURE=('sheet.dwg','sheet.pdf','measured.json','readback.dxf')
def must(ok,msg):
    if not ok:raise ValueError(msg)

def index(step,contract,captured,out):
    from inspect04 import extract
    from decision import audit_graph
    from engtokens.review import capture
    from engtokens import pack,unpack,canon
    import ezdxf
    from dims180 import inspect_dimension
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    must(not list(out.iterdir()),'DEST_NOT_EMPTY')
    with tempfile.TemporaryDirectory(prefix='et18-') as tmp:
        h=Path(tmp);src=h/'files/D/native';loc=h/'capture/D';m=h/'samples/M.step';j=h/'contracts/M.json'
        for d in (src,loc,m.parent,j.parent):d.mkdir(parents=True)
        shutil.copyfile(step,m);shutil.copyfile(contract,j)
        write(src.parent/'source.json',dict(model='M',job=digest(j)))
        for f in CAPTURE:shutil.copyfile(Path(captured)/f,loc/f)
        shutil.copyfile(loc/'sheet.dwg',src/'sheet.dwg')
        write(loc/'capture.json',{f:digest(loc/f) for f in CAPTURE})
        with contextlib.redirect_stdout(io.StringIO()):extract(h,'D')
        tree=h/'tokens/D';model=h/'tokens/models/M.json'
        must(audit_graph(read(model),read(tree/'drawing.json')),'GRAPH')
        from continuity180 import supplement
        doc=ezdxf.readfile(loc/'readback.dxf')
        supplement(m,read(j),doc,tree)
        et=capture(h,'D','CAD180');wire=pack(et)
        must(canon(et)==canon(unpack(wire)),'ET')
        write(out/'et.json',wire)
        for f in CAPTURE:shutil.copyfile(loc/f,out/f)
        for f in ('observations.json','drawing.json','L0.json'):shutil.copyfile(tree/f,out/f)
        for a,b in [(m,'model.step'),(j,'contract.json'),(model,'model.json')]:shutil.copyfile(a,out/b)
        dims={}
        for row in read(loc/'measured.json'):
            if row['kind']!='DIM':continue
            key=row['id'];literal=doc.entitydb[key].dxf.get('text','')
            shown=row['values'][0] if len(row['values'])==1 else None
            check=inspect_dimension(row['measure'],shown,literal,read(j)['unit'],row['precision'],row['linearFactor'])
            dims[key]=dict(measured=row['measure'],text=shown,override=literal,digits=row['precision'],factor=row['linearFactor'],issues=check['issues'])
        write(out/'dimensions.json',dims)
    return findings(out)

def findings(path):
    ob=read(path/'observations.json');job=read(path/'contract.json')
    flags=[k for k,v in ob['checks'].items() if v=='FLAG']
    if ob['facts']['NOTE']['notes']!=[job['note']]:flags.append('NOTE')
    if any(row['issues'] for row in read(path/'dimensions.json').values()) and 'SIZE' not in flags:flags.append('SIZE')
    return dict(flags=flags,issues=ob['issues'],auxiliary=ob['auxiliary'],approved=False)

def measure(source,output,job,dll,changes=None):
    plan=dict(census180=True,scale=job['scale']/(25.4 if job['unit']=='in' else 1.),widths=[],frames=[],rows=[],table=[0,0])
    if changes:plan['changes180']=changes
    backend(source,output,plan,Path(dll),recheck=True)

def prepare(step,contract,dwg,workspace,dll):
    with tempfile.TemporaryDirectory(prefix='cad18-') as tmp:
        dst=Path(tmp);base=dst/'base'
        before=[digest(p) for p in [step,contract,dwg]]
        measure(dwg,dst/'native',read(contract),dll)
        must(digest(dst/'native/sheet.dwg')==before[-1],'SOURCE_MISMATCH')
        index(step,contract,dst/'native',base)
        must(before==[digest(base/n) for n in ['model.step','contract.json','sheet.dwg']],'INPUT_DRIFT')
        return checkpoint180.init(workspace,base)
