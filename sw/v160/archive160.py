from sw_check160 import *
from iso160 import exchange
import shutil
def controls(spec,folder,exchange_path):
    records=[];row=read(folder/'assembly.json')
    def reject(label,f):
        try:f()
        except ValueError as e:
            check(str(e).startswith(label),'DIFFERENT_REASON '+str(e));records.append(label);return
        raise ValueError('FALSE_NEGATIVE '+label)
    for field,change,reason in [('fixedPlacement',True,'FIXED_DEPENDENT'),('status',4,'CONSTRAINT_STATE'),('relations',[],'MATE_SET')]:
        q=copy.deepcopy(row)
        next(r for r in q if not r['fixedPlacement'])[field]=change
        reject(reason,lambda:relations(q,spec))
    doc=ezdxf.readfile(exchange_path)
    h=hatch_rows(doc,read(folder/'views.json')['views'][0],25.4 if spec['profile']=='US-M' else 1.)
    reject('MISSING_HATCH',lambda:validate_pattern(h[:-1],spec['rings']))
    for mode in ('same','swap','stale'):
        t=copy.deepcopy(h)
        if mode=='same':
            for r in t:r['angle']=45
        elif mode=='swap':t[0]['angle'],t[1]['angle']=t[1]['angle'],t[0]['angle']
        else:t[1]['outer']+=.2
        reject('HATCH_ANGLE' if mode!='stale' else 'MATERIAL_BOUNDARY',lambda:validate_pattern(t,spec['rings']))
    return records

def run(work,dest):
    dest.mkdir(exist_ok=True,parents=True)
    directory=work/'formal'
    source_file=work/'candidates/FC467.step'
    records=[]
    for spec in read(directory/'jobs.json'):
        name=spec['name'];home=work/'cold/run'/name;to=dest/'models'/name
        to.mkdir(exist_ok=True,parents=True)
        for src in home.iterdir():
            if src.name=='sheet.dxf':continue
            if src.is_file():shutil.copyfile(src,to/src.name)
        for src in home.glob('*.SLD*'):
            check(sha(src)==sha(work/'batch/run'/name/src.name),'COLD_ALTERED')
        target=to/'exchange.dxf';raw=profile(source_file,spec)
        view=read(home/'views.json')['views'][2]
        differences=exchange(home/'sheet.dxf',target,raw,view)
        check(len(differences)==4,'UNEXPECTED_REPAIRS')
        verified=verify_profile(to,spec,source_file,True,target)
        verified.update(original_dxf='HOLD',hq_dxf='HOLD',corrected='REVIEW',corrections=differences,
            native_hash=sha(home/'sheet.dxf'),hq_hash=sha(work/'hires/run'/name/'hq.dxf'),
            controls=controls(spec,home,target))
        subprocess.run(['pdftoppm','-scale-to','2480','-png','-singlefile',to/'sheet.pdf',to/'preview'],capture_output=True,check=True)
        records.append(verified)
        print(name,verified['angles_pdf'],flush=True)
    conflict=read(work/'lab/conflict/NestCN/negative.json')
    check(conflict['conflictStatus']==5 and 4 in conflict['states'],'OVERCONSTRAINT')
    collision=interference(source(work/'lab/overlap/NestCN/interference.step'))
    check(len(collision)==1 and abs(collision[0][2]-14*math.pi)<.0001,'INTERFERENCE_CHECK')
    aux=read(work/'pulley/first.json')[0];ref=profile(work/'candidates/FC2890.step',aux)
    folder=work/'lab/registered/PulleyCN'
    relations(read(folder/'assembly.json'),aux)
    spare=solids_ok(ref,source(folder/'assembly.step'))
    new=work/'pulleycold2/run/PulleyCN'
    relations(read(new/'assembly.json'),aux)
    check(solids_ok(ref,source(new/'assembly.step'))==spare,'REOPEN_CHANGED')
    shutil.copytree(new,dest/'PulleyCN')
    target=dest/'control';target.mkdir(exist_ok=True)
    shutil.copyfile(work/'lab/overlap/NestCN/interference.step',target/'interference.step')
    shutil.copyfile(work/'lab/conflict/NestCN/negative.json',target/'overconstraint.json')
    subprocess.run(['pdftoppm','-scale-to','1280','-singlefile','-png',dest/'models/NestCN/sheet.pdf',dest/'preview'],capture_output=True,check=True)
    report=dict(version='1.6.0-local',approved=False,items=records,overconstraint=conflict,overlap=collision,registered_pulley_delta=spare)
    (dest/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),'utf8')
    for k in ['FC467','FC2890']:shutil.copyfile(work/'candidates'/(k+'.json'),dest/(k+'.json'))
    page=Path(__file__).with_name('gallery.html').read_text('utf8')
    (dest/'index.html').write_text(page.replace('__DATA__',json.dumps(records)),'utf8')
    print('REVIEW',len(records),flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
