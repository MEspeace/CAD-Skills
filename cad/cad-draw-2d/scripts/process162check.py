"""Independent numerical and source checks over AutoCAD actual measurements."""
from pathlib import Path
from decimal import Decimal as D
from itertools import product
from collections import Counter
import numpy as np
import ezdxf,shapely as sh
from draft_check import visible,linepath,native_dimensions,check_geometry,plotted
from requirements161check import frame,geometry
from requirements161 import load,need,hash_file
from process162 import compile_case
from legibility157 import analyze
from draft_sources import compare
from ifc_cut import grouped

# This reader uses drawing keys, not the rendering functions or planner's row list.
SLOTS=[
 [('10 S1','PROC',['RAW L','RAW W','RAW T','T AFTER A']),
  ('10 S1','SET',['CREATE']),('20 S2','FINAL',['L','W','T','F1 X','F1 Y']),('20 S2','PROC',['BORE PRE']),
  ('30 S3','SET',['PROCESS']),('30 S3','PROC',['D SHIFT','BORE OUT','RADIAL','PER SIDE'])],
 [('40 S4','CHECK',['RESEAT']),('40 S4','FINAL',['BORE F1','F1 RA','EDGE E1','B TO A']),
  ('50 S4','FINAL',['T1 LEFT','T1 PITCH','T1 Y']),('50 S4','PROC',['PILOT D','DEPTH']),
  ('50 S4','FINAL',['T1 PAIR','T1 FULL']),('60 S5','PAIR',['MATE P1']),
  ('60 S5','REF',['D GAP','T1 RIGHT']),('60 S5','FINAL',['GRADE'])]]

def check_rows(rows,n,design,route,key):
    need(len(rows)==18 and rows[:2]==[['OPERATION LIMITS IN mm','','',''],['OP SET','ROLE','ITEM','CONTROL']],'TABLE_COLUMNS')
    expected=[(op,role,name) for op,role,items in SLOTS[n-1] for name in items]
    fields={}
    for row,(op,kind,name) in zip(rows[2:],expected,strict=True):
        need(len(row)==4 and row[2]==name and name not in fields,'ROW_MISSING_OR_REORDERED')
        need(row[0]==op,'OPERATOR_OR_SETUP '+name)
        need(row[1]==kind,'DIMENSION_ROLE '+name)
        if key=='DE-M':
            need('.' not in row[3],'DECIMAL_MARK')
            fields[name]=row[3].replace(',','.')
        else:fields[name]=row[3]
    b=route['bands'];q={i['type']:i for i in design['clauses']}
    def band(name,values):
        raw=fields[name].split(' TO ')
        need(len(raw)==2 and tuple(map(D,raw))==tuple(D(str(v)) for v in values),'LIMIT '+name)
    def match(name,text):need(fields[name]==text,'PROCESS_TEXT '+name)
    def fmt(v):return format(D(str(v)).normalize(),'f')
    def ends(v):return list(map(lambda t:D(str(t)),v))
    if n==1:
        match('CREATE','A  X0  Y0');match('PROCESS',route['treatment'])
        for label,source in [('RAW L','raw_l'),('RAW W','raw_w'),('RAW T','raw_t'),('T AFTER A','stock_t'),
                             ('W','w'),('T','t'),('F1 X','x'),('F1 Y','y'),('BORE PRE','rough'),('D SHIFT','drift')]:
            band(label,b[source])
        band('L',q['chain']['terms'][0]['limits'])
        # Independently enumerate both treatment extrema, both design limits,
        # worst radial displacement on either side and both rough diameters.
        scatter=D(str(route['max_radial_shift']))
        match('RADIAL','MAX '+fmt(scatter))
        post=[x+y for x,y in product(ends(b['rough']),ends(b['drift']))]
        stock=[(diameter-out)/D('2')+direction*scatter
               for diameter,out,direction in product(ends(q['fit']['bore_limits']),post,[-1,1])]
        band('BORE OUT',[min(post),max(post)])
        band('PER SIDE',[min(stock),max(stock)])
        lo,hi=ends(b['allowance'])
        need(lo<=min(stock) and max(stock)<=hi,'STOCK_LIMITS')
    else:
        match('RESEAT','A X0 Y0 / L W T')
        t=q['thread'];f=q['fit'];terms=q['chain']['terms']
        match('F1 RA',fmt(q['surface']['value'])+' um MAX')
        match('EDGE E1',fmt(q['chamfer']['leg'])+' X '+fmt(q['chamfer']['angle_deg'])+' DEG')
        match('B TO A','PARALLEL '+fmt(q['parallel']['value']))
        band('BORE F1',f['bore_limits']);band('MATE P1',f['pin_limits'])
        band('T1 LEFT',terms[1]['limits']);band('T1 PITCH',terms[2]['limits'])
        band('T1 Y',b['hole_y']);band('PILOT D',b['pilot'])
        match('DEPTH',('THRU ' if t['through'] else 'BLIND ')+' TO '.join(map(fmt,b['depth'])))
        match('T1 PAIR','%dX M%s X %s %s %s'%(t['count'],fmt(t['major']),fmt(t['pitch']),t['class'],t['hand']))
        match('T1 FULL','MIN %s / RUNOUT %s'%(fmt(t['effective']),fmt(t['runout'])))
        need(min(ends(b['depth']))-D(str(t['runout']))>=D(str(t['effective'])),'SHORT_THREAD')
        gaps=[h-p for h,p in product(ends(f['bore_limits']),ends(f['pin_limits']))]
        rem=[l-a-p for l,a,p in product(*(ends(v['limits']) for v in terms))]
        band('D GAP',[min(gaps),max(gaps)]);band('T1 RIGHT',[min(rem),max(rem)])
        match('GRADE',q['material']['grade'])
    return dict(Counter(row[1] for row in rows[2:]))


