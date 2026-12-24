"""ET first-party bridge from a read-only SOLIDWORKS capture. No native file is written."""
from pathlib import Path
import argparse,subprocess
from engtokens import write,read,pack,unpack,canon
from engtokens.core import require,file_hash
from engtokens.native import solidworks

def run(files,out,exe,*,human_review=False):
    require(files and len({p.stem.casefold() for p in files})==len(files),'unique document stems required')
    before={p:file_hash(p) for p in files}
    out.mkdir(exist_ok=False,parents=True)
    subprocess.run([str(exe.resolve()),str((out/'raw').resolve()),*[str(p.resolve()) for p in files]],check=True)
    require(before=={p:file_hash(p) for p in files},'SW_CHANGED')
    for p in files:
        snap=solidworks(p,out/'raw'/(p.stem+'.json'),p.stem)
        wire=pack(snap);require(canon(unpack(wire))==canon(snap),'roundtrip')
        write(out/(p.stem+'.et.json'),wire)
    manifest=dict(status='REVIEW',approved=False,scope='ET_CAPTURE',inputs={p.name:v for p,v in before.items()})
    import sys
    scripts=Path(__file__).resolve().parents[4]/'cad/cad-draw-2d/scripts'
    results={}
    if (scripts/'review181.py').is_file():
        sys.path.insert(0,str(scripts))
        from review181 import handoff
        for p in files:
            results[p.stem]=handoff(out/'review181'/p.stem,human_review=human_review,et=out/(p.stem+'.et.json'),native=p)
    manifest['review181']=results
    manifest['independent_review']='REVIEW' if len(results)==len(files) and all(
        entry['status']=='REVIEW' for entry in results.values()) else 'HOLD'
    if not results:manifest['reason']='FULL_ENGINE_REQUIRED'
    write(out/'manifest.json',manifest)
    return manifest
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('files',nargs='+',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--reader',type=Path,required=True)
    parser.add_argument('--review',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--human-review',action='store_true',help='Also create a human checklist per model')
    args=parser.parse_args()
    result=run(args.files,args.out,args.reader,human_review=args.human_review)
    print('ET_CAPTURE',result['status'],'engineering_review='+result['independent_review'])
