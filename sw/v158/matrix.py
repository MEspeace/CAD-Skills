"""Cold-open, real fault, rollback and immutable snapshot checks for SW 1.5.8."""
import sys,shutil,json,subprocess,statistics,re,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from accept158 import *
from sw_plan158 import prepare
from collections import defaultdict
def pixels(pdf):
    return hashlib.sha256(subprocess.run(['pdftoppm','-r','254','-singlefile','-gray',str(pdf)],capture_output=True,check=True,timeout=90).stdout).hexdigest()
def cleaned(p,q):
    if p.suffix.lower()=='.pdf':
        raw=p.read_bytes()
        # Keep PDF object offsets, stream lengths and escapes intact. Only the known author
        # fields in the SW 2025 serializer are eligible. Reject unfamiliar output layouts.
        def clean(m):
            body=m.group(2)
            if b'<' in body or b'\r' in body or b'\n' in body:raise ValueError('Unexpected author format')
            label=b'Mechanical Studio'
            return m.group(1)+label[:len(body)].ljust(len(body),b' ')+m.group(3)
        for regex in [rb'(<dc:creator>\s*<rdf:Seq>\s*<rdf:li>)([^<]*)(</rdf:li>)',
                      rb'(/Author\()([^\r\n]{0,256}?)(\)/CreationDate)']:
            raw,n=re.subn(regex,clean,raw)
            if n!=1:raise ValueError('Unrecognized SW PDF author record')
        q.write_bytes(raw)
        if pixels(p)!=pixels(q):raise ValueError('Plot changed during metadata cleanup')

    elif p.suffix.lower()=='.dxf':
        raw,n=re.subn(rb'(\$LASTSAVEDBY\r?\n\s*1\r?\n)[^\r\n]*',rb'\1Studio',p.read_bytes())
        if n!=1:raise ValueError('Unrecognized DXF last editor record')
        q.write_bytes(raw)
    else:shutil.copyfile(p,q)

def fault_trials(j,t,home):
    baseline=read(home/'views.json');unit=25.4 if j['profile']=='US-M' else 1.
    row=baseline['views'];rates=[]
    def fail(label,fn,expected):
        try:fn()
        except ValueError as e:
            check(expected in str(e),'unrelated failure '+str(e));rates.append(dict(test=label,reason=str(e)[:150]));return
        raise ValueError('missed '+label)
    doc=ezdxf.readfile(home/'sheet.dxf')
    def fields(tag,key,val,reason):
        q=copy.deepcopy(baseline)
        a=next(d for v in q['views'] for d in v['dimensions'] if d['id'].startswith('Thickness@'))
        a[key]=val
        fail(tag,lambda:dimensions(q,j,j['id'],unit>1,doc,t,j['editDia']),reason)
    fields('stale display','txt',['999.99'],'STALE_DISPLAY')
    fields('old model value','linkedMM',j['thick'],'PARAMETER_VALUE')
    fields('override','manual',True,'UNLINKED_OR_OVERRIDE')
    fields('lost link','dangling',True,'UNLINKED_OR_OVERRIDE')
    fields('unit change','unitCode',0 if unit>1 else 3,'OVERRIDDEN_UNIT')
    # Keep the parent view and the native B detail separately accountable.
    scale=copy.deepcopy(baseline);scale['views'][5]['scale']*=1.01
    fail('wrong detail scale',lambda:split_index(doc,scale,j),'DETAIL_SCALE')
    p=copy.deepcopy(j);p['detail']['center'][0]+=1
    fail('displaced detail index',lambda:split_index(doc,baseline,p),'INDEX_RING_OR_LABEL')
    split_index(doc,baseline,j)
    arrows=copy.deepcopy(baseline);arrows['views'][4]['section']['arrows'][1]-=1
    fail('cut direction',lambda:arrow_check(arrows,doc,unit,j['level']),'ARROW_DIRECTION')
    for e in arrow_check(baseline,doc,unit,j['level']):doc.modelspace().unlink_entity(e)
    geometry=decompose(doc,row)
    for i in [0,1,2,4,5]:
        base=geometry[i][0];length=len(base)
        long=max(base,key=lambda a:a.length)
        changed=list(base);changed.remove(long)
        require(len(changed)==length-1,'lost edge experiment')
        # Use the independently checked nominal paths as ground truth per edge operation.
        fail('dropped path '+str(i),lambda:require(not gaps([long],changed)[1],'MISSING_PATH'),'MISSING_PATH')
    extra=sh.LineString([(0.,0.),(2.,5.)])
    unknown=[extra]+geometry[5][0]
    fail('extra detail path',lambda:require(not gaps(unknown,geometry[5][0])[1],'EXTRA_DETAIL'),'EXTRA_DETAIL')
    return rates
def event_checks(job,rows):
    base=job['holes'][0]['diameter'] if job['holes'] else 0.
    require(rows['saves']==4 and len(rows['events'])==4 and rows['duplicates']==1 and len(rows['stream'])==3,'DUPLICATE_OR_LOST_EVENT')
    for i,row in enumerate(rows['stream']):
        goal=job['edit'] if i==1 else job['thick']
        dia=job['editDia'] if i==1 else base
        require(row['save']==i+1 and row['token']=='R%02d'%i and row['latencyMs']>=350 and row['doneMs']>=row['latencyMs'],'EVENT_ORDER')
        require(abs(row['thickness']-goal)<1.e-6 and abs(row['diameter']-dia)<1e-6,'EDIT_OR_ROLLBACK')
    require(len({r['drawingHash'] for r in rows['stream']})==3,'REUSED_DRAWING')
