"""Regression for archived local production samples and deliberate native faults.
No drawing models are shipped with source. Supply the local corpus and independent fault directory.
"""
from pathlib import Path
import json,sys,argparse
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
from audit156 import read,review,check_front,digest,must,poly,oracle156
import numpy as np,ezdxf,shapely as sh
EXPECT={'rear':'SECTION156_MISSING_REAR','arrow':'AUDIT156_ARROW_DIRECTION','section':'SECTION156_FILL_OR_ORIENTATION',
        'center':'AUDIT156_CENTER_CROSS','dimension':'OVERRIDE_OR_NONLINEAR_DIMENSION'}
def negative(step,good,wrong,row,expected):
    must(digest(step)==row['source_sha256'] and digest(good/'sheet.dwg')==row['original_dwg']
        and digest(good/'sheet.pdf')==row['original_pdf'] and digest(wrong/'sheet.dwg')==row['faulty_dwg']
        and digest(wrong/'sheet.pdf')==row['faulty_pdf'] and digest(wrong/'readback.dxf')==row['faulty_readback'],'FAULT_IDENTITY')
    try:check_front(step,wrong,expected['profile'],expected['angle'])
    except ValueError as e:
        must(str(e).startswith(EXPECT[row['kind']]),'WRONG_REJECTION '+str(e))
        return dict(case=row['case'],kind=row['kind'],reason=str(e),dwg_hash=row['faulty_dwg'])
    raise ValueError('FALSE_NEGATIVE '+str(row['case'])+' '+row['kind'])

def one(task):
    out,source,wrong,case,muts=task
    code=case['id'];folder=out/'cases'/code
    step=source/(code+'.step')
    must(digest(step)==case['sha256'],'SOURCE_CHANGED')
    t=review(step,folder,case['profile'],case['angle'])
    prev=read(folder/'audit.json')
    must(json.loads(json.dumps(t,allow_nan=False))==prev and read(folder/'status.json')['status']=='NATIVE_REVIEW','AUDIT_CHANGED '+code)
    bad=[]
    for m in muts:
        if m['case']==code:
            z=(wrong/m['rel']/'native').resolve()
            must(z.is_relative_to(wrong.resolve()),'BAD_FAULT_PATH')
            bad.append(negative(step,folder/'1/native',z,m,case))
    return dict(id=code,bad=bad,drawings=t['pages'],dimensions=t['all_dimensions'],centres=t['centres'],
                detail_groups=t['details']['groups'],rear_mm=t['section']['rear_mm'],samples=t['print_samples'])
def plate(step,f,origin):
    """Probe actual A–A at the specified Y -37, regardless of legend or edition."""
    d=ezdxf.readfile(f);m=d.modelspace()
    boundary=[sh.Polygon(np.array(e.paths[0].vertices)[:,:2]-origin) for e in m.query('HATCH')]
    lines=[sh.LineString(poly(e)-origin) for e in m if e.dxf.layer.startswith('V04')]
    a=sh.union_all(boundary);visible=sh.union_all(lines)
    try:state=oracle156.check(step,np.eye(3),-37.,a,visible)
    except ValueError as exc:state={'issue':str(exc)}
    spans=[]
    for z,r in [(0,9),(-6,5),(-18,5)]:
        for x in [-64,64]:
            seg=sh.LineString([(x-r,z),(x+r,z)])
            gap=seg.difference(visible.buffer(.001)).length
            spans.append(dict(x=x,z=z,length=2*r,covered=gap<.01))
    return dict(proof=state,spans=spans,area=a.area)
def run(root,source,wrong,jobs=3):
    cases=read(root/'samples.json')
    faults=read(wrong/'selected.json')
    must(len(cases)==len({c['sha256'] for c in cases}) and len({c['profile'] for c in cases if c.get('repo')})==7,'CASE_SET')
    must(len(faults)==26 and len({f['faulty_dwg'] for f in faults})==26,'FAULT_SET')
    with ProcessPoolExecutor(jobs) as pool:
        rows=list(pool.map(one,[(root,source,wrong,c,faults) for c in cases]))
    found=[m for x in rows for m in x['bad']]
    must(len(found)==len(faults),'MISSING_TRIAL')
    totals={k:sum(r[k] for r in rows) for k in ('drawings','dimensions','centres','detail_groups','samples')}
    step=source/'BridgeCN_B.step'
    old=plate(step,root/'prior/BridgeCN_B.dxf',[198,185])
    current=plate(step,root/'cases/BridgeCN_B/1/native/readback.dxf',[99*2,97*2+(18+12)/2])
    must('issue' in old['proof'] and 'issue' not in current['proof'] and not any(s['covered'] for s in old['spans']) and all(s['covered'] for s in current['spans']),'PLATE_REGRESSION')
    must(abs(current['area']-2424.)<.001 and abs(current['proof']['rear_mm']-76)<.01,'ANALYTIC_EXPECTATION')
    return dict(version='1.5.6-local',status='REVIEW',approved=False,totals=totals,wrong=len(found),cases=rows,plate=dict(previous=old,current=current))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('results',type=Path);p.add_argument('sources',type=Path);p.add_argument('quarantine',type=Path)
    p.add_argument('--workers',type=int,choices=[1,2,3,4],default=3)
    p.add_argument('--record',action='store_true')
    a=p.parse_args();data=run(a.results,a.sources,a.quarantine,a.workers);dest=a.results/'validation.json'
    if a.record:
        with dest.open('x',encoding='utf8') as fp:json.dump(data,fp,ensure_ascii=False,indent=1,allow_nan=False)
    else:must(data==read(dest),'REPORT_CHANGED')
    print(data['totals'],data['wrong'],'faults blocked')
