"""Offline 1.5.7 replay with original STEP, independent job inputs and optional isolated wrong copies."""
from pathlib import Path
import json,sys,argparse
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from challenge157 import test_wrong,controls
from audit157 import review,read,digest,need

def check_case(arg):
    folder,source,fault,case,full=arg
    k=case['id'];src=source/(k+'.step');good=folder/'cases'/k
    req=case['route'];key=case['profile'];angle=case['projection']
    need(digest(src)==req['source']==case['sha256'] and read(good/'route.json')==req,'INPUT_CHANGED')
    need(read(good/'status.json')['status']=='NATIVE_REVIEW','UNFINISHED')
    evidence=review(src,good,key,angle,req)
    need(evidence['solids']==read(good/'status.json')['solids'],'BODY_COUNT')
    negative=[]
    if fault is not None:
        for test in case['trials']:
            bad=fault/k/test
            row=test_wrong(src,good,req,key,angle,bad)
            need(row['kind']==test and row['case']==k,'TRIAL_ID')
            negative.append(row)
    standard=controls(src,good,req,key,angle) if full else None
    return dict(id=k,audit=evidence,physical=negative,controls=standard)
def run(root,source,fault,workers,full):
    cases=read(root/'samples.json')
    need(len({c['sha256'] for c in cases})==len(cases),'REPEAT_SAMPLE')
    need(len(set((x['profile'],x['kind']) for x in cases))==14,'INCOMPLETE_MATRIX')
    jobs=[(root,source,fault,c,full) for c in cases]
    with ProcessPoolExecutor(workers) as pool:allrows=list(pool.map(check_case,jobs))
    expected=read(root/'validation.json')
    for row,old in zip(allrows,expected['cases'],strict=True):
        need(row['id']==old['id'],'CASE_ORDER')
        now=row['audit']
        for v in ('section','bands','views','surface','native_dimensions','centres','print_samples','solids','source_sha256','sizes','assembly'):
            need(now.get(v)==old['audit'].get(v),'DIFFERENCE '+row['id']+' '+v)
        if full:need(row['controls']==old['controls'],'CONTROL_RESULT '+row['id'])
        if fault:need(row['physical']==old['physical'],'FAULT_RESULT '+row['id'])
    print('verified',len(allrows),'cases',sum(len(t['physical']) for t in allrows),'native faults')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('results',type=Path);p.add_argument('samples',type=Path)
    p.add_argument('--faults',type=Path);p.add_argument('--controls',action='store_true')
    p.add_argument('--workers',type=int,choices=range(1,5),default=2)
    a=p.parse_args();run(a.results,a.samples,a.faults,a.workers,a.controls)
