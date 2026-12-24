"""Native fault injection in disposable copies. Never use these files for production."""
import sys,traceback,ezdxf
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from jobs171 import NAMES
from startup171 import read,write
from draw171 import render

MATRIX={'CN':['wrong part title','crossed part leaders'],'ISO':['missing visible edge','quantity drift'],
        'EN':['wrong drawing number','wrong balloon'],'DE':['wrong visible lineweight','unapproved signature'],
        'UK':['swapped dimension tiers','incorrect frame margins'],'US':['inch as millimetres','A1 on A3 media'],
        'JP':['substituted font','wrong assembly title']}

def mutate(k,role,doc,plan):
    m=doc.modelspace();block=list(m.query('INSERT'))[0]
    if role=='part':
        if k=='CN':block.get_attrib('NAME').dxf.text='支承底板'
        elif k=='ISO':
            rows=list(m.query('*[layer=="V01"]'));m.delete_entity(next(e for e in rows if e.dxftype()=='CIRCLE'))
        elif k=='EN':block.get_attrib('NUMBER').dxf.text='EN-17-80'
        elif k=='DE':doc.layers.get('V01').dxf.lineweight=18
        elif k=='UK':
            for j,e in enumerate(list(m.query('DIMENSION'))[:4]):
                e.dxf.defpoint=e.dxf.defpoint+(0,11 if j==3 else -11,0)
                e.render()
        elif k=='US':doc.units=4
        elif k=='JP':doc.styles.get('SCRIPT171').dxf.font='arial.ttf'
    else:
        if k=='CN':
            lines=m.query('LINE[layer=="CALLOUT"]')
            lines[0].dxf.start,lines[1].dxf.start=lines[1].dxf.start,lines[0].dxf.start
        elif k=='ISO':plan['rows'][3][3]='3'
        elif k=='EN':m.query('TEXT[layer=="CALLOUT"]')[0].dxf.text='2'
        elif k=='DE':block.get_attrib('APPROVED').dxf.text='UNAUTH'
        elif k=='UK':m.query('LWPOLYLINE[layer=="BORDER"]')[0].translate(2,0,0)
        elif k=='US':plan['paper']=[420,297]
        elif k=='JP':block.get_attrib('NAME').dxf.text='位置決め板'
    return MATRIX[k][int(role=='assembly')]

def run(args):
    h,k,role=args
    try:
        src=h/'candidate'/k/role;loc=h/'faults'/k/role;loc.mkdir(parents=True,exist_ok=False)
        plan=read(src/'native-plan.json');doc=ezdxf.readfile(src/'draft.dxf')
        label=mutate(k,role,doc,plan)
        doc.saveas(loc/'draft.dxf');write(loc/'native-plan.json',plan)
        write(loc/'fault.json',dict(fault=label,approved=False))
        render(loc,h/'bin/CadReview14.dll');print(k,role,label,flush=True)
    except Exception:
        (h/('fault-'+k+'-'+role+'.err')).write_text(traceback.format_exc(),'utf8')
        print(k,role,'FAILED',flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1]);ks=sys.argv[2:] or list(NAMES)
    with ProcessPoolExecutor(2) as pool:list(pool.map(run,[(h,k,r) for k in ks for r in ('part','assembly')]))
