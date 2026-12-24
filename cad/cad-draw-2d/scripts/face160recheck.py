"""Replay the 1.5.9 pending-face corpus from a trusted local STEP library.
No drawing session or network is required. Does not write files or use the drawing recipe for geometric truth.
"""
import argparse,csv,re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from face160check import check,read,require,sha
from draft_check import check_page
from legibility157 import analyze

def one(args):
    out,inputs,faultdir,c=args
    k=c['id']
    require(re.fullmatch(r'[A-Za-z][A-Za-z_0-9-]*',k),'CASE_ID')
    folder=out/'cases'/k;source=inputs/(k+'.step');prior=folder/'machining159.json'
    require(sha(prior)==c['prior_sha256'] and sha(source)==c['step_sha256'],'SOURCE_PAIR')
    loc=folder/'native';stored=read(folder/'checks.json')
    for field,name in [('dwg_hash','sheet.dwg'),('pdf_hash','sheet.pdf'),('readback_hash','readback.dxf')]:
        require(sha(loc/name)==stored[field],'CHANGED_DRAWING '+k)
    audit=check(source,c['profile'],[folder],prior)
    require(audit==read(folder/'face-audit.json'),'REPORT_DRIFT '+k)
    require(not analyze(folder)['flags'],'READABILITY '+k)
    # Separate transfer test. It is never the geometric reference for check().
    page=check_page(loc,read(folder/'proof.json'),True)
    require(page['dimensions']==audit['dimensions'] and not page['plot']['failures'],'PLOT '+k)
    if faultdir is not None:
        bad=faultdir/k;f=c['fault']
        require(f['case']==k and f['original_sha256']==stored['dwg_hash'] and
                f['fault_sha256']==sha(bad/'native/sheet.dwg'),'FAULT_ID')
        try:check(source,c['profile'],[bad],prior)
        except ValueError as e:require(str(e)==f['reason'],'FAULT_REASON')
        else:raise ValueError('MISSED_FAULT '+k)
    return [(k,t['face'],t['evidence'],t['kind']) for t in audit['rows']]

def run(out,inputs,faultdir=None,workers=2):
    cases=read(out/'cases.json')
    require(len(cases)==len({c['profile'] for c in cases})==7,'PROFILE_MATRIX')
    with ProcessPoolExecutor(workers) as pool:
        rows=[row for group in pool.map(one,[(out,inputs,faultdir,c) for c in cases]) for row in group]
    with (out/'faces.csv').open(encoding='utf-8-sig',newline='') as fp:
        actual=[(t['id'],int(t['face']),t['evidence'],t['kind']) for t in csv.DictReader(fp)]
    data=read(out/'validation.json')
    require(rows==actual and len(rows)==data['count']==len({r[:2] for r in rows})==693,'ALL_ORIGINAL_FACES')
    counts=Counter(t[2] for t in rows)
    require(all(counts[k]==data[k] for k in ('analytic','sampled','trim_review')) and not data['approved'],'TOTALS')
    print('Cases',len(cases),'faces',len(rows),'evidence',dict(counts),'faults',len(cases) if faultdir else 'not replayed')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('results',type=Path);p.add_argument('sources',type=Path)
    p.add_argument('--faults',type=Path);p.add_argument('--workers',type=int,default=2,choices=(1,2,3))
    a=p.parse_args();run(a.results,a.sources,a.faults,a.workers)
