"""Independent mechanical sheets from one STEP. Emit HOLD unless readback and independent acceptance both succeed."""
from pathlib import Path
import argparse,sys,re,subprocess,math
from native14 import backend,read,digest
from draft_sources import derive,require
from draft154 import save
from draft_sheet import cards
from draft_check import check_page
from layout156 import front_page,feature_pages

def build(source,folder,key,title,angle,dll):
    source=Path(source).resolve();folder=Path(folder).resolve()
    folder.mkdir(exist_ok=False,parents=True)
    info=dict(status='HOLD',profile=key,projection=angle,version='1.5.6-local',certified=False,pages=[])
    try:
        require(key in cards and key.endswith('-M') and angle in ('first','third'),'PROFILE_OR_PROJECTION')
        require(re.fullmatch(r'[A-Za-z0-9][ A-Za-z0-9_.-]{0,24}',title),'SHORT_TITLE_REQUIRED')
        require(source.suffix.lower() in ('.step','.stp'),'EXPECTED_STEP')
        vs,m=derive(source)
        require(not m['components'],'SINGLE_PART_ONLY')
        info.update(source_sha256=digest(source),faces=m['faces'],edition_hold=cards[key]['hold'])
        m['extended']=True
        pages=[front_page(source,key,title,vs,m,angle=='third')]
        pages+=feature_pages(key,title,m,2)
        save(folder/'source.json',m)
        for ix,page in enumerate(pages,1):
            root=folder/str(ix);plan=page.build(root)
            save(root/'proof.json',plan)
            plan=read(root/'proof.json')
            result=dict(initial=check_page(root,plan,False))
            if dll:
                loc=root/'native'
                backend(root/'draft.dxf',loc,plan['native'],dll)
                subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','1770',loc/'sheet.pdf',loc/'sheet'],capture_output=True,check=True,timeout=75)
                result.update(native=check_page(loc,plan,True),dwg_hash=digest(loc/'sheet.dwg'),pdf_hash=digest(loc/'sheet.pdf'))
            save(root/'checks.json',result)
            info['pages'].append(dict(page=ix,mode=page.kind,dimensions=result['initial']['dimensions']))
        require(digest(source)==m['sha256']==info['source_sha256'],'MODEL_CHANGED')
        info['status']='PENDING_AUDIT' if dll else 'DRAFT_ONLY'
    except Exception as e:info.update(status='HOLD',reason=str(e)[:390],error=type(e).__name__)
    save(folder/'generation.json',info)
    return info

def finish(source,folder,key,angle):
    from audit156 import review
    folder=Path(folder)
    info=read(folder/'generation.json')
    try:
        require(info['status']=='PENDING_AUDIT','UNVERIFIED_DRAFT')
        result=review(source,folder,key,angle)
        save(folder/'audit.json',result)
        info.update(status='NATIVE_REVIEW',design_approval=False)
    except Exception as e:info.update(status='HOLD',reason=str(e)[:490])
    save(folder/'status.json',info)
    return info

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('--out',required=True,type=Path)
    cli.add_argument('--profile',choices=sorted(k for k in cards if k.endswith('-M')),required=True)
    cli.add_argument('--title',default='MECHANICAL REVIEW')
    cli.add_argument('--projection',required=True,choices=['first','third'])
    cli.add_argument('--dll',type=Path)
    a=cli.parse_args()
    gen=build(a.source,a.out,a.profile,a.title,a.projection,a.dll)
    if gen['status']=='PENDING_AUDIT':
        status=finish(a.source,a.out,a.profile,a.projection)
    else:
        status=gen;save(a.out/'status.json',status)
    print(status['status'],len(status['pages']),status.get('reason',''))
    return 2 if status['status']=='NATIVE_REVIEW' else 1
if __name__=='__main__':sys.exit(main())
