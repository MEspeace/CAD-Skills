"""Reopen or generate two local, supplemental slot reviews with one isolated backend."""
from pathlib import Path
import sys,shutil,json,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
from slotcheck163 import verify,_planes,_actual_page,_ink
from slotcheck163draw import make
from native14 import digest
from detail158 import export
import ezdxf
SETS={'NVU320':('EN-M',[[[49],[21,51]],[[45],[22,47]]]),
      'NUM82':('DE-M',[[[249],[1,251]]])}
DATA=ROOT/'runs/1.6.3/coverage/slots'
SAMPLES=ROOT/'runs/1.6.0/samples'

def trial(path,key,groups,src):
    cuts=_planes(path,groups)
    out={}
    for kind in ('profile','duplicate','fill','centre','dimension'):
        d=ezdxf.readfile(src/'native/readback.dxf')
        m=d.modelspace()
        if kind=='profile':m.delete_entity(m.query('LWPOLYLINE[layer=="V01-CUT"]')[0])
        if kind=='duplicate':m.add_entity(m.query('LWPOLYLINE[layer=="V01-CUT"]')[0].copy())
        if kind=='fill':m.delete_entity(m.query('HATCH')[0])
        if kind=='centre':next(e for e in m.query('TEXT') if e.dxf.text.startswith('A    X')).dxf.text='A    X   91.25'
        if kind=='dimension':m.delete_entity(m.query('DIMENSION')[0])
        try:_actual_page(d,cuts,key,digest(path))
        except ValueError as exc:out[kind]=str(exc)
        else:raise ValueError('MISSED_'+kind)
    return out

def run(where,draw=False,deliver=None):
    if draw:where.mkdir(exist_ok=False,parents=True)
    reports={}
    for name,(key,groups) in SETS.items():
        step=SAMPLES/(name+'.step')
        src=where/name
        if draw:export(make(step,key,name),src,ROOT/'runs/1.5.7/bin/CadReview14.dll')
        if not src.exists() and where.resolve()==DATA.resolve():
            src=where/(('v4-' if name=='NVU320' else 'v3-')+name)
        report=verify(step,key,src,groups)
        report['memory_controls']=trial(step,key,groups,src)
        old=where/('v2-'+name)/'native/sheet.pdf'
        if old.is_file():
            try:_ink(old,report['sections'])
            except ValueError as exc:
                if str(exc)!='SLOT_VOID_INK':raise
                report['old_pdf_rejection']=str(exc)
            else:raise ValueError('MISSED_INK')
        report['files']={f:digest(src/'native'/f) for f in
                         ('sheet.dwg','sheet.pdf','sheet.png','readback.dxf','measured.json')}
        reports[name]=(src,report)
        print(name,report['dimensions'],report['ink'],report['memory_controls'],flush=True)
    if deliver is not None:
        deliver.mkdir(exist_ok=False,parents=True)
        for name,(src,report) in reports.items():
            target=deliver/name
            target.mkdir()
            for file,sha in report['files'].items():
                destination=target/file
                shutil.copy2(src/'native'/file,destination)
                if digest(destination)!=sha:raise ValueError('COPY')
            (target/'audit.json').write_text(json.dumps(report,indent=1,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    return reports

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('where',nargs='?',type=Path,default=DATA)
    p.add_argument('--draw',action='store_true')
    p.add_argument('--deliver',type=Path)
    a=p.parse_args();run(a.where,a.draw,a.deliver)
