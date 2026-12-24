"""AutoCAD 2024 round trip of a simple generated sheet using the unlinked matcher.
Require exclusive layer confirmation and a trusted native bridge for edits.
"""
import argparse,math,sys
from pathlib import Path
import ezdxf
from native14 import backend,digest,write,read
from repair_dwg import protect,mt
from model_reference import LAYERS
from unlinked import review
def protected(dxf,layer):
    doc=ezdxf.readfile(dxf)
    if any(x.block.dxf.flags & 12 for x in doc.blocks):raise ValueError('xref outside scope')
    for e in doc.modelspace():
        if e.dxf.layer==layer:e.dxf.layer=LAYERS[0]
        elif e.dxf.layer in LAYERS:raise ValueError('mixed registered and unlinked layers')
    return protect(doc)
def run(args):
    first=digest(args.drawing);out=args.out
    if args.drawing.suffix.lower()!='.dwg' or not math.isfinite(args.plot_factor) or args.plot_factor<=0:
        raise ValueError('DWG and positive model units per paper mm required')
    plan=dict(scale=args.plot_factor,frames=[],rows=[],widths=[],table=[0,0])
    src=out/'input';dst=out/'candidate'
    backend(args.drawing,src,plan,args.dll,recheck=True)
    if digest(src/'sheet.dwg')!=first:raise ValueError('input copy changed')
    r=review(src/'readback.dxf',args.bank,out/'audit',bool(args.confirmed_layer),args.confirmed_layer)
    r['original_dwg_sha256']=first
    if r['status']=='REPAIRED_REVIEW':
        p=protected(src/'readback.dxf',args.confirmed_layer)
        backend(out/'audit/candidate.dxf',dst,plan,args.dll)
        v=review(dst/'readback.dxf',args.bank,out/'recheck')
        if v['status']!='MATCHED_SCOPE' or v['match']['id']!=r['match']['id'] or v['match']['layer']!=r['match']['layer']:
            raise ValueError('candidate changed after re-opening')
        if mt(dst)!=mt(src) or protected(dst/'readback.dxf',args.confirmed_layer)!=p:
            raise ValueError('protected data changed')
        r.update(reopened_dwg=v['status'],protected_fields_checked=len(p),output_dwg_sha256=digest(dst/'sheet.dwg'))
    if digest(args.drawing)!=first:raise ValueError('source changed')
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('drawing',type=Path);p.add_argument('bank',type=Path)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dll',type=Path)
    p.add_argument('--plot-factor',type=float,required=True,help='model-space units per paper millimetre')
    p.add_argument('--confirmed-layer')
    a=p.parse_args();a.out.mkdir(exist_ok=False,parents=True)
    try:r=run(a)
    except Exception as exc:r=dict(status='HOLD',reason=str(exc),certified=False)
    write(a.out/'review.json',r);print(r['status'],r.get('reason',''))
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
