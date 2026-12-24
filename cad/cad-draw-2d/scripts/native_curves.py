"""Restore missing native curves from an explicitly approved, co-registered DXF.
No fallback to an inferred radius or spline. Hold on extras or partial edits.
"""
from pathlib import Path
import argparse,tempfile,sys,shutil
import numpy as np,shapely as sh,ezdxf
from native14 import digest,write
from unlinked import inspected,physical,plain
NATIVE={'ARC','CIRCLE','ELLIPSE','SPLINE'}
def correspond(template,current,layer,tol):
    if physical(template)!=physical(current):raise ValueError('unit mismatch')
    if template.layers.get(layer).dxf.color!=current.layers.get(layer).dxf.color:raise ValueError('style mismatch')
    expected=inspected(template,layer,tol);seen=inspected(current,layer,tol)
    tree=sh.STRtree([g for _,g in expected]);matched=set();anchors=[]
    for e,g in seen:
        cand=[]
        for j in tree.query(g,predicate='dwithin',distance=tol):
            other,h=expected[j]
            if other.dxftype()!=e.dxftype() or abs(g.length-h.length)>tol:continue
            if sh.hausdorff_distance(g,h,densify=.25)<=tol:cand.append(j)
        if len(cand)!=1 or cand[0] in matched:raise ValueError('ambiguous, altered or surplus geometry')
        matched.add(cand[0]);anchors.extend([g.coords[0],g.coords[-1],g.interpolate(.5,normalized=True).coords[0]])
    if len(matched)<5 or sh.MultiPoint(anchors).convex_hull.area<=tol*tol or len(matched)<.8*len(expected):
        raise ValueError('insufficient stable registration')
    missing=[e for j,(e,_) in enumerate(expected) if j not in matched]
    if any(e.dxftype() not in NATIVE or not plain(e) for e in missing):
        raise ValueError('unsupported or attributed source')
    return missing
def replay(approved,expected_hash,drawing,layer,out,edit=False):
    out=Path(out);out.mkdir(exist_ok=False,parents=True);first=digest(drawing)
    report=dict(status='HOLD',source_sha256=expected_hash,input_sha256=first,applied=[],certified=False,layer=layer)
    try:
        if digest(approved)!=expected_hash:raise ValueError('check source revision')
        src,doc=ezdxf.readfile(approved),ezdxf.readfile(drawing)
        gap=correspond(src,doc,layer,.001)
        rec=[dict(entity=e.dxftype(),source_handle=e.dxf.handle,control_points=len(e.control_points) if e.dxftype()=='SPLINE' else None) for e in gap]
        report['proposal']=rec
        if not gap:report['status']='MATCHED_SCOPE'
        elif edit:
            for e in gap:
                clone=e.copy();doc.modelspace().add_entity(clone)
            with tempfile.TemporaryDirectory(dir=out) as td:
                p=Path(td)/'check.dxf';doc.saveas(p)
                if correspond(src,ezdxf.readfile(p),layer,.001):raise ValueError('reopen mismatch')
                if digest(drawing)!=first or digest(approved)!=expected_hash:raise ValueError('revision changed')
                target=out/'candidate.dxf'
                with p.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b)
                report.update(status='REPAIRED_REVIEW',applied=rec,output_sha256=digest(target))
    except Exception as exc:report.update(reason=str(exc))
    write(out/'review.json',report);return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path);p.add_argument('drawing',type=Path)
    p.add_argument('--sha256',required=True);p.add_argument('--layer',required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--restore',action='store_true')
    a=p.parse_args()
    r=replay(a.reference,a.sha256,a.drawing,a.layer,a.out,a.restore)
    print(r['status'],r.get('reason',''));sys.exit(1 if r['status']=='HOLD' else 2)
