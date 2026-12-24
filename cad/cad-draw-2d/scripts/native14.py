"""Isolated AutoCAD 2024 bridge. Work on copies only. Never change SECURELOAD."""
from pathlib import Path
import os,shutil,subprocess,tempfile,json,hashlib,math,re
def write(file,obj):
    with Path(file).open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=1,allow_nan=False)
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def backend(source,out,plan,dll=None,plot=True,recheck=False,*,human_review=False,claude=None):
    exe=Path(os.getenv('AUTOCAD_CORE',r'C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe')).resolve(strict=True)
    compiled=Path(dll or Path(__file__).resolve().parents[1]/'native/build/CadReview14.dll').resolve(strict=True)
    if compiled.name!='CadReview14.dll':raise ValueError('use native/build.ps1')
    out=Path(out).resolve();out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(prefix='mc14_',ignore_cleanup_errors=True) as folder:
        root=Path(folder).resolve()
        # Pass Unicode paths to CreateProcessW. Resolve the staging directory inside
        # AutoCAD so no user path is ever interpolated into executable SCR code.
        if ';' in str(root) or not root.drive.endswith(':'):raise ValueError('TEMP must be on a local drive without a semicolon')
        # Keep temporary console streams inside our disposable session.
        scratch=root/'scratch';scratch.mkdir()
        child_env=dict(os.environ,TEMP=str(scratch),TMP=str(scratch))
        lib=root/'bin';lib.mkdir();target=lib/compiled.name;shutil.copyfile(compiled,target)
        if digest(compiled)!=digest(target):raise ValueError('bad DLL copy')
        src=root/'draft.dxf';dwg=root/'sheet.dwg';back=root/'readback.dxf'
        shutil.copyfile(source,dwg if recheck else src)
        write(root/'plan.json',plan)
        prolog=['(setvar "FILEDIA" 0)','(setvar "EXPERT" 0)','(setq mcprior (getvar "TRUSTEDPATHS"))',
                '(setq mcdir (getvar "DWGPREFIX"))','(setvar "TRUSTEDPATHS" (strcat mcdir "bin"))',
                '_.NETLOAD','(strcat mcdir "bin/CadReview14.dll")','(setvar "TRUSTEDPATHS" mcprior)']
        def run(file,tag,commands,markers):
            script=root/(tag+'.scr')
            script.write_text('\n'.join(prolog+commands+['_.QUIT','_Y','']),encoding='ascii')
            r=subprocess.run([str(exe),'/isolate','MC14'+root.name.replace('-','_'),str(root/'profile'),'/i',str(file),'/s',str(script),'/l','en-US'],cwd=root,env=child_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120,creationflags=0x08000000 if os.name=='nt' else 0)
            log=r.stdout.decode('utf-16le','replace').replace('\0','')
            (out/(tag+'.log')).write_text(log,'utf8')
            if r.returncode or 'MC14_ERROR' in log or not all(k in log for k in markers):
                raise RuntimeError(tag+' see '+str(out)+' '+log[-380:])
        if plan.get('changes180'):
            if not recheck or not plan.get('census180'):raise ValueError('staged patch needs an existing DWG')
            run(dwg,'patch',['MC180PATCH','_.QSAVE'],['MC180_PATCH_OK'])
        if not recheck:
            run(src,'create',['MC14CREATE','_.ZOOM','_E','_.SAVEAS','2018','(strcat mcdir "sheet.dwg")'],['MC14_CREATE_OK'])
        run(dwg,'verify',['MC14VERIFY']+(['MC14PLOT'] if plot else [])+['_.DXFOUT','(strcat mcdir "readback.dxf")','16'],['MC14_VERIFY_OK']+(['MC14_PLOT_OK'] if plot else []))
        for file in [dwg,back,root/'measured.json',root/'plan.json']+([root/'sheet.pdf'] if plot else []):
            if not file.is_file() or file.stat().st_size<2:raise ValueError('missing '+file.name)
            shutil.copyfile(file,out/file.name)
    # Rechecks and patch staging are consumed by the calling transaction.
    if plot and not recheck:
        from review181 import handoff
        handoff(out/'review181',human_review=human_review,claude=claude,dxf=out/'readback.dxf',measure=out/'measured.json',
                dwg=out/'sheet.dwg',pdf=out/'sheet.pdf')
    return read(out/'measured.json')
