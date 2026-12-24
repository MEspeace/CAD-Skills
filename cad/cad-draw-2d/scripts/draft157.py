"""Single or multi-solid STEP -> native offset section, surface and size evidence.
Writes a fresh directory. Status is never upgraded without the separate reader."""
from pathlib import Path
import argparse,sys,re,subprocess
from model157 import plan,inventory,views
from sheet157 import main_page,assembly_sheet
from draft_sources import require
from draft_sheet import cards
from native14 import digest,backend,read
from draft154 import save
from draft_check import check_page
import size157,surface157

def build(step,out,profile,title,angle,dll,route=None,legs=3,variant=0,revision='1.5.7'):
    step=Path(step).resolve();out=Path(out).resolve()
    out.mkdir(exist_ok=False,parents=True)
    require(revision in ('1.5.7','1.5.8','1.5.9','1.6.0','1.7.0'),'REVISION')
    r=dict(status='HOLD',version=revision+'-local',profile=profile,projection=angle,title=title,approved=False,pages=[])
    try:
        require(profile in cards and profile.endswith('-M') and angle in ('first','third'),'PROFILE_PROJECTION')
        require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9 _.\\-]{0,22}',title),'TITLE')
        require(step.suffix.lower() in ('.step','.stp'),'STEP_ONLY')
        src=inventory(step)
        if revision=='1.7.0':
            from ingest170 import reopen
            src=reopen(src,step,out)
        m=src[4]
        basis=plan(src,variant,legs) if route is None else route
        save(out/'route.json',basis)
        r.update(source_sha256=m['sha256'],solids=m['solids'],kind='assembly' if m['solids']>1 else 'part',faces=m['faces'])
        vs=views(src,basis)
        pages=[main_page(step,profile,title,src,basis,vs,angle)]
        if len(src[1])>1:extra,features=assembly_sheet(profile,title,src)
        else:extra,features=size157.pages(step,profile,title,2)
        pages.extend(extra)
        surface,detail=surface157.pages(step,profile,title,1+len(pages))
        pages.extend(surface)
        save(out/'inventory.json',dict(**m,features=features,surface=detail))
        for i,p in enumerate(pages,1):
            loc=out/str(i);native=loc/'native'
            if revision!='1.5.7':
                for entity in p.entities:
                    if entity.get('value')=='REV   1.5.7':entity['value']='REV   '+revision
                p.notes=['REV   '+revision if x=='REV   1.5.7' else x for x in p.notes]
            drawing=p.build(loc);save(loc/'proof.json',drawing)
            persisted=read(loc/'proof.json')
            checks=dict(initial=check_page(loc,persisted,False))
            if dll:
                backend(loc/'draft.dxf',native,drawing['native'],dll)
                subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','1800',native/'sheet.pdf',native/'sheet'],check=True,capture_output=True,timeout=80)
                checks.update(native=check_page(native,persisted,True),dwg_hash=digest(native/'sheet.dwg'),
                              pdf_hash=digest(native/'sheet.pdf'),readback_hash=digest(native/'readback.dxf'))
            save(loc/'checks.json',checks)
            r['pages'].append(dict(page=i,mode=p.kind,dimensions=checks['initial']['dimensions']))
            print(title,i,p.kind,flush=True)
        require(digest(step)==m['sha256'],'INPUT_CHANGED')
        r['status']='PENDING_AUDIT' if dll else 'DRAFT_ONLY'
    except Exception as e:r.update(reason=str(e)[:420],error=type(e).__name__)
    save(out/'build.json',r)
    return r

def finish(step,out,profile,angle,route,revision='1.5.7'):
    out=Path(out)
    data=read(out/'build.json')
    try:
        from audit157 import review
        require(data['status']=='PENDING_AUDIT','INCOMPLETE_BUILD')
        require(data['version']==revision+'-local','SOURCE_REVISION')
        result=review(step,out,profile,angle,route,revision)
        save(out/'audit.json',result)
        from legibility157 import analyze,summary
        checks=[analyze(out/str(p['page'])) for p in data['pages']]
        data['readability']=summary(checks)
        data['enlargement_required']=bool(data['readability']['small_views'])
        save(out/'readability.json',dict(summary=data['readability'],pages=checks,approved=False))
        require(all(not (set(r['flags'])-{'ENLARGE'}) for r in checks),'PAPER_READABILITY')
        data.update(status='NATIVE_REVIEW',production_approved=False)
    except Exception as e:data.update(status='HOLD',reason=str(e)[:460])
    save(out/'status.json',data)
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--profile',required=True,choices=sorted(k for k in cards if k.endswith('-M')))
    p.add_argument('--projection',required=True,choices=['first','third'])
    p.add_argument('--title',default='OFFSET REVIEW')
    p.add_argument('--dll',type=Path);p.add_argument('--route',type=Path)
    p.add_argument('--legs',type=int,choices=range(2,7),default=3)
    p.add_argument('--probe',action='store_true',help='Supplement HLR with source-edge rays and torus support contours')
    p.add_argument('--occlusion',action='store_true',help='Check candidate view edges for closer faces using STEP rays')
    p.add_argument('--plan-only',action='store_true',help='Write a proposed route for independent review before drawing')
    p.add_argument('--variant',type=int,choices=range(6),default=0)
    a=p.parse_args()
    if a.out.exists():p.error('A fresh directory is required')
    spec=read(a.route) if a.route else plan(inventory(a.step),a.variant,a.legs)
    if a.probe:spec['probe']=True
    if a.occlusion:spec['occlusion']=True
    if a.plan_only:
        from model157 import decode
        decode(inventory(a.step),spec)
        a.out.mkdir(exist_ok=False,parents=True)
        save(a.out/'route.json',spec)
        print('PROPOSED',a.out/'route.json')
        sys.exit(0)
    r=build(a.step,a.out,a.profile,a.title,a.projection,a.dll,spec)
    if r['status']=='PENDING_AUDIT':r=finish(a.step,a.out,a.profile,a.projection,spec)
    else:save(a.out/'status.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    sys.exit(2 if r['status']=='NATIVE_REVIEW' else 1)
