"""ET first-party bridge from a read-only SOLIDWORKS capture. No native file is written."""
from pathlib import Path
import argparse,subprocess
from engtokens import write,read,pack,unpack,canon
from engtokens.core import require,file_hash
from engtokens.native import solidworks

def run(files,out,exe):
    require(files and len({p.stem.casefold() for p in files})==len(files),'unique document stems required')
    before={p:file_hash(p) for p in files}
    out.mkdir(exist_ok=False,parents=True)
    subprocess.run([str(exe.resolve()),str((out/'raw').resolve()),*[str(p.resolve()) for p in files]],check=True)
    require(before=={p:file_hash(p) for p in files},'SW_CHANGED')
    for p in files:
        snap=solidworks(p,out/'raw'/(p.stem+'.json'),p.stem)
        wire=pack(snap);require(canon(unpack(wire))==canon(snap),'roundtrip')
        write(out/(p.stem+'.et.json'),wire)
    import sys
    scripts=Path(__file__).resolve().parents[4]/'cad/cad-draw-2d/scripts'
    if (scripts/'review181.py').is_file():sys.path.insert(0,str(scripts))
    review={}
    try:
        from review181 import handoff
        for p in files:review[p.stem]=handoff(out/'review181'/p.stem,et=out/(p.stem+'.et.json'),native=p)
    except ImportError:review=dict(status='HOLD',approved=False,reason='FULL_ENGINE_REQUIRED')
    write(out/'manifest.json',dict(status='REVIEW',approved=False,scope='ET_CAPTURE',review181=review,inputs={p.name:v for p,v in before.items()}))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',nargs='+',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--reader',type=Path,required=True)
    args=parser.parse_args()
    run(args.files,args.out,args.reader)
