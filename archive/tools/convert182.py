"""Reopen derived DXFs in AutoCAD. Verify all corrected analytic ellipses and their style."""
from pathlib import Path
from review190.ledger import read,write,require,file_hash
from review190.drawing import base_doc,style
from native14 import backend
from geom190 import drawing_points
import sys,math,traceback,collections,numpy as np,shapely as sh
def transfer(src,dest,dll):
    path=src/'normalized.dxf';proof=read(src/'curve-review.json')
    require(proof['status']=='REVIEW' and file_hash(path)==proof['dxf_sha256'],'NORMALIZATION_INCOMPLETE')
    if not (dest/'readback.dxf').is_file():backend(path,dest,dict(census180=True,probe181=True,scale=1.,frames=[],rows=[],widths=[],table=[0,0],paper=[420,297],plotOrigin181=[0,0]),dll)
    a,left=base_doc(path);b,right=base_doc(dest/'readback.dxf')
    require(a.units==b.units==4,'UNIT')
    arcs={q['handle'] for q in proof['changes']};items=[];missing=[]
    from geom190 import CURVES
    for h,ent in left.items():
        if ent.dxftype() not in CURVES:continue
        if h not in right or ent.dxftype()!=right[h].dxftype():
            missing.append(h);continue
        r=right[h];x=sh.LineString(drawing_points(ent,1));y=sh.LineString(drawing_points(r,1))
        error=x.hausdorff_distance(y)
        ok=style(ent)==style(r) and error<.001
        items.append(dict(handle=h,curve=h in arcs,ok=bool(ok),residual_mm=error))
    other=[e.dxf.handle for k,e in right.items() if e.dxftype() in CURVES and k not in left]
    result=dict(approved=False,changed=len(arcs),checked=len(items),arcs_checked=sum(x['curve'] for x in items),missing=missing,extra=other,
           differences=[v for v in items if not v['ok']],worst=max(v['residual_mm'] for v in items),sha256=file_hash(dest/'sheet.dwg'))
    result['status']='REVIEW' if not (result['differences'] or other or missing) and len(arcs)==result['arcs_checked'] else 'HOLD'
    write(dest/'comparison.json',result)
    print(src.name,result['status'],result['checked'],len(result['differences']),len(missing),len(other),result['worst'],flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1])
    for path in sorted((h/sys.argv[2]).glob('*/normalized.dxf')):
        try:transfer(path.parent,h/sys.argv[3]/path.parent.name,h/'bin182/CadReview14.dll')
        except Exception:traceback.print_exc()
