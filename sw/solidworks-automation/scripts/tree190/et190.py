"""Dimension obligations for recovered native trees. Geometry proof must be checked separately."""
from pathlib import Path
from fractions import Fraction
import json,sys,math
from engtokens import read,unpack
from plan190 import sha,check
def expected(p,change=0):
    kind=p['kind'];ref={}
    def values(owner,**kwargs):
        for k,v in kwargs.items():
            tag=k+'@'+owner;check(tag not in ref,'ambiguous driver');ref[tag]=abs(v)
    if kind=='plate':
        a,b,c=p['stock_mm']
        values('PlateBaseSketch',SpanX=a,SpanY=b);values('PlateBase',Thickness=c+change)
        for op in p['operations']:
            x,y,d,b=map(op.get,['x','y','a','b']);name=op['id']+'_'+op['kind']
            if op['kind'] in ('slot_x','slot_y'):
                horizontal=op['kind']=='slot_x';dx=(d-b)/2 if horizontal else 0;dy=0 if horizontal else (d-b)/2
                ux=d-b if horizontal else b;uy=b if horizontal else d-b
                values(name+'_WebSketch',PosX=x-ux/2,PosY=y-uy/2,SpanX=ux,SpanY=uy)
                values(name+'_StartSketch',PosX=x-dx,PosY=y-dy,BoreDia=b)
                values(name+'_EndSketch',PosX=x+dx,PosY=y+dy,BoreDia=b)
            else:
                values(name+'Sketch',PosX=x,PosY=y,BoreDia=d)
                if op['kind']=='blind':values(name,PocketDepth=op['depth'])
                if op['kind']=='counterbore':
                    values(name+'_SeatSketch',PosX=x,PosY=y,BoreDia=b)
                    values(name+'_Seat',PocketDepth=op['depth'])
    elif kind=='profile':
        outline=p['profile'];values('Blank',Thickness=p['stock_mm'][2]+change)
        if len(outline['outline'])==1:values('BlankSketch',OutsideDia=outline['outline'][0]['diameter'])
        elif len(outline['outline'])==4 and all(sk['kind']=='line' and min(abs(a-b) for a,b in zip(sk['start'],sk['end']))<1.e-9 for sk in outline['outline']):
            values('BlankSketch',BlankLength=p['stock_mm'][0],BlankWidth=p['stock_mm'][1])
        groups={}
        for i,hole in enumerate(outline['holes'],1):
            dia=hole['diameter'];g=groups.setdefault(dia,len(groups)+1);owner='Bores'+str(g)+'Sketch'
            label='BoreDia'+str(g)
            if label+'@'+owner not in ref:values(owner,**{label:dia})
            for axis,coord in zip('XY',hole['center']):
                if abs(coord)>1e-7:values(owner,**{'Center'+axis+str(i):coord})
    elif kind=='pin':
        values('StemSketch',StemDia=p['d']);values('Stem',Length=p['height'])
        values('PinHeadSketch',HeadDia=p['other']);values('PinHead',HeadHeight=p['head'])
    elif kind=='sleeve':
        values('BushSketch',OuterDia=p['d']);values('Bush',Length=p['height']);values('BushBoreSketch',InsideDia=p['other'])
    else:raise ValueError('unknown member')
    return ref

def inspect(folder,et,name,ext):
    node=unpack(read(et/(name+'.et.json')));native=folder/(name+'.'+ext)
    raw=et/'raw'/(name+'.json')
    check(node['header']['domain']=='solidworks' and node['header']['project']==name,'wrong ET')
    check(node['files']==dict(native=sha(native),readback=sha(raw)),'stale ET')
    return node['nodes']

def dimensions(nodes,expected):
    found={};claimed=set()
    for key,entry in nodes.items():
        if entry['kind']!='measurement':continue
        q,=entry['deps'];dim=entry['data'];value=nodes[q]['data']
        check(q not in claimed and nodes[q]['kind']=='quantity' and dim['unit']==value['unit']=='m' and value['base']=='mm','invalid quantity')
        claimed.add(q);value_mm=Fraction(value['value'])
        check(value_mm==Fraction(value['raw'])*1000,'units mismatch')
        title='@'.join(dim['id'].split('@')[:2])
        check(title not in found and title.endswith('@'+dim['feature']),'ambiguous ET')
        found[title]=float(value_mm)
    check(claimed=={k for k,t in nodes.items() if t['kind']=='quantity'},'unaccounted quantity')
    rows=[]
    for key in sorted(found.keys()|expected.keys()):
        ok=key in found and key in expected and abs(expected[key]-found[key])<1e-5
        rows.append(dict(id=key,expected_mm=expected.get(key),observed_mm=found.get(key),status='OK' if ok else 'FLAG'))
    return rows
def poses(folder,et,plan):
    nodes=inspect(folder,et,plan['id'],'SLDASM')
    observed={}
    for key,item in nodes.items():
        if item['kind']!='occurrence':continue
        d=item['data'];definition=nodes[d['ref']]['data'];name=definition['name']
        check(name not in observed and Path(name).name==name and sha(folder/name)==definition['file_hash'],'unsupported repeated definition or stale part')
        observed[name]=list(map(float,d['pose']))
    expected={p['id']+'.SLDPRT':p for p in plan['parts']}
    check(observed.keys()==expected.keys(),'missing assembly reference')
    rows=[]
    for name,pose in observed.items():
        x,y,z=expected[name]['offset']
        target=[1.,0.,0.,x,0.,1.,0.,y,0.,0.,1.,z];error=max(abs(q-a) for q,a in zip(target,pose))
        rows.append(dict(file=name,expected=target,observed=pose,status='OK' if error<1e-6 else 'FLAG'))
    return rows
def audit(folder,et,plan):
    checks={};locations=[]
    for p in plan['parts']:
        for suffix,delta in ([('',0),('_edit',1)] if p['kind'] in ('plate','profile') else [('',0)]):
            name=p['id']+suffix;nodes=inspect(folder,et,name,'SLDPRT')
            checks[name]=dimensions(nodes,expected(p,delta))
    if len(plan['parts'])>1:locations=poses(folder,et,plan)
    count=sum(len(r) for r in checks.values())
    flags=sum(1 for item in sum(checks.values(),[])+locations if item['status']!='OK')
    return dict(status='HOLD' if flags else 'REVIEW',approved=False,dimensions=count,flags=flags,records=checks,poses=locations)

if __name__=='__main__':
    root,et,plan=map(Path,sys.argv[1:4])
    data=audit(root,et,read(plan))
    with (root/'et-check.json').open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,allow_nan=False,indent=1)
    print(root.name,data['status'],data['dimensions'],len(data['poses']),data['flags'])