def rough_bounds(doc,m,pre,unit):
    L,W,T=[m[k] for k in ('length','width','thickness')]
    a=122-L/2;R=float(pre)/2
    def paths(layer):return grouped([linepath(e,unit) for e in doc.modelspace() if e.dxf.layer==layer])
    outer=sh.box(a,199-W/2,a+L,199+W/2)
    circle=sh.Point(122,199).buffer(R,quad_segs=256)
    compare(outer.difference(circle).boundary,paths('V01'),.002,'ROUGH_PLAN')
    shape=sh.box(a,95-T/2,a+L,95+T/2).difference(sh.box(122-R,40,122+R,142))
    compare(shape.boundary,paths('V02'),.001,'ROUGH_CUT')
    fill=sh.union_all([sh.Polygon(np.array(r.vertices)[:,:2]*unit) for e in doc.modelspace().query('HATCH') for r in e.paths])
    need(fill.symmetric_difference(shape).area<.001,'ROUGH_MATERIAL')
    return [L,W,T,L/2,W/2,float(pre)]


def check_sheet(src,folder,key,page,approved):
    src=Path(src);folder=Path(folder);n=folder/'native'
    data=compile_case(src,approved);design=data['design'];route=data['route'];m=design['geometry']
    spec=load(src/'card.json')
    proof=load(folder/'proof.json');measured=load(n/'measured.json')
    need(proof['profile']==key,'PROFILE')
    doc=ezdxf.readfile(n/'readback.dxf')
    tables=[m for m in measured if m['kind']=='TABLE']
    need(len(tables)==1,'TABLE_MISSING')
    rows=tables[0]['rows']
    counts=check_rows(rows,page,spec,route,key)
    objects=list(doc.modelspace().query('ACAD_TABLE'))
    need(len(objects)==1 and visible(doc,objects[0]),'TABLE_INVISIBLE')
    visible_text=[e.plain_text() for e in objects[0].virtual_entities() if e.dxftype()=='MTEXT']
    need(visible_text==[v for row in rows for v in row if v],'TABLE_DISPLAY')
    u=25.4 if key=='US-M' else 1.
    if page==1:
        need(not doc.modelspace().query('TOLERANCE'),'EARLY_GDT')
        goal=rough_bounds(doc,m,route['rough_nominal'],u)
        g=None
    else:
        g=frame(doc,measured,design['clauses']['parallel'],key)
        goal=[m['length'],m['width'],m['thickness'],m['pilots'][0]['x'],
              m['pilots'][1]['x']-m['pilots'][0]['x'],m['bore']]
    geom=check_geometry(proof,doc)
    if page==2:geometry(doc,src/'plate.step',m,key)
    total=native_dimensions(proof,doc,measured)
    dims=list(doc.modelspace().query('DIMENSION'))
    need(total==6 and sorted(round(e.get_measurement()*u,5) for e in dims)==sorted(goal),'DIMENSION_SET')
    dia=[e.get_measurement()*u for e in dims if e.dxf.text not in ('','<>',None)]
    need(len(dia)==1 and abs(dia[0]-goal[-1])<.00001,'BORE_STAGE')
    labels=[e.dxf.text for e in doc.modelspace().query('TEXT')]
    need(route['route']+'   /   '+route['issue'] in labels and approved[:10].upper() in labels,'ROUTE_REFERENCE')
    need('OP 10 - 30' in labels if page==1 else 'OP 40 - 60' in labels,'STAGE_TITLE')
    if page==2:
        need('S4   /   '+route['finish']+' F1   /   STOP IF RECHECK FAILS' in labels,'FINAL_OPERATION')
    need(not design['synthetic'] or 'TRIAL ONLY' in labels,'DISCLAIMER')
    info=analyze(folder)
    need(not info['text_collisions'] and 'SMALL_TEXT' not in info['flags'],'READABILITY')
    need(all(r['text']==g and r['layers']==['fine'] for r in info['near_lines']),'TEXT_LINE')
    evidence=plotted(n/'sheet.pdf',proof)
    need(not evidence['failures'],'PLOT_GAP')
    return dict(profile=key,page=page,part=design['part'],scope='REVIEW',approved=False,
                limits=data['stock_mm'],route=approved,roles=counts,paths=geom['total'],rings=geom['loops'],
                dimensions=total,frames=int(page==2),cells=len(visible_text),plotted=evidence['visible_samples'],
                files={f:hash_file(n/f) for f in ['sheet.dwg','sheet.pdf','readback.dxf','measured.json']})
