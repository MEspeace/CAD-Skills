"""One STEP case, multi-region review and native recheck. Exit 2 is REVIEW, never approval."""
import argparse,json
from pathlib import Path
from draft157 import build,finish
from draft154 import save
from draft_sources import require
from native14 import read,digest
from model157 import inventory,plan,decode
from detail158 import export
import face160,station160,stationcheck160
import multi159,verify159,reading157,tiles159,size159,sizecheck159


def run(step,dest,key,projection,title,dll,route=None,variant=0,legs=3):
    dest.mkdir(parents=True,exist_ok=False)
    result=dict(version='1.6.0-local',status='HOLD',approved=False)
    try:
        source=inventory(step);sha=digest(step)
        require(key in ('CN-M','ISO-M','DE-M','UK-M','US-M','JP-M','EN-M'),'PROFILE')
        if route is None:route=plan(source,variant,legs)
        require(route.get('source')==sha,'STEP_CHANGED')
        decode(source,route)
        m=dest/'master'
        job=build(step,m,key,title,projection,dll,route,revision='1.6.0')
        require(job['status']=='PENDING_AUDIT',job.get('reason','MASTER_DRAFT'))
        master=finish(step,m,key,projection,route,'1.6.0')
        require(master['status']=='NATIVE_REVIEW',master.get('reason','MASTER_CHECK'))
        num=len(master['pages'])
        joint=dest/'joint'
        layout=multi159.solve(read(m/'1/proof.json'),step)
        count=0
        if layout['status']=='LAYOUT':
            doc=reading157.validated_master(m)
            joint.mkdir();save(joint/'layout.json',layout)
            for i,p in enumerate(multi159.draw(*doc,layout,title,num+1,revision='1.6.0'),1):export(p,joint/str(i),dll)
            audit=verify159.check(step,m,joint);save(joint/'audit.json',audit)
            num+=2;count=len(layout['zones'])
        else:
            # Sparse inputs still receive a complete master and size evidence.
            # Never silently drop a requested dense detail.
            save(dest/'unplaced.json',layout)
            require(all(t=='NO_DENSE_REGION' for t in layout.get('reasons',[])),'DETAIL_REQUIRES_REVIEW')
        full=dest/'full'
        reading157.run(m,full,dll,extra_pages=2 if count else 0)
        num+=len(read(full/'layout.json')['pages'])
        if job['solids']==1:
            pages,info=size159.pages(step,key,title,num+1,full=True);files=[]
            for i,p in enumerate(pages,1):
                f=dest/'sizes'/str(i);export(p,f,dll);files.append(f)
            evidence=sizecheck159.check(step,key,files,full=True)
            save(dest/'sizes/audit.json',evidence)
            num+=len(files)
            prior=files[0]/'machining159.json'
            panels,summary=face160.pages(step,key,title,num+1,prior)
            sites=[]
            for j,p in enumerate(panels,1):
                path=dest/'face'/str(j);export(p,path,dll);sites.append(path)
            if sites:
                more=face160.check(step,key,sites,prior)
                save(dest/'face/audit.json',more)
                result.update(analytic=more['analytic'],sampled=more['sampled'],trim_review=more['trim_review'])
                num+=len(sites)
            else:require(not evidence['review_faces'],'MISSING_FACE_EVIDENCE')
            maps=station160.make(step,m,prior,dest/'maps',dll,num+1)
            located=stationcheck160.check(step,m,prior,maps)
            save(dest/'maps/audit.json',located)
            num+=len(maps)
            result.update(stations=located['stations'],features=evidence['features'],
                design_pending=info['production_missing'],feature_rows=evidence['printed'])
            require(evidence['printed']==evidence['features'],'FEATURE_OMISSION')
        if read(full/'layout.json')['status']=='NEEDS_DETAIL':
            sheets=tiles159.run(m,full,dest/'tiles',dll,num+1)
            require(sheets,'MISSING_TILES');num+=len(sheets)
        require(sha==digest(step),'SOURCE')
        result.update(source=sha,profile=key,projection=projection,status='REVIEW',windows=count,pages=num)
    except Exception as exc:result.update(error=type(exc).__name__,reason=str(exc)[:425])
    save(dest/'status.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path);p.add_argument('--profile',required=True)
    p.add_argument('--title',required=True);p.add_argument('--projection',required=True,choices=['first','third'])
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dll',type=Path,required=True)
    p.add_argument('--route',type=Path);p.add_argument('--variant',type=int,default=0);p.add_argument('--legs',type=int,default=3)
    p.add_argument('--tangent-check',action='store_true',help='check shared cylindrical silhouettes by STEP rays')
    a=p.parse_args()
    route=read(a.route) if a.route else plan(inventory(a.step),a.variant,a.legs)
    if a.tangent_check:route['gap160']=True
    out=run(a.step,a.out,a.profile,a.projection,a.title,a.dll,route,a.variant,a.legs)
    print(json.dumps(out,ensure_ascii=False))
    raise SystemExit(2 if out['status']=='REVIEW' else 1)
