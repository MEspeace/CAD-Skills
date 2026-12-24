"""Independent challenges against every positive readback in the main matrix.
No drawing recipe is supplied to the checker. The original documents are read-only."""
from recheck156 import *
from audit156 import check_front
def challenge(args):
    out,sample,case=args
    k=case['id'];step=sample/(k+'.step');loc=out/'cases'/k/'1/native'
    must(digest(step)==case['sha256'],'SOURCE')
    def validate(d):return check_front(step,loc,case['profile'],case['angle'],d)
    doc=ezdxf.readfile(loc/'readback.dxf')
    validate(doc)
    items=[]
    for layer in ['V01','V02','V03']:
        entities=[e for e in doc.modelspace() if e.dxf.layer==layer]
        longest=max(entities,key=lambda e:sh.LineString(poly(e)).length)
        copy=longest.copy()
        doc.modelspace().delete_entity(longest)
        try:validate(doc)
        except ValueError as exc:
            must('MISSING_'+layer in str(exc),'UNEXPECTED_FAULT '+str(exc))
            items.append(dict(view=layer,error=str(exc)))
        else:raise ValueError('MISSED_EDGE '+k+' '+layer)
        doc.modelspace().add_entity(copy)
    return dict(id=k,views=3,deleted=items)
if __name__=='__main__':
    root,samples=map(Path,sys.argv[1:3])
    tasks=[(root,samples,c) for c in read(root/'samples.json')]
    with ProcessPoolExecutor(max_workers=3) as pool:rows=list(pool.map(challenge,tasks))
    payload={'baseline':len(rows)*3,'blocked':sum(len(x['deleted']) for x in rows),'cases':rows}
    dest=root/'orthographic.json'
    if '--record' in sys.argv:
        with dest.open('x',encoding='utf8') as f:json.dump(payload,f,ensure_ascii=False,indent=1)
    else:must(payload==read(dest),'REPORT_CHANGED')
    print('verified',payload['baseline'],'blocked',payload['blocked'])
