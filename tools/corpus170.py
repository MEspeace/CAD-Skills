"""Research corpus, pinned STEP and scope. One isolated worker per AutoCAD instance."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,traceback
from corpus163 import save,read,detail,fault,replay
from jobs170 import angle
CASES={'CN':('YAT39','YAT64'),'ISO':('YFC167','YVU511'),'EN':('YVU553','YVU64'),
       'DE':('YAT44','YAF133'),'UK':('YUM83','YVH85'),'US':('YAT35','YMJ41'),'JP':('YVU302','YMJ43')}


def main(job):
    from draft157 import build,finish
    from native14 import digest
    from ingest170 import verify
    h,region,k,mode=job
    step=h/'samples'/(k+'.step');target=h/'master'/k;dll=h.parents[1]/'1.5.7/bin/CadReview14.dll'
    try:
        if mode=='model':
            variant=2 if k=='YUM83' else 0
            route=read(h/'pre'/(k+f'_{variant}_3.json'));assert route['ok']
            src=read(h/'samples'/(k+'.json'));assert src['sha256']==digest(step)
            key=region+'-M';view=angle(region)
            save(h/'scope'/(k+'.json'),dict(id=k,profile=key,projection=view,
                source=src['sha256'],provenance=src['url'],design_brief=None,scope='IMPORTED_GEOMETRY_ONLY',
                view_axes=route['route']['axes'],body_count=route['solids'],limit='NO_ORIGINAL_DESIGN_REQUIREMENTS'))
            z=build(step,target,key,k,view,dll,route['route'],revision='1.7.0')
            if z['status']=='PENDING_AUDIT':z=finish(step,target,key,view,route['route'],'1.7.0')
            else:save(target/'status.json',z)
            assert z['status']=='NATIVE_REVIEW',z.get('reason')
            verify(step,target)
            replay(h,k)
            print('MASTER',region,k,len(z['pages']),flush=True)
        if mode=='detail':
            detail(h,k,dll);print('DETAIL',k,flush=True)
        if mode not in ('model','detail'):
            fault(h,k,dll,mode)
    except Exception as exc:
        (h/(mode+'-'+k+'.err')).write_text(traceback.format_exc(),'utf8')
        print('FAIL',region,k,str(exc)[:155],flush=True)


if __name__=='__main__':
    h=Path(sys.argv[1]);mode=sys.argv[2]
    names=[i.split('=') for i in sys.argv[3:]] or [(a,b) for i in range(2) for a,ls in CASES.items() for b in [ls[i]]]
    with ProcessPoolExecutor(2) as pool:list(pool.map(main,[(h,r,k,mode) for r,k in names]))
