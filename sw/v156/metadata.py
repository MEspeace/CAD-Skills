"""Copy this job's generated artifacts into a fresh result folder without PDF/DXF account names."""
import os,re,sys,subprocess,tempfile,shutil,hashlib
from pathlib import Path

def pixels(pdf):
    return hashlib.sha256(subprocess.run(['pdftoppm','-r','254','-singlefile','-gray',str(pdf)],capture_output=True,check=True,timeout=90).stdout).hexdigest()

def copy_models(source,destination):
    if destination.exists():raise ValueError('Fresh result folder required')
    if not source.is_dir():raise ValueError('Missing run output')
    destination.mkdir(parents=True)
    total=0
    for p in sorted(source.glob('*/*')):
        if p.suffix.lower() not in ('.sldprt','.slddrw','.step','.json','.pdf','.dxf') or p.name.startswith('~'):raise ValueError('Unexpected raw artifact '+repr(p.name))
        q=destination/p.relative_to(source);q.parent.mkdir(exist_ok=True)
        if p.suffix.lower()=='.pdf':
            raw=p.read_bytes()
            # Keep PDF object offsets, stream lengths and escapes intact. Only the known author
            # fields in the SW 2025 serializer are eligible. Reject unfamiliar output layouts.
            def clean(m):
                body=m.group(2)
                if b'<' in body or b'\r' in body or b'\n' in body:raise ValueError('Unexpected author format')
                label=b'Mechanical Studio'
                return m.group(1)+label[:len(body)].ljust(len(body),b' ')+m.group(3)
            for regex in [rb'(<dc:creator>\s*<rdf:Seq>\s*<rdf:li>)([^<]*)(</rdf:li>)',
                          rb'(/Author\()([^\r\n]{0,256}?)(\)/CreationDate)']:
                raw,n=re.subn(regex,clean,raw)
                if n!=1:raise ValueError('Unrecognized SW PDF author record')
            q.write_bytes(raw)
            if pixels(p)!=pixels(q):raise ValueError('Plot changed during metadata cleanup')
            total+=1
        elif p.suffix.lower()=='.dxf':
            raw,n=re.subn(rb'(\$LASTSAVEDBY\r?\n\s*1\r?\n)[^\r\n]*',rb'\1Studio',p.read_bytes())
            if n!=1:raise ValueError('Unrecognized DXF last editor record')
            q.write_bytes(raw)
        else:shutil.copyfile(p,q)
    print('Checked identical 254 dpi renders:',total,flush=True)
if __name__=='__main__':copy_models(*map(Path,sys.argv[1:]))
