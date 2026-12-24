"""Reconstruct only supported regions from one DXF or from a DWG via the native bridge."""
import argparse, tempfile, shutil, sys, math
from pathlib import Path
from collections import Counter
import ezdxf
from native14 import backend, digest, write
from sheet_relations import evaluate,draw,geometric,physical,need,token
from raw_review import protected
from repair_dwg import mt

def inventory(doc,layer):
    return Counter(token(geometric(e,physical(doc))) for e in doc.modelspace() if e.dxf.layer==layer)

def verify(source,after,r):
    old=ezdxf.readfile(source)
    fresh=ezdxf.readfile(after)
    layer=r['layer']
    expected=inventory(old,layer)
    for op in r['proposed']:
        key=token(op['shape'])
        expected[key]+=1 if op['op']=='add' else -1
        need(expected[key]>=0,'INVALID_EDIT_SET')
    need(expected==inventory(fresh,layer),'DIFFERENT_NATIVE_GEOMETRY')
    again=evaluate(fresh,layer)
    need(not again['proposed'],'SECOND_PASS_CHANGES')
    need(again['hands']==r['hands'] and again['interface']==r['interface'] and
         len(again['pending'])==len(r['pending']),'EVIDENCE_CHANGED')
    old_fields=protected(old,layer)
    need(old_fields==protected(fresh,layer),'CHANGED_ANNOTATIONS')
    return dict(protected=sum(map(len,old_fields)),second_pass_changes=0,
                physical_entities=sum(expected.values()),remaining=len(again['pending']))

def review(file,out,layer=None,accept=False,plot_factor=None,dll=None):
    file=Path(file);out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    h=digest(file)
    r=dict(status='HOLD',applied=0,certified=False)
    try:
        use_dwg=file.suffix.lower()=='.dwg'
        need(use_dwg or file.suffix.lower()=='.dxf','UNSUPPORTED_FORMAT')
        with tempfile.TemporaryDirectory(dir=out) as t:
            tmp=Path(t)
            if use_dwg:
                need(plot_factor and math.isfinite(plot_factor) and plot_factor>0,'REQUIRE_PLOT_FACTOR')
                plan=dict(scale=plot_factor,rows=[],widths=[],frames=[],table=[0,0])
                backend(file,tmp/'before',plan,dll,plot=False,recheck=True)
                need(digest(tmp/'before/sheet.dwg')==h,'SOURCE_CHANGED')
                src=tmp/'before/readback.dxf'
            else:src=file
            doc=ezdxf.readfile(src)
            if layer is None:
                from symmetry_scan import scan
                r.update(status='CANDIDATES_ONLY',scan=scan(doc))
                if r['scan']['wall_candidates']:
                    from wall_evidence import overlay
                    overlay(doc,r['scan']['wall_candidates'],out/'wall-candidates.dxf')
            else:
                r.update(evaluate(doc,layer))
                if r['proposed'] and accept:
                    draw(doc,r)
                    path=tmp/'review-copy.dxf';doc.saveas(path)
                    r['verified']=verify(src,path,r)
                    if use_dwg:
                        native=tmp/'after'
                        backend(path,native,plan,dll)
                        r['native']=verify(src,native/'readback.dxf',r)
                        need(mt(tmp/'before')==mt(native),'DIMENSION_CHANGE')
                        path=native/'sheet.dwg'
                    need(digest(file)==h,'SOURCE_CHANGED')
                    dest=out/('review-copy'+path.suffix)
                    with path.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
                    r.update(status='PARTIAL_REVIEW',applied=len(r['proposed']),output_sha256=digest(dest))
                else:
                    r.update(status='CANDIDATES_ONLY' if r['proposed'] or r['pending'] else 'MATCHED_SCOPE')
            need(h==digest(file),'INPUT_CHANGED')
    except Exception as e:
        r.update(status='HOLD',applied=0,reason=str(e))
    r.update(input_sha256=h)
    write(out/'review.json',r)
    return r

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('drawing',type=Path)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--approved-layer',help='One exclusively managed generated layer')
    cli.add_argument('--accept-pattern',action='store_true',help='Confirm the visible identical-item and interface restrictions')
    cli.add_argument('--plot-factor',type=float)
    cli.add_argument('--dll',type=Path)
    a=cli.parse_args()
    r=review(a.drawing,a.out,a.approved_layer,a.accept_pattern,a.plot_factor,a.dll)
    print(r['status'],r['applied'],r.get('reason',''))
    return 1 if r['status']=='HOLD' else 2

if __name__=='__main__':sys.exit(main())