def verify_job(task):
    root,folder,job,work=task
    name=job['id'];step=folder/(name+'.step');base=root/'models'/name
    plan=prepare(step,job['profile'])
    check(job==plan,'RECOGNITION_CHANGED')
    events=read(base/'events.json');event_checks(job,events)
    shots=[];proof=[]
    for i,row in enumerate(events['stream']):
        tag=row['token'];path=base/tag;t=row['thickness']
        check(sha(path/(name+'.SLDPRT')).upper()==row['partHash'] and sha(path/(name+'.SLDDRW')).upper()==row['drawingHash'],'ARTIFACT_CHANGED')
        evidence=figure(path,job,t,step)
        require(len(evidence['tree'])==2*(1+len(job['openings'])+len(set(h['diameter'] for h in job['holes']))),'TREE_MISSING')
        if work:
            before=work/('trial' if (work/'trial').exists() else 'trial3')/name/tag
            runtime=figure(before,job,t,step)
            require(runtime['tree']==evidence['tree'] and runtime['dimensions']==evidence['dimensions'],'REOPEN_CHANGED')
        evidence['files']={p.name:sha(p) for p in path.iterdir() if p.suffix.lower() in ['.step','.sldprt','.slddrw','.pdf','.dxf','.json']}
        require(len(evidence['files'])==6,'ARTIFACT_COUNT')
        shots.append(evidence)
        if i==1:
            proof=fault_trials(job,t,path)
            # Same degree of approximation is unacceptable after a changed thickness.
            try:match(solid(path/'body.step'),solid(base/'R00/body.step'))
            except ValueError as e:
                require('material changed' in str(e),'WRONG_CHANGE_CHECK')
                proof.append(dict(test='stale previous snapshot',reason='material changed'))
            else:raise ValueError('STALE_MODEL_PASSED')
    require(shots[0]['dimensions']==shots[2]['dimensions']!=shots[1]['dimensions'],'REBUILD_OR_ROLLBACK')
    require(shots[0]['tree']==shots[1]['tree']==shots[2]['tree'],'TREE_DRIFT')
    match(solid(base/'R00/body.step'),solid(base/'R02/body.step'))
    f=root/'faults'/name
    doc=ezdxf.readfile(f/'sheet.dxf');meta=read(f/'views.json')
    check(len(doc.modelspace().query('DIMENSION'))+1==len(shots[1]['dimensions']),'FAULT_DID_NOT_PERSIST')
    try:dimensions(meta,job,name,job['profile']=='US-M',doc,job['edit'],job['editDia'])
    except ValueError as e:
        check('INCOMPLETE_DIMENSIONS' in str(e),'UNEXPECTED_FAULT '+str(e));reason=str(e)
    else:raise ValueError('UNDETECTED HIDDEN DIMENSION')
    print(name,'validated',flush=True)
    return dict(id=name,source=job['sha256'],profile=job['profile'],states=shots,counterexamples=proof,realFault=reason,saves=events['saves'],times=[r['doneMs'] for r in events['stream']],fault_hash=sha(f/'sheet.dxf'))
def gather(work,source,dest):
    dest.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(work/'plan/jobs.json',dest/'jobs.json')
    jobs=read(dest/'jobs.json');facts=[]
    for j in jobs:
        k=j['id']
        if (source/(k+'.json')).is_file():
            file=read(source/(k+'.json'))
            if all(f in file for f in ('sha256','id','repo','url','file')) and file['sha256']==j['sha256'] and file['id']==k:facts.append({q:file[q] for q in ('id','repo','url','file','sha256','prior') if q in file})
        src=work/'move'/k;to=dest/'models'/k
        to.mkdir(parents=True);shutil.copyfile(src/'events.json',to/'events.json')
        for tag in ['R00','R01','R02']:
            out=to/tag;out.mkdir()
            for ext in ['.SLDPRT','.SLDDRW']:shutil.copyfile(src/tag/(k+ext),out/(k+ext))
            for file in ['body.step','views.json','sheet.dxf','sheet.pdf']:cleaned(work/'cold'/k/tag/file,out/file)
        lab=dest/'faults'/k;lab.mkdir(parents=True)
        for file in ['views.json','sheet.dxf','sheet.pdf']:cleaned(work/'fault'/k/'R01'/file,lab/file)
    save(dest/'sources.json',facts)
def verify(root,source,work=None):
    jobs=read(root/'jobs.json')
    with ProcessPoolExecutor(max_workers=3) as pool:items=list(pool.map(verify_job,[(root,source,j,work) for j in jobs]))
    times=[t for item in items for t in item['times']]
    states=[s for item in items for s in item['states']]
    info=dict(cases=len(items),profiles=len({j['profile'] for j in jobs}),pairs=len(states),events=sum(j['saves'] for j in items),skipped=len(jobs),
        changed_diameters=sum(bool(j['holes']) for j in jobs),projections=sum(s['projection'] for s in states),
        dim_count=sum(len(s['dimensions']) for s in states),center_count=sum(s['centers'] for s in states),
        printed_samples=sum(s['printed'] for s in states),physical_faults=len(items),in_memory=sum(len(t['counterexamples']) for t in items),
        median_export_ms=statistics.median(times),max_export_ms=max(times),max_missing_mm3=max(t['missing'] for t in states),max_extra_mm3=max(t['extra'] for t in states))
    data=dict(version='1.5.8-local',state='REVIEW',approved=False,summary=info,items=items)
    if work:save(root/'validation.json',data)
    else:check(read(root/'validation.json')==data,'VALIDATION_CHANGED')
    print(info)
if __name__=='__main__':
    source,dest=map(Path,sys.argv[1:3]);work=Path(sys.argv[3]) if len(sys.argv)>3 else None
    if work:gather(work,source,dest)
    verify(dest,source,work)
