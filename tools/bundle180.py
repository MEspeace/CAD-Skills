"""Create a local-only, source-only CAD bundle. Bind shared snapshots without copying user jobs."""
from pathlib import Path
import hashlib,zipfile,subprocess,sys
home=Path(__file__).resolve().parents[1];base=home.parent
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
name='CAD-Skills-1.8.0-local'
items={}
paths=subprocess.check_output(['git','-C',str(home),'ls-files','-z','cad']).decode().strip('\0').split('\0')
for src in paths:
    rel=Path(src).relative_to('cad').as_posix()
    if rel=='SHA256SUMS.txt':continue
    f=home/src
    assert f.is_file() and not f.is_symlink() and f.suffix.lower() not in ['.dwg','.dxf','.pdf','.step','.dll','.exe','.env','.log','.zip','.sldprt','.stp','.key'],src
    items[rel]=f.read_bytes()
assert 'cad-draw-2d/scripts/engine180.py' in items
for src in (base/'EngineeringTokens/engtokens').iterdir():
    if src.suffix in ('.py','.json'):items['shared/engtokens/'+src.name]=src.read_bytes()
for mod in ['blind','decision','gate','inspect04','ledger']:
    items['shared/'+mod+'.py']=(base/'TokenReview/src'/(mod+'.py')).read_bytes()
items['SHA256SUMS.txt']=''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(items.items())).encode()
file=out/(name+'.zip')
with zipfile.ZipFile(file,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for rel,content in sorted(items.items()):z.writestr(name+'/'+rel,content)
with zipfile.ZipFile(file) as z:
    assert not z.testzip() and len(z.namelist())==len(items)
    for k,v in items.items():assert z.read(name+'/'+k)==v
(out/(name+'.sha256')).write_text(hashlib.sha256(file.read_bytes()).hexdigest()+'  '+file.name+'\n','utf8')
print(len(items),file.stat().st_size)
