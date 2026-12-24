"""Check all native dimensions by removing, repeating, and detaching them in memory.
This does not generate more DWGs and the originals are not edited."""
from cases162 import *
import copy,ezdxf
from borecheck162 import catalogue,get_context,parse_row,coverage,dimension_clearance
from native14 import read
from draft154 import save
from fault162 import freeze
from concurrent.futures import ProcessPoolExecutor

def rejected(callback,prefix):
    try:callback()
    except ValueError as exc:
        if not str(exc).startswith(prefix):raise
        return
    raise AssertionError('MISSED '+prefix)


def one(job):
    h,k=job
    src=final(h,k);step,m,reg,b=paths(h,k)
    data=read(src/'audit.json');pages=[freeze(x) for x in data['pages']]
    cat=catalogue(step,m,reg,b);coverage(cat,pages)
    passed=0;count=0;wrong_link=0;checks=[]
    for i,original in enumerate(pages[:]):
        n=src/str(i+1)/'native'
        doc=ezdxf.readfile(n/'readback.dxf');f=25.4 if doc.units==1 else 1.
        values=read(n/'measured.json');ctx=get_context(step,m,doc)
        def observation():
            pages[i]=parse_row(doc,values,ctx,cat,original['page'])
            return coverage(cat,pages)
        observation();dimension_clearance(doc,values);passed+=1
        # Arrows with a correct reading on the wrong point must fail too.
        for j,e in enumerate(doc.modelspace().query('DIMENSION')):
            pt=e.dxf.defpoint2
            e.dxf.defpoint2=pt+((.2/f,0,0) if round(e.dxf.angle/90)%2 else (0,.2/f,0))
            rejected(observation,('WITNESS_NOT_CENTRE','EDGE_NOT_REAL'))
            e.dxf.defpoint2=pt
            # These two bookkeeping mutations act on measured evidence.
            pages[i]=copy.deepcopy(original)
            row=pages[i]['locations'].pop(j);pages[i]['spans'].pop(j)
            rejected(lambda:coverage(cat,pages),'MISSING_LOCATION')
            pages[i]=copy.deepcopy(original);pages[i]['locations'].append(row)
            rejected(lambda:coverage(cat,pages),'DUPLICATE_LOCATION')
            pages[i]=original;count+=1
        for j,(sig,code) in enumerate(original['links']):
            pages[i]=copy.deepcopy(original);pages[i]['links'][j]=(sig,'98')
            rejected(lambda:coverage(cat,pages),'WRONG_SHEET_LINK')
            pages[i]=original;wrong_link+=1
        observation()
    print(k,passed,count,wrong_link,flush=True)
    return dict(id=k,clean=passed,endpoint=count,missing=count,duplicate=count,link=wrong_link)


if __name__=='__main__':
    h=Path(sys.argv[1])
    p=h/'draw/NVC225/4/native'
    rejected(lambda:dimension_clearance(ezdxf.readfile(p/'readback.dxf'),read(p/'measured.json')),'DIMENSION_STROKE_TEXT')
    with ProcessPoolExecutor(3) as pool:result=list(pool.map(one,[(h,k) for k in KEYS]))
    if (h/'sweep.json').exists():
        if read(h/'sweep.json')!=result:raise ValueError('SWEEP_CHANGED')
    else:save(h/'sweep.json',result)
