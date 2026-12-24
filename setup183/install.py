"""CAD Skills single-machine setup. Windows is required only for native bridges."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import uuid
import zipfile
import urllib.request
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))
from registry import ExistingSkill,Registry,locked,atomic,read,guard,require,content_hash,SKILLS,linked,fingerprint,wrapper
from environment import ARCHIVE,PDF_SHA256,PDF_URL,discover,setup_python,compile_native,poppler,pdf_tools,run,sha,interpreter,WINDOWS,powershell

VERSION='1.8.3-preview'

def host_hints(hosts):
    # Desktop apps can load local skills even when there is no CLI on PATH.
    for host in hosts:
        exe=shutil.which(host)
        if not exe and WINDOWS:
            candidate=Path.home()/'.local/bin'/(host+'.exe')
            if candidate.is_file():exe=str(candidate)
        say(host,exe or 'CLI not on PATH / 未发现命令行，仍注册技能目录')

def say(*line):
    print(*line,flush=True)

def options():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument('--client',choices=('both','codex','claude'),default='both')
    p.add_argument('--action',choices=('install','check','rollback','prepare'),default='install')
    group=p.add_mutually_exclusive_group()
    for name in ['project','homedir']:group.add_argument('--'+name,type=Path)
    for name in ['wheelhouse','autocad','solidworks','poppler']:
        p.add_argument('--'+name,type=Path)
    for name in ['offline','migrate','no-native','no-ifc']:
        p.add_argument('--'+name,action='store_true')
    return p.parse_args()

def payload():
    # A tracked file list also works from a GitHub source ZIP. Do not sweep an
    # existing developer checkout for sample drawings or local settings.
    result={}
    for rel in (HERE/'files.txt').read_text('utf8').splitlines()+['setup183/files.txt']:
        path=guard(ROOT/rel,ROOT)
        require(path.is_file() and path.suffix.lower() in {'.py','.cs','.ps1','.txt','.json','.cjs','.html','.md','.png','.cmd',''},
                f'Missing or unsupported source: {rel}')
        require(rel not in result,'Repeated payload file')
        result[rel]=sha(path)
    return result

def python_env(data,suite,args):
    ifc=not args.no_ifc and sys.version_info[:2]==(3,12)
    if args.offline and ifc and not any(args.wheelhouse.glob('ifcopenshell*.whl')):
        ifc=False
    for wanted in ([True,False] if ifc else [False]):
        fp=content_hash([(m.name,m.read_bytes()) for m in (suite/'cad').glob('requirements*.txt')]+
                        [('python',str((sys.executable,sys.version,wanted)).encode())])[:16]
        env=guard(data/'environments'/fp,data)
        if env.exists() and (env/'ready.json').is_file() and interpreter(env).is_file():
            try:
                run([interpreter(env),'-I','-B','-m','pip','check'])
                run([interpreter(env),'-I','-B',suite/'cad/tools/doctor.py','ifc' if wanted else 'advanced'])
                return interpreter(env),wanted
            except (RuntimeError,OSError):pass
        if env.exists():env=env.with_name(fp+'-'+uuid.uuid4().hex[:6])
        try:
            python=setup_python(suite,env,args,wanted)
            atomic(env/'ready.json',{'ifc':wanted,'python':str(python)})
            return python,wanted
        except (RuntimeError,subprocess.TimeoutExpired):
            if not wanted:raise
            say('IFC dependencies unavailable. Retrying the six skills without IFC. / IFC 依赖不可用，继续安装机械与二维功能。')

def signature(source,apps,pdf,args):
    return hashlib.sha256(json.dumps(
        [VERSION,source,apps,pdf,sys.executable,sys.version,args.no_ifc],
        ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def verify(version):
    cfg=read(guard(version/'config.json',version))
    suite=version/'suite';py=Path(cfg['python'])
    require(py.is_file(),'Python environment missing')
    for path,digest in {**cfg['products'],**read(version/'sources.json')}.items():
        f=guard(suite/path,version)
        require(f.is_file() and sha(f)==digest,f'Changed installed file: {path}')
    for name,file in (cfg['pdf'] or {}).items():
        require('poppler' in run([file,'-v'],timeout=10).lower(),f'PDF tool failed: {name}')
    for name in SKILLS:
        require((suite/SKILLS[name]/name/'review.py').is_file(),'Missing skill: '+name)
    run([py,'-I','-B','-m','pip','check'])
    run([py,'-I','-B',suite/'cad/tools/doctor.py','ifc' if cfg['ifc'] else 'advanced'])
    with tempfile.TemporaryDirectory(prefix='check-',dir=version) as temp:
        cmd=[py,'-I','-B',suite/'setup183/launch.py']
        run([*cmd,'python','-c',
             "import engtokens,review190.run,review190.visual,review190.models,review190.solid,sys;"
             "from pathlib import Path; assert Path(engtokens.__file__).resolve().is_relative_to(Path(sys.argv[1]).resolve())",
             suite/'shared'],cwd=temp)
        demo=Path(temp)/'drawing'
        run([*cmd,'sample',demo],cwd=temp)
        audit=read(demo/'audit.json');review=demo/'review181'
        require(audit['status']=='ROUNDTRIP_OK' and all(x['passed'] for x in audit['dxf']['checks']),'DXF readback failed')
        require(read(review/'visual.json')['tasks'] and (review/'evidence.et.json').is_file(),'No AI tasks or ET')
        require(not (review/'human-review.md').exists(),'Unexpected manual gate')
        run([*cmd,'python','-c',
            "from review190.ledger import load;import sys;r,rows=load(sys.argv[1]);"
            "assert len(rows)>0 and r['approved'] is False and r['ai']=='PENDING' and 'NO_MODEL_REFERENCE' in r['notes']",
            review],cwd=temp)
    return cfg

def provision(reg,args,source,apps,pdf,key):
    version=reg.version(uuid.uuid4().hex[:16]);version.mkdir()
    suite=version/'suite'
    for rel,expected in source.items():
        target=suite/rel;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/rel,target)
        require(sha(target)==expected,'Source changed during copy: '+rel)
    atomic(version/'sources.json',source)
    say('[2/5] Python dependencies / 安装 Python 依赖',sys.executable)
    python,ifc=python_env(reg.data,suite,args)
    say('[3/5] Native bridges / 编译原生接口')
    products=compile_native(suite,apps)
    cfg=dict(version=VERSION,signature=key,python=str(python),suite=str(suite),ifc=ifc,
             shell=powershell() if WINDOWS else None,apps=apps,pdf=pdf,products=products,skills=list(SKILLS))
    atomic(version/'config.json',cfg)
    say('[4/5] DXF readback + Token ledger / 实测出图、回读及审图引擎')
    verify(version)
    atomic(version/'READY.json',{'signature':key})
    return version

def show(version,cfg):
    say('Suite / 套件',version/'suite')
    say('Python',cfg['python'])
    say('Token + DXF + STEP: OK | IFC:', 'OK' if cfg['ifc'] else 'not installed / 未安装')
    say('PDF:', 'OK' if cfg['pdf'] else 'unavailable / 缺少 Poppler')
    for name in ('autocad','solidworks'):
        say(name,cfg['apps'][name] or 'skipped / 未启用')
    for msg in cfg['apps']['skipped']:say(msg)
    say('Compiled / 编译产物:',', '.join(p for p in cfg['products'] if 'Interop.' not in p) or '-')

def check(reg,hosts):
    state=reg.state();seen=set()
    for host in hosts:
        require(host in state['hosts'],'Not installed: '+host)
        version=reg.version(state['hosts'][host])
        if version not in seen:
            require((version/'READY.json').is_file(),'Incomplete runtime')
            show(version,verify(version));seen.add(version)
        for name in SKILLS:
            entry=reg.slot(host,name)
            require(fingerprint(entry)==reg.expected(host,name) and (entry/'SKILL.md').is_file(),'Changed registration: '+str(entry))
            run([sys.executable,'-I','-B',entry/'review.py','--help'])
        say(host, '6/6 OK',reg.slot(host,next(iter(SKILLS))).parent)

def install(reg,args,hosts):
    say('[1/5] Detecting environment / 检查环境和现有技能')
    host_hints(hosts)
    entries=reg.plan(hosts,args.migrate)
    source=payload()
    apps=discover(args)
    pdf=poppler(args,reg.data)
    key=signature(source,apps,pdf,args)
    active=reg.state()['hosts'];version=None
    for vid in set(active.values()):
        path=reg.version(vid)
        if (path/'READY.json').is_file() and read(path/'READY.json').get('signature')==key:
            try:
                cfg=verify(path)
                if cfg['signature']==key and read(path/'sources.json')==source:
                    version=path;break
            except (OSError,ValueError,RuntimeError) as err:
                say('Repairing runtime / 修复运行环境',str(err)[:150])
    if not version:
        version=provision(reg,args,source,apps,pdf,key)
    cfg=read(version/'config.json')
    changes=[e for e in entries if e['host']=='legacy' or active.get(e['host'])!=version.name
             or e['old']!=content_hash(wrapper(version,e['name']).items())]
    if changes:
        say('[5/5] Registering / 注册技能',', '.join(hosts))
        tid=reg.commit(hosts,changes,version.name)
        say('Transaction / 安装记录',tid)
    else:say('Already current / 已是当前版本')
    show(version,cfg)
    for host in hosts:say(host,'6/6',reg.slot(host,next(iter(SKILLS))).parent)
    say('Ready. Restart your assistant or open a new session. / 安装完成，重新打开助手或新建会话。')

def prepare_wheels(args):
    folder=args.wheelhouse
    require(WINDOWS and folder and not args.offline,'Use -Action prepare -Wheelhouse <new folder> on Windows x64')
    require(not folder.exists(),'Use a new offline package folder.')
    folder.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        files=Path(temp)/'packages'
        files.mkdir()
        python_package='python.3.12.10.nupkg'
        downloads=[(ARCHIVE,PDF_URL,PDF_SHA256),(python_package,
                    'https://api.nuget.org/v3-flatcontainer/python/3.12.10/'+python_package,
                    '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8')]
        for name,url,digest in downloads:
            say('Download / 下载',name)
            with urllib.request.urlopen(url,timeout=120) as stream,(files/name).open('xb') as out:
                shutil.copyfileobj(stream,out)
            require(sha(files/name)==digest,'Package hash mismatch: '+name)
        requirements='requirements-advanced.txt' if args.no_ifc else 'requirements-ifc.txt'
        say('Collect wheels / 准备 Windows x64 Python 3.12 依赖')
        run([sys.executable,'-I','-B','-m','pip','download','--only-binary=:all:', '--disable-pip-version-check',
             '--implementation','cp','--platform','win_amd64','--python-version','3.12','--abi','cp312',
             '-r',ROOT/'cad'/requirements,'--dest',files],timeout=1200)
        atomic(files/'packages.json',{p.name:sha(p) for p in files.iterdir()})
        files.rename(folder)
    say('Prepared / 离线依赖目录',folder)

def main():
    args=options()
    require((ROOT/'setup183/files.txt').is_file() and (ROOT/'shared/engtokens/template.json').is_file(),
            'Extract the complete CAD-Skills ZIP first. / 请完整解压 ZIP。')
    require((3,11)<=sys.version_info[:2]<(3,15) and sys.maxsize>2**32,'Python 3.11-3.14 x64 required')
    if args.action=='prepare':
        return prepare_wheels(args)
    if args.wheelhouse:
        args.wheelhouse=args.wheelhouse.resolve(strict=True)
        if args.offline and (args.wheelhouse/'packages.json').is_file():
            items=read(args.wheelhouse/'packages.json')
            actual={f.name:sha(f) for f in args.wheelhouse.iterdir() if f.is_file() and f.name!='packages.json'}
            require(actual==items,'Offline package contents differ from packages.json')
    if args.offline and args.action=='install':
        require(args.wheelhouse and args.wheelhouse.is_dir(),'Use -Wheelhouse for offline installation')
    require(not(args.no_native and (args.autocad or args.solidworks)),'Choose native paths or -NoNative')
    base=args.homedir or args.project or Path.home()
    require(base.is_dir(),'Choose an existing project or home folder.')
    if args.action!='install':require((base/'.cad-skills/active.json').is_file() or (base/'.cad-skills/pending.json').is_file(),'No installation found')
    reg=Registry(base,project=args.project is not None)
    hosts=['codex','claude'] if args.client=='both' else [args.client]
    with locked(reg.data):
        reg.recover()
        if args.action=='rollback':
            say('Rolled back last transaction / 已回滚上次安装',reg.rollback())
        elif args.action=='check':
            check(reg,hosts)
        else:
            install(reg,args,hosts)

if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
    try:main()
    except ExistingSkill as ex:
        print(ex,file=sys.stderr)
        raise SystemExit(3)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,KeyError,TypeError,zipfile.BadZipFile) as ex:
        print('Setup failed / 安装失败:',ex,file=sys.stderr)
        raise SystemExit(1)
