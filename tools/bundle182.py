"""Local suite only. No models, third-party standards, executables or session records."""
from pathlib import Path
import subprocess,hashlib,zipfile,sys
root=Path(__file__).resolve().parents[1];base=root.parent
out=Path(sys.argv[1]);out.mkdir(exist_ok=True)
name='CAD-Skills-1.8.2-local';items={}
for rel in subprocess.check_output(['git','-C',str(root),'ls-files','-z']).decode().strip('\0').split('\0'):
    f=root/rel
    if f.name in ('SHA256SUMS.txt','AGENTS.md') or any(x in f.parts for x in ('.github','.git')):continue
    assert not f.is_symlink() and f.is_file() and f.suffix.lower() not in ['.dwg','.dxf','.pdf','.step','.dll','.exe','.env','.log','.zip','.sldprt','.sldasm','.slddrw','.stp','.key','.pem','.jsonl','.pyc'],rel
    items[rel]=f.read_bytes()
for p in (base/'EngineeringTokens/engtokens').iterdir():
    if p.suffix in ('.py','.json'):items['shared/engtokens/'+p.name]=p.read_bytes()
for mod in ['blind','decision','gate','inspect04','ledger']:
    items['shared/'+mod+'.py']=(base/'TokenReview/src'/(mod+'.py')).read_bytes()
assert sum(k.endswith('/review.py') and k.count('/')==2 for k in items)>=6
items['SHA256SUMS.txt']=''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(items.items())).encode()
file=out/(name+'.zip')
with zipfile.ZipFile(file,'w',zipfile.ZIP_DEFLATED) as z:
    for k,v in sorted(items.items()):z.writestr(name+'/'+k,v)
with zipfile.ZipFile(file) as z:
    assert len(items)==len(z.namelist()) and not z.testzip()
    for k,v in items.items():assert z.read(name+'/'+k)==v
(out/(name+'.sha256')).write_text(hashlib.sha256(file.read_bytes()).hexdigest()+'  '+file.name+'\n','utf8')
print('checked',len(items),file.stat().st_size)
