"""Assemble and independently replay the local SolidWorks 1.5.9 study."""
from sw_verify159 import *
import shutil,subprocess,time


def event_stream(spec,base):
    stream=read(base/'events.json')
    check([e['notice'] for e in stream]==list(range(1,len(stream)+1)),'NOTICES')
    check([e['pitch'] for e in stream if not e['duplicate']]==spec['design']['x_pitch_mm'],'LOST_STATE')
    if spec['live']:
        check(len(stream)==4 and stream[3]['duplicate'] and stream[3]['pitch']==stream[2]['pitch'],'DUPLICATE_SAVE')
    else:check(len(stream)==1,'EVENT_COUNT')
    return stream


def native_files(root):
    return {p.name:sha(p) for p in root.glob('*.SLD*') if not p.name.startswith('~')}


def proof(task):
    spec,base,cold,stage,until=task
    name=spec['name']
    origin=base/name;archive=cold/name
    result=dict(name=name,profile=spec['profile'],events=event_stream(spec,origin),states=[])
    for i,pitch in enumerate(spec['design']['x_pitch_mm']):
        tag='R%02d'%i;raw=origin/tag;final=archive/tag
        live=audit(raw,spec,pitch) if stage else None
        if stage:
            while not (final/'assembly.step').is_file() and time.time()<until:time.sleep(2)
            check((final/'assembly.step').is_file(),'COLD_STEP_MISSING')
            time.sleep(.5)
        files=native_files(final)
        check(len(files)==10 and files==native_files(raw),'NATIVE_REVISION')
        tested=audit(final,spec,pitch,True,True)
        if live:
            for key in ['volume','diameter','cutDepth','pitch']:
                check(abs(tested[key]-live[key])<1e-5,'REOPEN_CHANGED')
            check(tested['edges']==live['edges'],'DRAWING_REFRESH_LOSS')
            where=stage/'models'/name/tag
            where.mkdir(parents=True,exist_ok=False)
            for fn in list(files)+['views.json','assembly.json','sheet.dxf','sheet.pdf','assembly.step']:
                shutil.copyfile(final/fn,where/fn)
            shutil.copyfile(origin/'events.json',where.parent/'events.json')
            subprocess.run(['pdftoppm','-png','-singlefile','-scale-to','2880',where/'sheet.pdf',where/'preview'],check=True,capture_output=True,timeout=45)
        tested.update(tag=tag,native=files,dxf=sha(final/'sheet.dxf'),pdf=sha(final/'sheet.pdf'),step=sha(final/'assembly.step'))
        result['states'].append(tested)
        print(name,tag,'PASS',tested['max_delta_mm3'],flush=True)
    if spec['live']:
        a,b,c=result['states']
        check(abs(a['volume']-c['volume'])<.00001 and abs(a['volume']-b['volume'])>100,'ROLLBACK')
        check(a['native'][name+'.SLDDRW']!=b['native'][name+'.SLDDRW'],'DRAWING_STALE')
    return result


def physical(path):
    spec=jobs()[0]
    actual=read_step(path/'assembly.step')
    collisions=interference(actual)
    check(len(collisions)==16,'EXPECTED_INTERFERENCE')
    expected=math.pi*((7.2**2-7**2)*36+(7.2**2-6.6**2)*2)
    measured=sum(t[2] for t in collisions)
    check(abs(expected-measured)<.001,'OVERLAP_VOLUME')
    try:verify_solids(reference(spec,90),actual)
    except ValueError as e:
        check('OCCURRENCE_GEOMETRY Pin' in str(e),'UNRELATED_FAULT '+str(e))
        return dict(reason=str(e),pairs=len(collisions),volume=measured,expected=expected,sha=sha(path/'assembly.step'))
    raise ValueError('MISSED_PIN_FAULT')


def process(root,work=None):
    if work:
        root.mkdir(parents=True,exist_ok=False)
        live=work/'delta/run';final=work/'cold/run'
        check(read(work/'jobs.json')==jobs(),'TEST_INPUT')
        shutil.copyfile(work/'jobs.json',root/'jobs.json')
    else:
        live=final=root/'models'
        check(read(root/'jobs.json')==jobs(),'REPLAY_INPUT')
    until=time.time()+250
    tasks=[(spec,live,final,root if work else None,until) for spec in jobs()]
    with ProcessPoolExecutor(2) as pool:items=list(pool.map(proof,tasks))
    fault=work/'fault/run/CN159/R00' if work else root/'control'
    if work:
        while not (fault/'assembly.step').is_file() and time.time()<until:time.sleep(2)
        time.sleep(.6)
        (root/'control').mkdir()
        for filename in ['views.json','assembly.json','sheet.pdf','sheet.dxf','assembly.step']:
            shutil.copyfile(fault/filename,root/'control'/filename)
    test=physical(root/'control')
    shots=[s for a in items for s in a['states']]
    summary=dict(profiles=len(items),states=len(shots),dynamic=sum(len(a['events'])>1 for a in items),
                 saves=sum(len(a['events']) for a in items),duplicates=sum(e['duplicate'] for a in items for e in a['events']),
                 printed=sum(t['printed'] for t in shots),edges=sum(sum(t['edges']) for t in shots),
                 checks=sum(len(t['controls']) for t in shots),max_delta_mm3=max(t['max_delta_mm3'] for t in shots))
    record=dict(version='1.5.9-local',status='REVIEW',approved=False,summary=summary,items=items,fault=test)
    if work:
        (root/'validation.json').write_text(json.dumps(record,ensure_ascii=False,indent=1),'utf8')
        page=Path(__file__).with_name('gallery.html').read_text('utf8')
        (root/'index.html').write_text(page.replace('__DATA__',json.dumps(record,ensure_ascii=False).replace('<',r'\u003c')),'utf8')
    else:check(record==read(root/'validation.json'),'REPLAY_CHANGED')
    print(summary,test,flush=True)
if __name__=='__main__':process(*map(Path,sys.argv[1:]))
