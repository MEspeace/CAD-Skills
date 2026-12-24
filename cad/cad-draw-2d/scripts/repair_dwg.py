"""Recheck a generated DWG in AutoCAD 2024. Write only to a new review directory."""
import argparse,sys,math
from pathlib import Path
import ezdxf
from native14 import read,write,backend,digest
from model_reference import witness,corroborate,LAYERS
from repair_views import restore

def protect(doc):
    freeze=lambda a:tuple(round(float(n),6) for n in a)
    bank=[]
    for e in doc.modelspace():
        if e.dxf.layer in LAYERS:continue
        t=e.dxftype();d=e.dxf
        if t=='LINE':record=(freeze(d.start),freeze(d.end))
        elif t=='TEXT':record=(d.text,freeze(d.insert),round(d.height,6),d.rotation)
        elif t=='DIMENSION':record=(freeze(d.defpoint),freeze(d.defpoint2),freeze(d.defpoint3),d.angle,d.text,d.dimstyle,round(e.get_measurement(),6))
        elif t=='LWPOLYLINE':record=(tuple(map(freeze,e.get_points())),e.closed)
        elif t=='HATCH':record=tuple(tuple(map(freeze,q.vertices)) for q in e.paths)
        else:raise ValueError('outside registered sheet scope: '+t)
        bank.append((d.layer,t,d.color,d.lineweight,d.linetype,record))
    return sorted(bank)
def mt(folder):
    rows=read(folder/'measured.json')
    return sorted((r['id'],round(r['measure'],6),tuple(r['values'])) for r in rows if r['kind']=='DIM')

def run(args):
    out=args.out
    view=read(args.view);model=args.model
    if args.drawing.suffix.lower()!='.dwg':raise ValueError('DWG input required')
    first=digest(args.drawing);manifest=digest(args.view)
    refs,proof,tol=witness(model,view)
    scale=float(view['scale'])/(25.4 if view['unit']=='in' else 1.)
    if not math.isfinite(scale) or scale<=0:raise ValueError('invalid plotting factor')
    plan=dict(scale=scale,frames=[],rows=[],widths=[],table=[0,0])
    src=out/'input';dst=out/'repaired'
    backend(args.drawing,src,plan,args.dll,recheck=True)
    if digest(src/'sheet.dwg')!=first:raise ValueError('different source copy')
    doc=ezdxf.readfile(src/'readback.dxf')
    before=protect(doc)
    if not any(t.dxf.text.startswith('CAD    /    '+view['profile']+'     ') for t in doc.modelspace().query('TEXT')):
        raise ValueError('not a generated sheet for this profile')
    def second():
        proof['second_method']=True
        return corroborate(model,view)
    result=restore(src/'readback.dxf',out/'candidate.dxf',view,refs,tol,args.repair_managed,second)
    result.update(model=proof,view_sha256=manifest,dwg_sha256=first)
    if result['status']=='REPAIRED_REVIEW':
        backend(out/'candidate.dxf',dst,plan,args.dll)
        check=restore(dst/'readback.dxf',out/'not_written.dxf',view,refs,tol)
        result['reopened']=check
        if check['status']!='MATCHED_SCOPE' or check['proposed']:raise ValueError('remaining changes on reopen')
        if before!=protect(ezdxf.readfile(dst/'readback.dxf')) or mt(src)!=mt(dst):
            raise ValueError('protected data changed, reject candidate')
        result.update(protected=len(before),dimension_count=len(mt(dst)),output_dwg_sha256=digest(dst/'sheet.dwg'))
    if first!=digest(args.drawing) or digest(args.view)!=manifest or digest(model)!=view['source_sha256']:
        raise ValueError('input changed during the review')
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path);p.add_argument('drawing',type=Path)
    p.add_argument('--view',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--dll',type=Path)
    p.add_argument('--repair-managed',action='store_true',help='Confirm only plain generated entities belong to managed layers')
    args=p.parse_args();args.out.mkdir(exist_ok=False,parents=True)
    try:result=run(args)
    except Exception as exc:result=dict(status='HOLD',reason=str(exc),certified=False)
    write(args.out/'review.json',result)
    print(result['status'],result.get('reason',''))
    return 1 if result['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
