"""Offline recomputation of 1.5.6 evidence. No CAD session and no write access to models."""
from pathlib import Path
import json,sys,math,hashlib
from requirements155 import read_jobs,require
from audit155 import swcheck,audit_cad,challenges
from reference155 import read,save,sha

def relocated(model,folder):
    src=read(model/'model.json');m=read(folder/'model.json')
    error=abs(src['volume']-m['volume'])
    require(math.isclose(src['volume'],m['volume'],abs_tol=1.e-7,rel_tol=1.e-12),'VOLUME_AFTER_REOPEN')
    require(set(src)==set(m) and all(src[k]==m[k] for k in m if k!='volume'),'NATIVE_TREE_CHANGE')
    first=read(model/'views.json');other=read(folder/'views.json')
    require(all(first[k]==other[k] for k in ('projection','profile','unit','part','properties')),'SHEET_LINK_CHANGE')
    for a,b in zip(first['views'],other['views'],strict=True):
        require(all(a[k]==b[k] for k in ('scale','orientation','configuration','mode')),'VIEW_CONFIG')
        for k in ('transform','position','outline'):
            require(all(abs(x-y)<.000001 for x,y in zip(a[k],b[k],strict=True)),'VIEW_GEOMETRY')
    return error

def one(info):
    root,job,index=info;state=job['states'][index]
    name=job['id']+('_B' if index else '_A')
    model=root/'models'/name;cad=root/'drawings'/name
    result=swcheck(job,state,model)
    info=dict(name=name,family=job['family'],profile=job['profile'],projection=job['projection'],sw=result)
    if (root/'relocated'/name).exists():info['relocation_mm3']=relocated(model,root/'relocated'/name)
    info['cad']=audit_cad(job,state,cad,model)
    info['faults']=challenges(job,state,model,cad)
    return info

def verify(root,generate=False,workers=1):
    root=Path(root).resolve()
    jobs=read_jobs(root/'mechanical.txt')
    require(jobs==read(root/'jobs.json'),'SPEC_CHANGED')
    run=[(root,job,i) for job in jobs for i,s in enumerate(job['states'])]
    if workers>1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(workers) as pool:rows=list(pool.map(one,run))
    else:rows=[one(t) for t in run]
    for job in jobs:
        if len(job['states'])==2:
            a,b=[next(t for t in rows if t['name']==job['id']+q) for q in ('_A','_B')]
            require(a['sw']['features']==b['sw']['features'],'EDIT_HISTORY_DRIFT')
            require(read(root/'models'/a['name']/'model.json')['dimensions']!=read(root/'models'/b['name']/'model.json')['dimensions'],'EDIT_MISSING')
    totals=dict(jobs=len(jobs),models=len(rows),profiles=len(set(j['profile'] for j in jobs)),relocated=sum('relocation_mm3' in a for a in rows),
                orthographic=len(rows)*3,negative=sum(len(a['faults']) for a in rows))
    for c,ts in [('cad',['pages','segments','dimensions','entities','views','visible_samples']),('sw',['sketches','equations','driver_count','visible_samples'])]:
        for t in ts:totals[c+'_'+t]=sum(a[c][t] for a in rows)
    for c,ts in [('cad',['max_bore_error_mm']),('sw',['max_driver_error_mm','missing_mm3','extra_mm3'])]:
        for t in ts:totals[t]=max(a[c][t] for a in rows)
    data=dict(version='1.5.6-local',status='REVIEW',certified=False,totals=totals,cases=rows)
    if generate:save(root/'validation.json',data)
    else:
        previous=read(root/'validation.json')
        require(previous['version']==data['version'],'RESULT_VERSION')
        require(previous['totals'].keys()==totals.keys() and previous['status']=='REVIEW' and not previous['certified'],'RESULT_STRUCTURE')
        for k,v in totals.items():
            require(math.isclose(v,previous['totals'][k],rel_tol=1.e-10,abs_tol=1.e-8),'TOTAL_'+k)
        for x,y in zip(rows,previous['cases'],strict=True):
            require(x.keys()==y.keys() and all(x[k]==y[k] for k in x if k!='sw'),'REPORT_DETAIL')
            require(x['sw'].keys()==y['sw'].keys(),'SW_RECORD')
            for k,v in x['sw'].items():
                prev=y['sw'][k]
                require(math.isclose(v,prev,rel_tol=1.e-10,abs_tol=1.e-8) if isinstance(v,float) else v==prev,'SW_FIELD '+k)
    print(json.dumps(totals,ensure_ascii=False),flush=True)
    return data
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path);parser.add_argument('--workers',type=int,choices=(1,2,3,4),default=1)
    a=parser.parse_args();verify(a.root,workers=a.workers)
