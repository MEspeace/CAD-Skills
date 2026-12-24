"""Discover installed tools, provision a private runtime and build native components."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

WINDOWS = os.name == 'nt'
CAD = Path('cad/cad-draw-2d')
SW = Path('sw/solidworks-automation/scripts')
PDF = ('pdfinfo', 'pdftoppm', 'pdftotext')
ARCHIVE = 'Release-26.09.0-0.zip'
PDF_SHA256 = '7a6f256a0ddf7536182246a5733331bf4677cbcc34f4663774947ad34556c8d0'
PDF_URL = 'https://github.com/oschwartz10612/poppler-windows/releases/download/v26.09.0-0/' + ARCHIVE
INTEROP = ('SolidWorks.Interop.sldworks.dll', 'SolidWorks.Interop.swconst.dll')
AC_FILES = ('accoreconsole.exe', 'accoremgd.dll', 'acdbmgd.dll', 'acmgd.dll')

def sha(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def run(args, *, env=None, timeout=600, cwd=None):
    args = [str(a) for a in args]
    launch = dict(os.environ if env is None else env)
    launch.pop('PYTHONHOME',None)
    launch.setdefault('PYTHONPATH','')
    launch.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    p = subprocess.run(args,cwd=cwd,env=launch,capture_output=True,timeout=timeout,
                       creationflags=0x08000000 if WINDOWS else 0)
    log = (p.stdout + p.stderr).decode('utf8','replace').strip()
    if p.returncode:
        log = re.sub(r'https?://[^/\s]+@','https://[redacted]@',log)
        raise RuntimeError(f'{Path(args[0]).name} exited {p.returncode}\n{log[-1800:]}')
    return log

def interpreter(env):
    return env / ('Scripts/python.exe' if WINDOWS else 'bin/python')

def registry():
    if not WINDOWS:
        return
    import winreg
    def enum(key):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as h:
                for i in range(winreg.QueryInfoKey(h)[0]):
                    yield winreg.EnumKey(h,i)
        except OSError:
            return
    def read(key, name):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as h:
                return winreg.QueryValueEx(h,name)[0]
        except OSError:
            return ''
    for k,exe in [('autocad','acad.exe'),('solidworks','SLDWORKS.exe')]:
        val=read(r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths'+'\\'+exe,'')
        if val:
            yield k,Path(os.path.expandvars(val.strip('"'))).parent
    acad=r'SOFTWARE\Autodesk\AutoCAD'
    for rel in enum(acad):
        for product in enum(acad+'\\'+rel):
            loc=read('\\'.join([acad,rel,product]),'AcadLocation')
            if loc:
                yield 'autocad',Path(loc)
    sw=r'SOFTWARE\SolidWorks'
    for release in enum(sw):
        if release.lower().startswith('solidworks'):
            loc=read('\\'.join([sw,release,'Setup']),'SolidWorks Folder')
            if loc:
                yield 'solidworks',Path(loc)

def discover(args):
    if args.no_native:
        return {'autocad':None,'solidworks':None,'skipped':['native disabled by caller']}
    paths={'autocad':[],'solidworks':[]}
    for name,var in [('autocad','AUTOCAD_CORE'),('solidworks','SOLIDWORKS_INSTALL')]:
        if os.environ.get(var):
            loc=Path(os.environ[var]);paths[name].append(loc.parent if loc.is_file() else loc)
    if WINDOWS:
        for name,path in registry():
            paths[name].append(path)
        import ctypes
        mask=ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(2,26):
            drive=chr(65+i)+':\\'
            if not mask&(1<<i) or ctypes.windll.kernel32.GetDriveTypeW(drive)!=3:
                continue
            apps=Path(drive)/'Program Files'
            paths['autocad'].extend(sorted((apps/'Autodesk').glob('AutoCAD 20*'),reverse=True))
            paths['solidworks'].extend(sorted((apps/'SOLIDWORKS Corp').glob('SOLIDWORKS*')))
    result={'skipped':[]}
    for key,names in (('autocad',AC_FILES),('solidworks',('SLDWORKS.exe',*INTEROP))):
        given=getattr(args,key)
        result[key]=None
        for folder in dict.fromkeys([given] if given else paths[key]):
            if not WINDOWS or not all((folder/x).is_file() for x in names):
                continue
            if key=='autocad':
                # This bridge targets .NET Framework. Do not load it into .NET Core hosts.
                txt=run([powershell(),'-NoProfile','-Command',
                         "(Get-Item -LiteralPath $env:CAD_SKILLS_CORE).VersionInfo.FileMajorPart"],
                        env=dict(os.environ,CAD_SKILLS_CORE=str(folder/'accoreconsole.exe')))
                if not txt.isdigit() or int(txt)!=24:
                    result['skipped'].append(f'AutoCAD {txt} at {folder} requires another .NET bridge')
                    continue
            result[key]=str(folder.resolve())
            break
        require(not given or result[key],f'Unsupported or incomplete {key} path: {given}. Check the API libraries and version.')
    return result

def powershell():
    ps = shutil.which('pwsh.exe') or shutil.which('powershell.exe')
    require(ps,'PowerShell is required to compile the native bridges.')
    return ps

def pdf_tools(folder=None):
    paths={}
    for cmd in PDF:
        found=folder/(cmd+('.exe' if WINDOWS else '')) if folder else shutil.which(cmd)
        if not found or not Path(found).is_file():
            return None
        try:
            if 'poppler' not in run([found,'-v'],timeout=15).lower():
                return None
        except (OSError,RuntimeError,subprocess.TimeoutExpired):
            return None
        paths[cmd]=str(Path(found).resolve())
    return paths

def poppler(args,data):
    if args.poppler:
        match=pdf_tools(args.poppler)
        require(match,'Expected Poppler bin with pdfinfo, pdftoppm and pdftotext')
        return match
    cached=data/'poppler-26.09.0'/'Library'/'bin'
    if (match:=pdf_tools(cached)) or (match:=pdf_tools()):
        return match
    for k in ('pdfinfo','pdftoppm','pdftotext'):
        path=shutil.which(k)
        if path and (match:=pdf_tools(Path(path).parent)):
            return match
    if not WINDOWS:
        return None
    archive=(args.wheelhouse/ARCHIVE) if args.wheelhouse else None
    if args.offline and not (archive and archive.is_file()):
        return None
    print('Installing private Poppler / 安装独立 PDF 工具',flush=True)
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        if not archive or not archive.is_file():
            archive=Path(tmp)/ARCHIVE
            with urllib.request.urlopen(PDF_URL,timeout=90) as response,archive.open('xb') as out:
                shutil.copyfileobj(response,out)
        require(sha(archive)==PDF_SHA256,'Poppler archive hash mismatch')
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        extracted=Path(tmp)/'poppler-26.09.0'
        require(pdf_tools(extracted/'Library/bin'),'Poppler failed its version probe')
        require(not (data/extracted.name).exists(),'Conflicting Poppler folder. Set -Poppler explicitly.')
        extracted.rename(data/extracted.name)
    return pdf_tools(cached)

def setup_python(suite,env,args,ifc):
    python=interpreter(env)
    opts=['--advanced','--env',env]
    if ifc:
        opts.append('--ifc')
    if args.offline:
        opts+=['--wheels',args.wheelhouse]
    require(not args.offline or args.wheelhouse,'Offline mode requires a wheelhouse')
    child=dict(os.environ,PYTHONPATH='',PIP_DISABLE_PIP_VERSION_CHECK='1')
    if args.wheelhouse and not args.offline:
        child['PIP_FIND_LINKS']=str(args.wheelhouse)
    run([sys.executable,'-I','-B',suite/'cad/tools/setup_env.py',*opts],env=child,timeout=1200)
    return python

def compile_native(suite,apps):
    products={}
    def build(name,script,install,output,checks,*,acad=False,local=False):
        print('Build / 编译',name,flush=True)
        params=['-CadDir' if acad else '-Install',install]
        folder=suite/output
        if not local:params+=['-OutDir',folder]
        run([powershell(),'-NoProfile','-ExecutionPolicy','Bypass','-File',suite/script,*params],cwd=suite)
        for product in checks:
            dest=folder/product
            require(dest.is_file() and dest.stat().st_size>256 and dest.read_bytes()[:2]==b'MZ',
                    'Missing compiled output: '+str(dest))
            products[dest.relative_to(suite).as_posix()]=sha(dest)
    if apps['autocad']:
        build('AutoCAD',CAD/'native/build.ps1',apps['autocad'],CAD/'native/build',['CadReview14.dll'],acad=True)
    sw=apps['solidworks']
    if sw:
        build('SOLIDWORKS Studio','native/build.ps1',sw,'native/bin',['Studio.exe',*INTEROP])
        build('SOLIDWORKS tree + ET',SW/'tree190/build.ps1',sw,'bin/tree',['Tree190.exe','ReadEt.exe',*INTEROP])
        build('SOLIDWORKS constraints + views',SW/'tree190/refine182/build.ps1',sw,'bin/refine',
              ['Restore182.exe','NativeRead.exe','ReadEt.exe',*INTEROP])
        for name in ('plate','five','gear'):
            build(name,SW/name/'build.ps1',sw,SW/name/'run',['Native.exe',*INTEROP],local=True)
    return products
