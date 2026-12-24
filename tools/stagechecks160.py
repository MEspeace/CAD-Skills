"""Mutate enrolment and geometry separately. Require a specific rejection diagnostic."""
from pathlib import Path
import sys,json,copy,traceback
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import ezdxf
from stationcheck160 import basis,match_rows,read_map
from sizecheck157 import verify_table
from verify159 import reference
from native14 import read,backend,digest
from draft154 import save


def scenarios(step,reg,profile,folders):
    low,known=basis(step,read(reg));unit=25.4 if profile=='US-M' else 1.
    groups=[]
    for p in folders:
        data=next(v['rows'] for v in read(p/'native/measured.json') if v['kind']=='TABLE')
        groups.append((data[1][6][0],data[2:]))
    def replay(items):
        seen=set()
        for key,table in items:
            match_rows(table,known,unit,profile,key,seen)
        if seen!=set(known):raise ValueError('STATION160_MISSING')
    def reject(items,label):
        try:replay(items)
        except ValueError as e:
            if not str(e).startswith('STATION160_'+label):raise
            return
        raise ValueError('FAILED_TO_DETECT_'+label)
    replay(groups);n=0;edits=[];same_count=0
    for i,(key,table) in enumerate(groups):
        for j,row in enumerate(table):
            n+=1
            # Retain the other rows, even when multiple walls have the same coordinates.
            modified=copy.deepcopy(groups)
            modified[i][1].pop(j)
            try:reject(modified,'MISSING')
            except ValueError as e:
                if not str(e).startswith('STATION160_TAG_ORDER'):raise
            if len(table)>1:
                modified=copy.deepcopy(groups);modified[i][1][j]=table[(j+1)%len(table)]
                reject(modified,'DUPLICATE');same_count+=1
            for col in (3,4,5,6,7,8):
                bad=copy.deepcopy(groups);entry=bad[i][1][j]
                v=float(entry[col].replace(',','.'))+.147/unit
                entry[col]=('%.5f'%v).replace('.',',' if profile=='DE-M' else '.')
                reject(bad,'COORD_')
            shuffled=copy.deepcopy(groups);shuffled[i][1].reverse();replay(shuffled)
    return dict(removed=n,duplicated_in_place=same_count,shifted=n*6,equivalent=n,detected=n*7+same_count)


def native(h,k,profile,step,reg,folders):
    dest=h/'stationfault'/k
    source=max(folders,key=lambda p:len(read(p/'proof.json')['native']['rows']))
    plan=read(source/'proof.json')['native'];rows=plan['rows']
    fixture=rows[2]
    offset=.147/(25.4 if profile=='US-M' else 1.)
    old=fixture[3];new=('%.5f'%(float(old.replace(',','.'))+offset)).replace('.',',' if profile=='DE-M' else '.')
    fixture[3]=new
    if not (dest/'native').exists():
        backend(source/'draft.dxf',dest/'native',plan,h.parent/'1.5.7/bin/CadReview14.dll',plot=False)
    doc=ezdxf.readfile(dest/'native/readback.dxf')
    tab=next(m['rows'] for m in read(dest/'native/measured.json') if m['kind']=='TABLE')
    verify_table(doc,tab)
    if tab[2][3]!=new or old==new:raise ValueError('NOT_CHANGED')
    low,known=basis(step,read(reg))
    try:match_rows(tab[2:],known,25.4 if profile=='US-M' else 1.,profile,tab[1][6][0],set())
    except ValueError as ex:
        if not str(ex).startswith('STATION160_COORD_'):raise
        return dict(case=k,profile=profile,old=old,new=new,expected_mm=.147,detected=str(ex),dwg_sha256=digest(dest/'native/sheet.dwg'))
    raise ValueError('MISSED')


if __name__=='__main__':
    h=Path(sys.argv[1]);mode=sys.argv[2]
    for k in sys.argv[3:]:
        g=h/('retry' if k=='NFC163' else 'maps')/k
        key=read(h/'master'/k/'status.json')['profile']
        args=h/'samples'/(k+'.step'),h/'sizes'/k/'1/machining159.json'
        folders=sorted(p.parent for p in g.glob('*/checks.json'))
        fn=h/'stationfault'/k;fn.mkdir(exist_ok=True,parents=True)
        try:
            if mode=='native':r=native(h,k,key,*args,folders)
            else:r=scenarios(*args,key,folders)
            save(fn/(mode+'.json'),r)
            print(k,r['detected'],flush=True)
        except Exception as e:traceback.print_exc()
