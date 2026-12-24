"""Model first. An imported STEP has no independent brief and cannot get three passes."""
from pathlib import Path
import argparse,json
from native14 import read,write,digest
from draft_sources import require


def groups(plan,ids):
    """Group only when both views can actually be enlarged and remain readable."""
    from reading157 import select_layout
    boxes=[v['bounds'] for v in plan['views']]
    left=[i-1 for i in ids]
    while left:
        first=left.pop(0)
        candidates=[]
        for j in left:
            s,_,_=select_layout(boxes,plan['profile'],(first,j))
            spans=[[abs(b-a)/s for a,b in zip(*boxes[i])] for i in (first,j)]
            if s<plan['scale'] and all(max(z)>=49 and min(z)>=17 for z in spans):
                candidates.append((s,j))
        if candidates:
            _,j=min(candidates);left.remove(j)
            yield (first,j)
        else:yield (first,)


def enlarge(root,dll):
    import reading157,tiles159
    plan,doc=reading157.validated_master(root)
    ids=read(root/'readability.json')['pages'][0]['tiny_views']
    axes=reading157.local_axes(doc,plan['scale'],25.4 if doc.units==1 else 1.,plan['views'])
    sheet=root/'details';seq=list(groups(plan,ids))
    for i,views in enumerate(seq,1):
        reading157.render(root,sheet/str(i),views,i,doc,plan,axes,dll,0)
    tiles159.run(root,sheet,root/'strip',dll,1+len(seq)+len(read(root/'status.json')['pages']))


def verify_details(root,details,strip):
    import reading157,tiles159
    from legibility157 import analyze
    plan,_=reading157.validated_master(root)
    ids=analyze(root/'1')['tiny_views']
    seq=list(groups(plan,ids));pending=set()
    for i,views in enumerate(seq,1):
        p=details/str(i)
        reading157.validate(root,p,views)
        result=analyze(p)
        require(not set(result['flags'])-{'ENLARGE'},'DETAIL_READABILITY')
        pending.update(views[j-1] for j in result['tiny_views'])
    for j,idx in enumerate(sorted(pending),1):
        p=strip/str(j)
        require(tiles159.verify(root,p)['view']==idx,'STRIP_VIEW')
    for folder,n in [(details,len(seq)),(strip,len(pending))]:
        require({x.name for x in folder.glob('*') if x.is_dir()}=={str(i+1) for i in range(n)},'DETAIL_SEQUENCE')
    return dict(full=len(seq),strip=len(pending),covered_views=ids)


def imported(step,root,key,projection,route):
    from audit157 import review
    from ingest170 import verify
    from legibility157 import analyze
    require(read(root/'route.json')==route,'ROUTE_CHANGED')
    info=verify(step,root)
    report=review(step,root,key,projection,route,'1.7.0')
    for i in range(1,len(report['pages'])+1):
        require(not set(analyze(root/str(i))['flags'])-({'ENLARGE'} if i==1 else set()),'READABILITY')
    coverage=verify_details(root,root/'details',root/'strip')
    return dict(status='PARTIAL',profile=key,projection=projection,model=info,
        source_model='UNKNOWN',source_drawing='UNKNOWN',model_drawing='PASS',
        scope='IMPORTED_GEOMETRY_ONLY',reason='NO_INDEPENDENT_BRIEF',approved=False,
        coverage=coverage,observations=report)


def run(a):
    if a.mode=='brief':
        from brief161 import execute,verify
        if a.verify:return verify(a.source,a.out,a.profile,a.projection)
        return execute(a.source,a.out,a.profile,a.projection,a.dll,a.plan_only)
    from model157 import inventory,plan
    from draft157 import build,finish
    from ingest170 import verify
    if a.verify:require(a.route is not None,'EXTERNAL_ROUTE_REQUIRED')
    src=inventory(a.source)
    route=read(a.route) if a.route else plan(src,a.variant,a.legs)
    require(route['source']==digest(a.source),'SOURCE_CHANGED')
    if not a.verify:
        if a.plan_only:
            from model157 import decode
            decode(src,route)
            a.out.mkdir(exist_ok=False,parents=True);write(a.out/'route.json',route)
            return dict(status='PLAN_ONLY',approved=False)
        require(a.dll and a.dll.is_file(),'DLL_REQUIRED')
        b=build(a.source,a.out,a.profile,a.title,a.projection,a.dll,route,revision='1.7.0')
        require(b['status']=='PENDING_AUDIT',b.get('reason','DRAWING_FAILED'))
        verify(a.source,a.out)
        status=finish(a.source,a.out,a.profile,a.projection,route,'1.7.0')
        require(status['status']=='NATIVE_REVIEW',status.get('reason','AUDIT_FAILED'))
        enlarge(a.out,a.dll)
    return imported(a.source,a.out,a.profile,a.projection,route)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['brief','step']);p.add_argument('source',type=Path)
    p.add_argument('--profile',required=True,choices=[k+'-M' for k in 'CN ISO EN DE UK US JP'.split()])
    p.add_argument('--projection',required=True,choices=['first','third'])
    p.add_argument('--out',type=Path,required=True);p.add_argument('--dll',type=Path)
    p.add_argument('--title',default='MODEL REVIEW');p.add_argument('--route',type=Path)
    p.add_argument('--variant',type=int,choices=range(6),default=0)
    p.add_argument('--legs',type=int,choices=range(2,7),default=3)
    x=p.add_mutually_exclusive_group()
    x.add_argument('--verify',action='store_true');x.add_argument('--plan-only',action='store_true')
    a=p.parse_args()
    if not a.verify and a.out.exists():p.error('Fresh output directory required')
    try:result=run(a)
    except Exception as exc:result=dict(status='HOLD',approved=False,reason=str(exc)[:320])
    if not a.verify and a.out.is_dir():write(a.out/'decision.json',result)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    return {'PLAN_ONLY':0,'REVIEW':2,'PARTIAL':3}.get(result['status'],1)

if __name__=='__main__':raise SystemExit(main())
