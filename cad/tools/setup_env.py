"""Create an isolated environment. No global installs or automatic CAD launches."""
import argparse,os,subprocess,sys,venv
from pathlib import Path
if __name__=='__main__' and not sys.stdout.isatty():
    sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parents[1]

def setup():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--advanced',action='store_true',help='Add STEP / 安装三维依赖')
    parser.add_argument('--ifc',action='store_true',help='STEP and IFC / 安装建筑三维依赖')
    parser.add_argument('--env',type=Path,default=ROOT/'.venv')
    parser.add_argument('--wheels',type=Path,help='Install from this local wheel directory only / 离线安装')
    args=parser.parse_args()
    if args.ifc:args.advanced=True
    if sys.version_info<(3,10) or (args.advanced and not (3,11)<=sys.version_info[:2]<(3,15)):
        parser.error('Use Python 3.12 / 建议使用 Python 3.12')
    directory=args.env.absolute()
    if args.wheels and not args.wheels.is_dir():parser.error('Missing wheel directory / 缺少离线目录')
    marker=directory/'.cad-skills-env'
    python=directory/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if directory.exists() or directory.is_symlink():
        if directory.is_symlink() or not (marker.is_file() and python.is_file() and (directory/'pyvenv.cfg').is_file()):
            parser.error('Choose a new --env directory / 请选择新的虚拟环境目录')
    else:
        directory.mkdir(parents=True,exist_ok=False)
        venv.EnvBuilder(with_pip=True).create(str(directory))
        marker.write_text('CAD Skills private environment\n','ascii')
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
    cmd=[str(python),'-I','-m','pip','install','--disable-pip-version-check','--only-binary=:all:']
    if args.wheels:cmd+=['--no-index','--find-links',str(args.wheels.resolve())]
    req=ROOT/('requirements-ifc.txt' if args.ifc else 'requirements-advanced.txt' if args.advanced else 'requirements.txt')
    subprocess.run(cmd+['-r',str(req)],check=True,env=env)
    subprocess.run([str(python),'-I','-m','pip','check'],check=True,env=env)
    subprocess.run([str(python),'-I',str(ROOT/'tools/doctor.py'),'ifc' if args.ifc else 'advanced' if args.advanced else 'basic'],check=True,env=env)
    print('Ready / 环境可用',python)

if __name__=='__main__':setup()
