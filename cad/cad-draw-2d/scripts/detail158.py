"""Build the indexed local view pair into a new folder using a verified master."""
from pathlib import Path
import argparse,subprocess
from draft_sources import require
from draft154 import save
from native14 import read,digest,backend
from reading157 import validated_master
from draft_check import check_page
from legibility157 import analyze
from layout158 import make
from focus158 import search


def export(p,folder,dll):
    proof=p.build(folder);save(folder/'proof.json',proof)
    proof=read(folder/'proof.json')
    ck=dict(initial=check_page(folder,proof,False))
    if dll:
        n=folder/'native'
        backend(folder/'draft.dxf',n,proof['native'],dll)
        ck['native']=check_page(n,proof,True)
        ck.update(dwg_hash=digest(n/'sheet.dwg'),pdf_hash=digest(n/'sheet.pdf'),readback_hash=digest(n/'readback.dxf'))
        subprocess.run(['pdftoppm','-singlefile','-scale-to','2400','-png',n/'sheet.pdf',n/'sheet'],capture_output=True,check=True)
        result=analyze(folder);save(folder/'readability.json',result)
        require(not result['flags'],'PAPER '+str(result['flags']))
    save(folder/'checks.json',ck)
    return len(proof['dimensions'])


def run(step,src,dst,dll,features=True):
    m,doc=validated_master(src)
    st=read(src/'status.json')
    require(digest(step)==m['source']==st['source_sha256'],'STEP_CHANGED')
    d=search(m,step)
    pages=make(m,doc,d,st['title'],len(st['pages'])+1,features)
    dst.mkdir(parents=True,exist_ok=False)
    save(dst/'focus.json',d)
    count=[]
    for i,p in enumerate(pages,1):
        count.append(export(p,dst/str(i),dll))
    save(dst/'draft.json',dict(status='PENDING_AUDIT' if dll else 'DRAFT_ONLY',dimensions=count,approved=False))
    return count


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for s in ['step','source','out']:a.add_argument(s,type=Path)
    a.add_argument('--dll',type=Path)
    ar=a.parse_args();print(run(ar.step,ar.source,ar.out,ar.dll))
