"""Make a clean independent revision tree. No mutation of the authoring work session."""
import sys,json,hashlib,shutil
from pathlib import Path
def transfer(spec,base,dest):
    dest.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(spec/'jobs.json',dest/'jobs.json')
    for item in json.loads((spec/'jobs.json').read_text('utf8')):
        name=item['id']
        source=base/name; target=dest/name
        target.mkdir()
        shutil.copyfile(source/'events.json',target/'events.json')
        for row in json.loads((source/'events.json').read_text('utf8'))['stream']:
            tag=row['token'];folder=target/tag
            folder.mkdir()
            for ext,field in [('.SLDPRT','partHash'),('.SLDDRW','drawingHash')]:
                f=source/tag/(name+ext)
                assert hashlib.sha256(f.read_bytes()).hexdigest().upper()==row[field]
                shutil.copyfile(f,folder/f.name)
if __name__=='__main__':transfer(*map(Path,sys.argv[1:4]))
