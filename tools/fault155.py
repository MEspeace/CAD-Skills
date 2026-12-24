"""Controlled native AutoCAD regression. Outputs only to a new isolated fault directory."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,sys
from requirements155 import ROOT,require
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
from draft_check import check_geometry,linepath,plotted,physical
from native14 import backend,read,write,digest
import ezdxf,shapely as sh

def test(source,dest,dll):
    original=source/'draft.dxf'
    plan=read(source/'proof.json')
    old=digest(original)
    layer=next(v['layer'] for v in plan['views'] if v['name']=='SECTION A-A')
    doc=ezdxf.readfile(original)
    check_geometry(plan,doc)
    m=doc.modelspace()
    f=physical(doc)
    longest=max(m.query('*[layer=="'+layer+'"]'),key=lambda e:sh.LineString(linepath(e,f)).length)
    path=sh.LineString(linepath(longest,f))
    paper=plan['scale']
    moved=longest.copy()
    moved.translate(1.7*paper/f,-.83*paper/f,0)
    m.delete_entity(longest);m.add_entity(moved)
    dest.mkdir()
    doc.saveas(dest/'wrong.dxf')
    backend(dest/'wrong.dxf',dest/'native',plan['native'],dll)
    doc2=ezdxf.readfile(dest/'native/readback.dxf')
    report=dict(case=dest.name,profile=plan['profile'],layer=layer,removed_mm=path.length,
                displacement_paper_mm=[1.7,-.83],bounds_paper_mm=[q/paper for q in path.bounds],
                faulty_dwg=digest(dest/'native/sheet.dwg'),faulty_pdf=digest(dest/'native/sheet.pdf'),
                original_dwg=digest(source/'native/sheet.dwg'))
    try:check_geometry(plan,doc2)
    except ValueError as exc:report['geometry']=str(exc)
    report['plot']=plotted(dest/'native/sheet.pdf',plan)
    require(old==digest(original),'CHANGED_INPUT')
    write(dest/'rejection.json',report)
    print(dest.name,report.get('geometry','MISS'),report['plot']['failures'],flush=True)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('drawings',type=Path,help='build output containing original draft.dxf files')
    p.add_argument('dll',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    sources=sorted(a.drawings.glob('*_B/1/draft.dxf'))
    require(sources,'NO_B_REVISION')
    a.out.mkdir(parents=True)
    with ThreadPoolExecutor(2) as pool:
        rows=list(pool.map(lambda src:test(src.parent,a.out/src.parent.parent.name,a.dll),sources))
    write(a.out/'results.json',rows)
    require(all('UNMATCHED' in r.get('geometry','') and r['plot']['failures'] for r in rows),'MISSED_FAULT')
if __name__=='__main__':main()
