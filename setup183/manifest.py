"""Maintainers: stage new files first, then regenerate the distribution allowlist."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def names():
    tracked=subprocess.check_output(['git','-C',str(ROOT),'ls-files','-z']).decode('utf8')
    for name in sorted(tracked.strip('\0').split('\0')):
        p=Path(name)
        if name=='setup183/files.txt' or any(a.startswith('.') for a in p.parts):continue
        if p.parts[0] in {'cad','sw','shared','tools','native','examples','docs','reports','setup183','tests'} or len(p.parts)==1:
            if p.suffix.lower() in {'.py','.ps1','.cs','.cmd','.json','.txt','.md','.png','.html','.cjs'} or p.name=='LICENSE':
                yield name
if __name__=='__main__':
    (ROOT/'setup183/files.txt').write_bytes(('\n'.join(names())+'\n').encode())
