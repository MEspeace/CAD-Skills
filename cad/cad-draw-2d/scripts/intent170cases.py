"""Rehearse the two observers in separate Python processes, without authoring data.
Run this file once with 'model', then once with 'drawing'. No CAD session is started.
"""
import argparse,json,hashlib,sys,tempfile,shutil
from pathlib import Path
from intent170 import read_source,model,drawing

def require(flag,why):
    if not flag:raise ValueError('INTENT170_CASE_'+why)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run(root,lane):
    observed=[]
    audit=model if lane=='model' else drawing
    forbidden=('brief161parse','brief161model','brief161draw','projection170','brief161check')
    forbidden+=(('ezdxf','intent170drawing') if lane=='model' else ('OCP','intent170model'))
    cases=('CN','ISO','EN','DE','UK','US','JP')
    sandbox=root/'1.7.0/intent'
    sandbox.mkdir(parents=True,exist_ok=True)
    for case in ('old','good','coherent'):
        for k in cases:
            profile=k+'-M';projection='third' if k in ('UK','US','JP') else 'first'
            base=root/'1.6.1/brief/final'/k if case=='old' else root/'1.7.0'/case/k
            src=base/'request.txt' if case=='old' else root/'1.7.0/requests'/(k+'.txt')
            text=src.read_text(encoding='utf-8-sig').strip()
            required=read_source(text,profile,projection)
            files=['plate.step'] if lane=='model' else ['page/native/readback.dxf','page/native/measured.json']
            source_hashes={name:sha(base/name) for name in files}
            with tempfile.TemporaryDirectory(dir=sandbox) as temp:
                fixture=Path(temp)
                for name in files:
                    target=fixture/name
                    target.parent.mkdir(exist_ok=True,parents=True)
                    shutil.copyfile(base/name,target)
                path=fixture/('plate.step' if lane=='model' else 'page')
                rejection=None
                if case=='coherent':
                    changed=(base/'request.txt').read_text(encoding='utf-8-sig').strip()
                    require(changed!=text,'FAULT_NOT_INJECTED')
                    # First check against the original requirements. The alternative
                    # text is used only for a clean positive control afterwards.
                    try:audit(text,path,profile,projection)
                    except ValueError as exc:
                        rejection=str(exc)
                        require(rejection.startswith('INTENT170_'+('3D_' if lane=='model' else '2D_')),'INFRA_FAILURE')
                    else:raise ValueError('MISSED_ORIGINAL_REQUIREMENT_'+k)
                    result=audit(changed,path,profile,projection)
                else:
                    result=audit(text,path,profile,projection)
                    require(required['request_sha256']==result['request_sha256'],'CLAUSE')
                require(result['status']=='REVIEW' and not result['approved'],'DISPOSITION')
                if lane=='drawing':require(result['revision']==('1.6.1' if case=='old' else '1.7.0'),'REVISION')
                require({p.relative_to(fixture).as_posix():sha(p) for p in fixture.rglob('*') if p.is_file()}
                        ==source_hashes,'MUTATION')
                observed.append(dict(case=case,profile=profile,original=required['request_sha256'],
                                     original_rejection=rejection,accepted=result))
    modules={s.split('.')[0] for s in sys.modules}
    require(not modules.intersection(forbidden),'IMPORT_LEAK')
    return dict(lane=lane,approved=False,observed=observed,isolated=True,
                accepted=len(observed),rejected=sum(bool(r['original_rejection']) for r in observed))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('runs',type=Path);p.add_argument('lane',choices=('drawing','model'))
    p.add_argument('output',type=Path);p.add_argument('--record',action='store_true')
    a=p.parse_args();result=run(a.runs.resolve(),a.lane)
    if a.record:
        with a.output.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=1)
    else:
        require(json.loads(a.output.read_text(encoding='utf8'))==result,'RESULT_MISMATCH')
    print(a.lane,result['accepted'],result['rejected'],[x['original_rejection'] for x in result['observed'][-7:]])
