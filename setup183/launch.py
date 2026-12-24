"""Runtime used by all six assistant entries. Does not change the parent shell."""
from pathlib import Path
import json
import hashlib
import uuid
import os
import subprocess
import sys

def main():
    suite=Path(__file__).resolve().parents[1]
    release=suite.parent
    cfg=json.loads((release/'config.json').read_text('utf8'))
    apps=cfg['apps'];pdf=cfg['pdf'] or {}
    py=Path(cfg['python'])
    if not py.is_file():
        raise SystemExit('Runtime missing. Run Install.cmd again.')
    cad=suite/'cad/cad-draw-2d';sw=suite/'sw/solidworks-automation/scripts'
    env=dict(os.environ,PYTHONPATH=os.pathsep.join(map(str,[suite/'shared',cad/'scripts',suite/'tools'])),
             PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTHONHOME',None)
    folders=list(dict.fromkeys(str(Path(value).parent) for value in pdf.values()))
    env['PATH']=os.pathsep.join([str(py.parent),*folders,env.get('PATH','')])
    if apps['autocad']:
        env.update(AUTOCAD_CORE=str(Path(apps['autocad'])/'accoreconsole.exe'),
                   CAD180_DLL=str(cad/'native/build/CadReview14.dll'))
    if apps['solidworks']:env['SOLIDWORKS_INSTALL']=apps['solidworks']
    ops={'manual':suite/'sw/manual.py','review':cad/'review.py','draw':cad/'scripts/cad.py','preview':cad/'scripts/preview.py',
         'plan':suite/'cad/cad-plan-2d/scripts/project.py','mcp':cad/'scripts/mcp180.py',
         'refine':sw/'tree190/refine182/upgrade182.py','test':suite/'tests/test_review_optin.py'}
    action=sys.argv[1] if len(sys.argv)>1 else 'status'
    args=sys.argv[2:]
    if action=='status':
        print(json.dumps(cfg,indent=2,ensure_ascii=False))
        return 0
    if action in ('tree','studio','refine','review','draw','mcp'):
        for relative,expected in cfg['products'].items():
            with (suite/relative).open('rb') as built:
                if hashlib.file_digest(built,'sha256').hexdigest()!=expected:
                    raise SystemExit('Native bridge changed. Run Install.cmd again: '+relative)
    if action in ('tree','studio'):
        if not cfg.get('shell'):raise SystemExit('PowerShell required.')
        cmd=[cfg['shell'],'-NoProfile','-ExecutionPolicy','Bypass','-File']
        if action=='tree':
            if not apps['solidworks']:raise SystemExit('SOLIDWORKS not detected during setup.')
            cmd.extend([sw/'tree190/RunTree.ps1','-Install',apps['solidworks'],'-EngineeringTokens',suite/'shared'])
        else:
            cmd.append(suite/'Studio.ps1')
            if apps['solidworks']:cmd.extend(['-SwInstall',apps['solidworks']])
            if apps['autocad']:cmd.extend(['-CadInstall',apps['autocad']])
        flags=[x.lower() for x in args]
        mode=flags[flags.index('-mode')+1] if '-mode' in flags[:-1] else 'plan'
        if action=='studio':
            if mode in ('build','section') and not apps['autocad']:raise SystemExit('AutoCAD not installed.')
            if mode=='build' and not apps['solidworks']:raise SystemExit('SOLIDWORKS not installed.')
            if mode!='verify' and '-outdir' not in flags:
                args+=['-OutDir',str(Path.cwd()/('cad-job-'+uuid.uuid4().hex[:10]))]
        cmd.append('-InstalledBridge')
        cmd.extend(['-Python',py])
    elif action=='python':
        cmd=[py,'-B']
    elif action=='sample':
        if len(args)!=1:raise SystemExit('sample <fresh output directory>')
        cmd=[py,'-B',ops['draw'],cad/'assets/part.json','--out']
    elif action in ops:
        cmd=[py,'-B',ops[action]]
        if action=='refine' and '--bin-dir' not in args:
            if not apps['solidworks']:raise SystemExit('SOLIDWORKS not installed.')
            args+=['--bin-dir',suite/'bin/refine']
        if action=='review' and args and args[0] in ('reopen','edit','detail') and '--dll' not in args:
            if not apps['autocad']:raise SystemExit('AutoCAD bridge not installed.')
            args+=['--dll',env['CAD180_DLL']]
    else:
        raise SystemExit('Choose status, sample, manual, review, plan, draw, preview, tree, refine, studio, test, mcp or python')
    return subprocess.call([str(x) for x in cmd+args],env=env)

if __name__=='__main__':raise SystemExit(main())
