"""Mutate separate native copies. Detection is based on semantics, never the changed hash."""
from cases162 import *
from borecheck162 import catalogue,get_context,parse_row,coverage
from native14 import read,backend
from draft154 import save
import traceback,ezdxf

DEFECT={'NVU320':(1,'REPEAT_DIM','DUPLICATE_LOCATION'),
        'NAT40':(2,'WRONG_OWNER','WRONG_SHEET_LINK'),
        'NVU431':(1,'LABEL','INDEX_MOVED'),
        'NUM67':(1,'LOST_CROSS','CENTRE'),
        'NFC163':(1,'INCH','UNITS'),
        'TriCN':(3,'STEP_END','SEGMENT_VALUE'),
        'TriUS':(2,'OVERRIDE','OVERRIDE_OR_NONLINEAR_DIMENSION'),
        'NAT31':(2,'NO_HIDDEN','COUNT BORE_HID'),
        'NVC225':(1,'LOST_LOCATION','MISSING_LOCATION'),
        'NUM82':(1,'NO_EDGE','COUNT BORE_FACE')}


def inject(d,plan,defect):
    m=d.modelspace()
    def first(layer):return next(e for e in m if e.dxf.layer==layer)
    def dim():return next(iter(m.query('DIMENSION')))
    if defect=='REPEAT_DIM':m.add_entity(dim().copy())
    elif defect=='WRONG_OWNER':plan['rows'][2][-2]='02'
    elif defect=='LABEL':next(t for t in m.query('TEXT') if t.dxf.text=='01').translate(10,4,0)
    elif defect=='LOST_CROSS':m.delete_entity(next(e for e in m.query('LINE') if e.dxf.layer in ('center','short_axis')))
    elif defect=='INCH':d.units=4
    elif defect=='STEP_END':plan['rows'][2][4]='49.8'
    elif defect=='OVERRIDE':dim().dxf.text='2.0000'
    elif defect=='NO_HIDDEN':m.delete_entity(first('V01-HID'))
    elif defect=='LOST_LOCATION':m.delete_entity(dim())
    elif defect=='NO_EDGE':m.delete_entity(first('V01'))
    else:raise ValueError(defect)


def freeze(row):
    for q in row['locations']:q['key']=tuple(q['key'])
    row['links']=[(tuple(q),s) for q,s in row['links']]
    return row


def trial(h,k):
    j,defect,expected=DEFECT[k]
    home=final(h,k);step,master,reg,base=paths(h,k);folder=home/str(j);src=folder/'native'
    out=h/'faults'/k
    cat=catalogue(step,master,reg,base)
    pages=[freeze(x) for x in read(home/'audit.json')['pages']]
    good=ezdxf.readfile(src/'readback.dxf');ctx=get_context(step,master,good)
    def observe(doc,data):
        pages[j-1]=parse_row(doc,data,ctx,cat,str(j).zfill(2));return coverage(cat,pages)
    observe(good,read(src/'measured.json'))
    if not (out/'native/readback.dxf').exists():
        out.mkdir(exist_ok=False,parents=True)
        draft=ezdxf.readfile(folder/'draft.dxf');plan=read(folder/'proof.json')['native']
        inject(draft,plan,defect)
        draft.saveas(out/'wrong.dxf')
        backend(out/'wrong.dxf',out/'native',plan,h.parent/'1.5.7/bin/CadReview14.dll',plot=False)
    bad=ezdxf.readfile(out/'native/readback.dxf')
    try:observe(bad,read(out/'native/measured.json'))
    except ValueError as exc:
        if not str(exc).startswith(expected):raise
        fail=str(exc)
    else:raise ValueError('MISSED '+k)
    row=dict(sample=k,page=j,fault=defect,reason=fail,control='REVIEW',detected=True)
    result=out/'result.json'
    if result.exists():
        if read(result)!=row:raise ValueError('CHANGED_FINDING '+k)
    else:save(result,row)
    return row


if __name__=='__main__':
    h=Path(sys.argv[1]);failed=[]
    for key in (sys.argv[2:] or DEFECT):
        try:print(trial(h,key),flush=True)
        except Exception:failed.append(key);traceback.print_exc()
    if failed:raise ValueError('INCOMPLETE '+str(failed))
