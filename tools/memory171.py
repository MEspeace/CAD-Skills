"""In-memory controls run against native readbacks. File reopens are counted separately."""
from pathlib import Path
from copy import deepcopy
from jobs171 import NAMES
from startup171 import read,write,check
import sys,ezdxf
import audit171 as a

def gate(function):
    try:function()
    except ValueError as exc:return str(exc)[:190]
    raise RuntimeError('missed alteration')

def check_case(h,k,role):
    g=h/'candidate'/k;loc=h/'reopen'/k/role/'native'
    task=read(h/'requests'/(k+'.json'));cfg=check(task,g);s=cfg['sheets'][role]
    f=s['factor'];doc=ezdxf.readfile(loc/'readback.dxf');raw=read(loc/'measured.json')
    brief=a.read_source(task['brief'],task['profile'],task['projection']);stock=brief['stock_mm']
    z=stock[2] if role=='part' else stock[2]+sum(task['assembly_mm'][x] for x in ('head_height','sleeve_height'))
    orig=a.locate(s,stock,z);step=g/(role+'.step')
    failures={};controls=[]
    styles=lambda:a.layout(s,doc,raw,cfg['regional'])
    amounts=lambda:a.dimensions(task,s,doc,raw,orig,stock,z)
    table=lambda:a.table(task,s,doc,raw,step,orig,z,brief)
    geometry=lambda:a.geometry171check.verify(step,doc,orig,f)
    # Equivalent endpoint reversal must preserve a line's geometric meaning.
    line=next(e for e in doc.modelspace() if e.dxf.layer.endswith('-HID') and e.dxftype()=='LINE')
    u,v=line.dxf.start,line.dxf.end;line.dxf.end,line.dxf.start=u,v
    geometry();controls.append('reversed hidden')
    line.dxf.end=line.dxf.end+(line.dxf.start-line.dxf.end).normalize(.147/f)
    failures['hidden gap 0.147 mm']=gate(geometry)
    line.dxf.start,line.dxf.end=u,v
    layer=doc.layers.get('V02-HID')
    for attr,new in [('plot',0),('linetype','Continuous'),('lineweight',50)]:
        old=getattr(layer.dxf,attr);setattr(layer.dxf,attr,new)
        failures['layer '+attr]=gate(styles);setattr(layer.dxf,attr,old)
    old=doc.header['$LTSCALE'];doc.header['$LTSCALE']=old*25.4
    failures['dash scale']=gate(styles);doc.header['$LTSCALE']=old
    attr=doc.modelspace().query('INSERT')[0].get_attrib('REV')
    tag=next(x for x in raw if x.get('tag')=='REV')
    original=attr.dxf.text;attr.dxf.text=tag['value']='B'
    failures['stale revision']=gate(styles)
    attr.dxf.text=tag['value']=original
    dim=next(x for x in raw if x['kind']=='DIM')
    old=dim['values'];dim['values']=['24.2']
    failures['display override']=gate(amounts);dim['values']=old
    old=dim['linearFactor'];dim['linearFactor']=25.4
    failures['compensating unit factor']=gate(amounts);dim['linearFactor']=old
    fields=next(x for x in raw if x['kind']=='TABLE')
    old=fields['rows'][2][2];fields['rows'][2][2]='BAD'
    failures['table substitution']=gate(table);fields['rows'][2][2]=old
    if role=='assembly':
        hits,n=a.leaders(s,doc,step,orig[0],z)
        no,part=hits[0];hits[0]=(hits[1][0],part)
        failures['wrong item at first ray']=gate(lambda:a.bom171.verify(task[role]['bom'],fields['rows'][2:],hits,n))
    raw.reverse();styles();amounts();table();controls.append('reordered measurements')
    return dict(failures=failures,controls=controls,approved=False)

if __name__=='__main__':
    h=Path(sys.argv[1])
    for k in sys.argv[2:] or NAMES:
        for role in ('part','assembly'):
            info=check_case(h,k,role);print(k,role,len(info['failures']),flush=True)
            p=h/'memory'/k;p.mkdir(parents=True,exist_ok=True)
            write(p/(role+'.json'),info)
