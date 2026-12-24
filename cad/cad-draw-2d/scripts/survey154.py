"""Run a scoped IFC multi-discipline survey without claiming a complete floor plan."""
from pathlib import Path
import argparse
from draft153 import save
from native14 import read,digest,backend
from draft_check import check_page
from coord154 import inspect
from detail154 import survey,audit
from draft_sources import require

def run(source,folder,key,title='COORDINATION',extras=(),requirements=None,dll=None):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    files=[source,*extras];meta=dict(sha256=digest(source))
    st=dict(profile=key,status='HOLD',certified=False,pages=[],native=bool(dll))
    try:
        require(key.endswith('-A') and all(Path(f).suffix.lower()=='.ifc' for f in files),'ARCHITECTURE_IFC_REQUIRED')
        require(0<len(title)<=26 and title.isascii() and all(c.isalnum() or c in ' ._-' for c in title),'UNSAFE_TITLE')
        r,obj=inspect(files,read(requirements) if requirements else None)
        pages=survey(key,title,meta,r,obj,1)
        require(pages,'NO_SCOPED_DATA')
        save(folder/'register.json',r);plans=[]
        for ix,p in enumerate(pages,1):
            out=folder/str(ix);spec=p.build(out);save(out/'proof.json',spec)
            proof=read(out/'proof.json');plans.append(proof)
            checks=dict(initial=check_page(out,proof,False))
            if dll:
                backend(out/'draft.dxf',out/'native',spec['native'],dll)
                checks.update(native=check_page(out/'native',proof,True),dwg_hash=digest(out/'native/sheet.dwg'),pdf_hash=digest(out/'native/sheet.pdf'))
            save(out/'checks.json',checks)
            st['pages'].append(dict(page=ix,mode=p.kind,entities=checks['initial']['total']))
        save(folder/'coverage.json',audit(read(folder/'register.json'),plans))
        require([digest(x) for x in files]==[t['sha256'] for t in r['files']],'SOURCE_REVISION_CHANGED')
        st['status']='NATIVE_REVIEW' if dll else 'DXF_REVIEW'
    except Exception as e:
        st.update(reason=str(e)[:440],error=type(e).__name__)
    save(folder/'status.json',st)
    return st

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('source',type=Path)
    cli.add_argument('--profile',required=True);cli.add_argument('--out',required=True,type=Path)
    cli.add_argument('--title',default='COORDINATION');cli.add_argument('--trade',type=Path,action='append',default=[])
    cli.add_argument('--basis',type=Path);cli.add_argument('--dll',type=Path)
    x=cli.parse_args();result=run(x.source,x.out,x.profile,x.title,x.trade,x.basis,x.dll)
    print(result['status'],len(result['pages']),result.get('reason',''))
    raise SystemExit(1 if result['status']=='HOLD' else 2)
