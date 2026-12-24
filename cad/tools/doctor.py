"""Read-only checks for the current interpreter, optional native tools, and local layout."""
import argparse, importlib, importlib.metadata, os, platform, shutil, sys
from pathlib import Path
if __name__=='__main__' and not sys.stdout.isatty():
    sys.stdout.reconfigure(encoding='utf-8')

ROOT=Path(__file__).resolve().parents[1]

def check(mode):
    failures=[]
    def report(key,ok,detail):
        print(('[OK] ' if ok else '[FAIL] ')+key+'  '+str(detail))
        if not ok:failures.append(key)
    advanced=mode in ('advanced','native','ifc')
    version=sys.version_info[:2]
    report('Python', (3,11)<=version<(3,15) if advanced else version>=(3,10),platform.python_version())
    for skill in ('cad-plan-2d','cad-draw-2d'):
        report(skill,(ROOT/skill/'SKILL.md').is_file(), 'SKILL.md')
    libs=[] if mode=='plan' else [('ezdxf','ezdxf','1.4.5'),('PIL.Image','Pillow',None)]
    if advanced:
        libs+= [('numpy','numpy',None),('shapely','shapely','2.2.0'),('OCP.BRepAlgoAPI','cadquery-ocp-novtk','8.0.1.1.0')]
    if mode=='ifc':libs.append(('ifcopenshell.geom','ifcopenshell','0.9.0.post1'))
    for module,package,pin in libs:
        try:
            importlib.import_module(module)
            ver=importlib.metadata.version(package)
            versions=tuple(map(int,ver.split('.')[:2]))
            accepted=(11,0)<=versions<(14,0) if package=='Pillow' else (2,1)<=versions<(3,0)
            report(package,ver==pin if pin else accepted,ver)
        except (ImportError,OSError,importlib.metadata.PackageNotFoundError) as error:
            report(package,False,str(error))
    if mode=='native':
        report('Windows 64-bit',os.name=='nt' and sys.maxsize>2**32,platform.machine())
        core=Path(os.getenv('AUTOCAD_CORE',r'C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe'))
        for name in ('accoreconsole.exe','accoremgd.dll','acdbmgd.dll','acmgd.dll'):
            report(name,(core.parent/name).is_file(),core.parent/name)
        compiler=Path(os.getenv('WINDIR',r'C:\Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        report('C# compiler',compiler.is_file(),compiler)
        dll=ROOT/'cad-draw-2d/native/build/CadReview14.dll'
        report('Native bridge',dll.is_file(),dll)
        import tempfile
        t=Path(tempfile.gettempdir()).resolve()
        report('TEMP',t.drive.endswith(':') and ';' not in str(t),t)
    if failures:
        print('See README_EN.md / 请查看 README.md')
    return int(bool(failures))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['plan','basic','advanced','native','ifc'],nargs='?',default='basic')
    sys.exit(check(parser.parse_args().mode))
