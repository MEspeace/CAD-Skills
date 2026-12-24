"""Host-only, opt-in refinement of one controlled 1.8.1 native candidate. Does not change source files."""
from pathlib import Path
import json,os,sys,subprocess,shutil,argparse,re
from verify182 import ROOT,read,sha,check,single,local,same,assembly_pose,nominal_or_shifted,validate_assembly,validate_panels
from ledger182 import run as ledger
from views182 import convert
HERE=Path(__file__).resolve().parent
def save(p,obj):
    with p.open('x',encoding='utf8') as f:json.dump(obj,f,indent=1,allow_nan=False,ensure_ascii=False)
def refine(source,plan_file,native,out,bin_dir,probe=False):
    source=Path(source).resolve(strict=True);plan_file=Path(plan_file).resolve(strict=True);native=Path(native).resolve(strict=True)
    out=Path(out).resolve();bin_dir=Path(bin_dir).resolve(strict=True)
    plan=read(plan_file)
    check(plan['schema']=='step-tree/1' and sha(source)==plan['source'],'STEP or plan changed')
    check(plan['profile']=='CN-M' and plan['projection']=='first' and plan['units']=='mm','only calibrated CN-M first-angle candidate')
    check(not out.exists() and native not in out.parents,'fresh separate output')
    parts=plan['parts'];is_pair=len(parts)>1
    check(parts and (is_pair or parts[0]['kind']=='profile'),'unsupported candidate')
    tag=plan['id'] if is_pair else parts[0]['id']
    check(all(re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,30}',t) for t in [plan['id'],tag,*[p['id'] for p in parts]]),'ids')
    if is_pair:
        check(parts[0]['kind']=='plate' and all(q['kind'] in ('sleeve','pin') for q in parts[1:]),'unsupported assembly')
    expected={p['id']+'.SLDPRT' for p in parts}|{parts[0]['id']+'.SLDDRW'}
    if is_pair:expected.update([tag+'.SLDASM',tag+'.SLDDRW'])
    for name in expected:check((native/name).resolve(strict=True).parent==native,'bad reference')
    check(expected=={f.name for f in native.iterdir() if f.suffix.upper() in ('.SLDASM','.SLDDRW','.SLDPRT') and not f.stem.endswith('_edit')},'unexpected source files')
    before={name:sha(native/name) for name in expected}
    out.mkdir(parents=True);save(out/(plan['id']+'.json'),plan)
    env=dict(os.environ,TREE182_PLANS=str(out),READ182_QUICK='1',READ182_HQ='0',PYTHONDONTWRITEBYTECODE='1')
    def run(program,*args):
        subprocess.run([str(program),*[str(p) for p in args]],check=True,env=env)
    target=out/'native';stage=out/'candidate';trial=out/'edit'
    cmd=[native,tag,stage,'mate' if is_pair else 'define--1',stage,tag,target,'final-assembly' if is_pair else 'final-profile']
    if probe:
        mode='stack-edit'
        if not is_pair:
            loops=parts[0]['profile'];loops=[loops['outline'],*loops['openings']]
            names=['BlankSketch' if not i else 'Slot'+str(i)+'Sketch' for i,q in enumerate(loops) if any(x['kind']=='arc' for x in q)]
            check(names,'no supported arc edit');mode='arc-edit:'+','.join(names)
        cmd.extend([stage,tag,trial,mode])
    run(bin_dir/'Restore182.exe',*cmd)
    if probe:proof=(validate_assembly if is_pair else validate_panels)(source,plan,target,trial)
    elif is_pair:
        proof=dict(status='REVIEW',approved=False,nominal=nominal_or_shifted(source,plan,target,0),
                   placement=assembly_pose(read(target/(tag+'-mates.json'))['instances'],plan))
    else:proof=dict(status='REVIEW',approved=False,nominal=same(local(single(source),parts[0]),single(target/(tag+'.step'))))
    save(target/'proof182.json',proof)
    models=sorted(target.glob('*.SLDPRT'))+sorted(target.glob('*.SLDASM'))
    run(sys.executable,HERE.parent.parent/'engineering-tokens/capture.py','--reader',bin_dir/'ReadEt.exe','--out',out/'et',*models)
    data=ledger(target,out/'et',plan);save(target/'et-check.json',data)
    run(bin_dir/'NativeRead.exe',out/'view-raw',*sorted(target.glob('*.SLDDRW')))
    views=out/'views';views.mkdir()
    for file in (out/'view-raw').glob('*.json'):save(views/file.name,convert(file,target))
    check(sha(source)==plan['source'] and before=={name:sha(native/name) for name in expected},'source changed')
    report=dict(status='REVIEW',approved=False,scope='TREE_MATES_GEOMETRY_ONLY',source=plan['source'],before=before,
                drivers=data['drivers'],sketches=data['sketches'],poses=len(data['poses']),edited=probe)
    save(out/'manifest.json',report)
    return report
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ['source','plan-file','native','out','bin-dir']:parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--probe',action='store_true')
    try:print(json.dumps(refine(**vars(parser.parse_args()))))
    except Exception as error:
        print(json.dumps(dict(status='HOLD',approved=False,error=str(error)[:300])));raise SystemExit(1)
