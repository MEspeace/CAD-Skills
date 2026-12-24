"""One local entry point. Plan only, build from dimensions, or verify a result."""
import argparse,sys,shutil,json,subprocess,os
from pathlib import Path
from requirements155 import ROOT,read_jobs,require,PROFILES

def plan(source,out):
    jobs=read_jobs(source)
    out=Path(out).resolve()
    require(not out.exists(),'OUTPUT_EXISTS')
    out.mkdir(parents=True)
    shutil.copyfile(source,out/'mechanical.txt')
    (out/'jobs.json').write_text(json.dumps(jobs,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    return jobs

def command(args,log):
    with open(log,'xb') as f:
        task=subprocess.run(list(map(str,args)),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
    require(task.returncode==0,'SEE '+str(log))

def build(source,out,swroot=None,cadroot=None,installed_bridge=False):
    from drawing155 import run
    from verify155 import verify
    from report155 import report
    require(os.name=='nt','WINDOWS_REQUIRED')
    require(shutil.which('pdftoppm'),'NEED_PDFTOPPM')
    jobs=plan(source,out);out=Path(out).resolve()
    scratch=out/'build'
    engine=ROOT/'cad/cad-draw-2d'
    cards=ROOT/'sw/solidworks-automation/scripts/five/editions.json'
    shell=shutil.which('pwsh') or shutil.which('powershell')
    require(shell,'POWERSHELL_REQUIRED')
    def record(stage,message=''):
        (out/'status.json').write_text(json.dumps(dict(stage=stage,message=message,approved=False),ensure_ascii=False,indent=2),'utf8')
    record('PREPARE')
    try:
        scratch.mkdir()
        sw=['-Install',swroot] if swroot else []
        acad=['-CadDir',cadroot] if cadroot else []
        if installed_bridge:
            sw_exe=ROOT/'native/bin/Studio.exe'
            cad_dll=engine/'native/build/CadReview14.dll'
            require(sw_exe.is_file() and cad_dll.is_file(),'BRIDGES_REQUIRED')
        else:
            command([shell,'-NoProfile','-File',ROOT/'native/build.ps1','-OutDir',scratch/'sw',*sw],scratch/'compile-sw.log')
            command([shell,'-NoProfile','-File',engine/'native/build.ps1','-OutDir',scratch/'acad',*acad],scratch/'compile-acad.log')
            sw_exe=scratch/'sw/Studio.exe'
            cad_dll=scratch/'acad/CadReview14.dll'
        if cadroot:os.environ['AUTOCAD_CORE']=str(Path(cadroot)/'accoreconsole.exe')
        record('SOLIDWORKS')
        command([sw_exe,out/'jobs.json',out/'models',cards],out/'native.log')
        record('DRAW')
        for j in jobs:
            for ix,state in enumerate(j['states']):
                name=j['id']+('_B' if ix else '_A')
                sample=run(j,ix,out/'models',out/'drawings'/name,cad_dll)
                require(not sample['issues'],'SW_CHECK '+name)
        record('AUDIT')
        verify(out,generate=True)
        report(out)
        record('REVIEW','Confirm project-specific engineering requirements before issue.')
        return 2
    except Exception as exc:
        record('HOLD',str(exc)[:600]);raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(required=True,dest='action')
    for n in ('plan','build'):
        cmd=sub.add_parser(n);cmd.add_argument('spec',type=Path);cmd.add_argument('--out',type=Path,required=True)
        if n=='build':
            cmd.add_argument('--installed-bridge',action='store_true')
            cmd.add_argument('--sw-install',type=Path);cmd.add_argument('--cad-install',type=Path)
    sub.add_parser('verify').add_argument('folder',type=Path)
    a=parser.parse_args()
    if a.action=='plan':
        jobs=plan(a.spec,a.out)
        for j in jobs:print(j['id'],j['profile'],j['projection'],len(j['states']),'state(s)')
        return 0
    if a.action=='verify':
        from verify155 import verify
        if (a.folder/'validation.json').is_file() and json.loads((a.folder/'validation.json').read_text('utf8'))['version']=='1.5.5-local':
            raise ValueError('Legacy 1.5.5 evidence lacks independent section verification. Regenerate with 1.5.6.')
        verify(a.folder);return 0
    return build(a.spec,a.out,a.sw_install,a.cad_install,a.installed_bridge)

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('HOLD',str(e),file=sys.stderr);sys.exit(1)
