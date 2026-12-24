"""Reopen the local DWG proof. Reconcile geometry, source agreement and actual text independently."""
from pathlib import Path
from collections import Counter
import math,re,sys,json
from decimal import Decimal as D
import numpy as np
import shapely as sh
import ezdxf
from requirements161 import need,load,hash_file,compile_file
from requirements161geom import ledger,one
from draft_check import check_geometry,native_dimensions,collision_report,plotted,visible,linepath
from legibility157 import analyze
from draft_sources import projection,compare
from ifc_cut import grouped


def parse_rows(actual,spec,key):
    """Reverse-parse every native table cell by semantic role, never from the renderer."""
    a={rule['type']:rule for rule in spec['clauses']}
    need(len(actual)==18 and all(len(row)==3 for row in actual),'SCHEDULE_SHAPE')
    need(actual[0]==['LIMITS IN mm    /    TEXTURE IN um','',''] and actual[1]==['REF','FEATURE','DESIGN REQUIREMENT'],'TABLE_BASIS')
    def get(index,kind,label):
        ref,feature,content=actual[index]
        need((ref,feature)==(a[kind]['id'],label),'TABLE_TARGET '+label)
        if key=='DE-M':
            need(not re.search(r'(?<=\d)\.(?=\d)',content),'DECIMAL_SEPARATOR')
            content=re.sub(r'(?<=\d),(?=\d)','.',content)
        return content
    def values(index,kind,label):
        raw=get(index,kind,label)
        need(re.fullmatch(r'-?\d+(?:\.\d+)? TO -?\d+(?:\.\d+)?',raw),'INTERVAL '+label)
        return tuple(map(D,raw.split(' TO ')))
    def numeric(xs):return tuple(D(str(x)) for x in xs)
    def d(x):return format(D(str(x)).normalize(),'f')
    hole=values(2,'fit','F1 BORE');pin=values(3,'fit','P1 PIN')
    f=a['fit']
    need(hole==numeric(f['bore_limits']) and pin==numeric(f['pin_limits']),'TABLE_FIT_LIMITS')
    need(get(4,'fit','FIT TYPE')==f['intent'],'TABLE_INTENT')
    # Check extremal combinations rather than repeating a single subtraction.
    diffs=[h-p for h in hole for p in pin]
    need(values(5,'fit','GAP F1-P1')==(min(diffs),max(diffs)),'TABLE_FIT_GAP')
    g=a['parallel'];s=a['surface'];edge=a['chamfer'];t=a['thread'];c=a['chain']
    need(get(6,'parallel','FACE B')=='PARALLEL '+d(g['value'])+' TO '+g['datum'],'TABLE_GDT')
    need(get(7,'surface','BORE F1')=='%s %s UM MAX / FINAL'%(s['parameter'],d(s['value'])),'TABLE_TEXTURE')
    need(get(8,'chamfer','ENTRY E1')=='%s X %s DEG / ONE EDGE'%(d(edge['leg']),d(edge['angle_deg'])),'TABLE_CHAMFER')
    need(get(9,'thread','T1 PAIR')=='%dX M%s X %s - %s %s'%(t['count'],d(t['major']),d(t['pitch']),t['class'],t['hand']),'TABLE_THREAD')
    need(get(10,'thread','PILOT')=='D%s / %s %s'%(d(t['pilot']),'THRU' if t['through'] else 'BLIND',d(t['drill_depth'])),'TABLE_PILOT')
    need(get(11,'thread','THREAD')=='FULL %s / RUNOUT %s'%(d(t['effective']),d(t['runout'])),'TABLE_ENGAGEMENT')
    bands=[]
    for i,row in enumerate(c['terms'],12):
        b=values(i,'chain',row['field'])
        need(b==numeric(row['limits']),'TABLE_CHAIN')
        bands.append(b)
    possible=[l-x-y for l in bands[0] for x in bands[1] for y in bands[2]]
    need(values(15,'chain','RIGHT REF')==(min(possible),max(possible)),'TABLE_CLOSURE')
    need(get(16,'material','MATERIAL')==a['material']['grade'],'TABLE_MATERIAL')
    need(get(17,'process','FINAL')==a['process']['instruction'],'TABLE_ROUTE')


def frame(doc,measures,rule,key):
    unit=25.4 if key=='US-M' else 1.
    entries=[r for r in measures if r['kind']=='FCF']
    entities=list(doc.modelspace().query('TOLERANCE'))
    need(len(entries)==len(entities)==1 and visible(doc,entities[0]),'FRAME_COUNT')
    x=entries[0];e=entities[0]
    need(x['text']==e.dxf.content and x['id']==e.dxf.handle,'FRAME_DISPLAY')
    fields=x['text'].split('%%v')
    need(len(fields)==3 and fields[0]==r'{\Fgdt;f}' and fields[-1]==rule['datum']=='A','FRAME_DANGLING')
    value=fields[1].replace(',','.') if key=='DE-M' else fields[1]
    need(re.fullmatch(r'0\.\d+',value) and D(value)*D(str(unit))==D(str(rule['value'])),'FRAME_VALUE')
    need(np.linalg.norm(np.array(x['at'])*unit-[176,130])<.001,'FRAME_LOCATION')
    bbox=np.array(x['box'])*unit
    need(6.9<=bbox[3]-bbox[1]<=7.1 and bbox[2]<228 and bbox[1]>118 and bbox[3]<142,'FRAME_BOUNDS')
    # Exactly one deliberate contact at the left side of the frame. No line may cross the glyph area.
    interior=sh.box(*(bbox+[.15,.15,-.15,-.15]))
    for s in doc.modelspace().query('LINE LWPOLYLINE'):
        line=sh.LineString(linepath(s,unit)) if s.dxftype()=='LINE' else sh.LineString(np.array(s.get_points('xy'))*unit)
        need(not interior.intersects(line),'FRAME_INTRUSION')
    doc.modelspace().unlink_entity(e)
    return x['text']


def geometry(doc,source,m,key):
    f=25.4 if key=='US-M' else 1.
    L,W,T=[m[k] for k in ('length','width','thickness')]
    ox,oy=122-L/2,95-T/2;origin=np.array([ox,199-W/2])
    def measured(layer,o):
        group=[linepath(e,f)-o for e in doc.modelspace() if e.dxf.layer==layer]
        return grouped(group)
    plan=measured('V01',origin)
    compare(projection(one(source),[0,0,1],[1,0,0]),plan,.003,'PLAN_FROM_STEP')
    # Construct the expected section from measured axial faces, not from the plotted polygon list.
    material=sh.box(0,0,L,T)
    for hole in m['pilots']:
        x=hole['x'];r=hole['diameter']/2
        material=material.difference(sh.box(x-r,T-hole['depth'],x+r,T+1))
    r=m['bore']/2;h=m['chamfer'];c=L/2
    cut=sh.Polygon([(c-r,-1),(c+r,-1),(c+r,T-h),(c+r+h,T),(c-r-h,T),(c-r,T-h)])
    material=material.difference(cut)
    compare(material.boundary,measured('V02',[ox,oy]),.001,'SECTION_FROM_FACES')
    hatches=[]
    for hatch in doc.modelspace().query('HATCH'):
        need(len(hatch.paths)==1,'FILL_LOOP')
        hatches.append(sh.Polygon(np.array(hatch.paths[0].vertices)[:,:2]*f-[ox,oy]))
    need(sh.symmetric_difference(sh.union_all(hatches),material).area<.001,'MATERIAL_MASK')
    lines=[linepath(e,f) for e in doc.modelspace().query('LINE')]
    def witness(a,b):
        need(sum(min(np.linalg.norm(x-np.array([a,b])),np.linalg.norm(x-np.array([b,a])))<.002 for x in lines)==1,'FEATURE_LEADER')
    x=m['pilots'][0]['x']+ox;pr=m['pilots'][0]['diameter']/2
    witness([x+pr*.6,199+pr*.8],[x+15,219])
    witness([122+.8*(r+h),199+.6*(r+h)],[158,226])
    witness([122-r,95],[95,120])
    witness([154,oy+T],[163,130]);witness([163,130],[176,130])
    witness([ox+26-2.3,oy],[ox+26+2.3,oy])
    return round(float(material.area),5)


def audit(src,page,key,approved):
    src=Path(src);page=Path(page);n=page/'native'
    spec=load(src/'card.json')
    model=ledger(src/'plate.step',src/'pin.step',load(src/'release.json'))
    result=compile_file(src/'card.json',model,approved)
    proof=load(page/'proof.json');measures=load(n/'measured.json')
    need(proof['profile']==key and proof['source']==model['models']['plate'],'PAGE_REVISION')
    doc=ezdxf.readfile(n/'readback.dxf')
    tables=[r for r in measures if r['kind']=='TABLE']
    need(len(tables)==1,'TABLE_COUNT')
    rows=tables[0]['rows']
    parse_rows(rows,spec,key)
    native=list(doc.modelspace().query('ACAD_TABLE'))
    need(len(native)==1 and visible(doc,native[0]),'TABLE_LAYER')
    printed=[e.plain_text() for e in native[0].virtual_entities() if e.dxftype()=='MTEXT']
    need(printed==[s for row in rows for s in row if s],'TABLE_DISPLAY')
    g=frame(doc,measures,result['clauses']['parallel'],key)
    metrics=check_geometry(proof,doc)
    material=geometry(doc,src/'plate.step',model['geometry'],key)
    dim=native_dimensions(proof,doc,measures)
    f=25.4 if key=='US-M' else 1.
    m=model['geometry'];xs=[p['x'] for p in m['pilots']]
    numbers=sorted([round(e.get_measurement()*f,5) for e in doc.modelspace().query('DIMENSION')])
    need(numbers==sorted([m['length'],m['width'],m['thickness'],m['bore'],xs[0],xs[1]-xs[0]]),'MEASUREMENTS')
    info=analyze(page)
    need(not info['text_collisions'] and 'SMALL_TEXT' not in info['flags'],'READABILITY')
    need(all(r['text']==g and r['layers']==['fine'] for r in info['near_lines']),'TEXT_LINE')
    labels=[e.dxf.text for e in doc.modelspace().query('TEXT')]
    need(approved[:10].upper() in labels and result['part']+'   /   '+result['drawing']+'   /   '+result['rev'] in labels,'TITLE_REVISION')
    need('TRIAL ONLY' in labels if result['synthetic'] else 'REVIEW' in labels,'REVIEW_MARK')
    evidence=plotted(n/'sheet.pdf',proof)
    need(evidence['failures']==0,'PLOT_GAP')
    need(hash_file(src/'card.json')==approved,'SOURCE_CHANGED')
    return dict(case=result['part'],profile=key,fit=result['fit'],fit_gap_mm=result['gap'],right_mm=result['right'],
                controlled_clauses=len(result['clauses']),rows=len(rows)-2,dimensions=dim,table_cells=len(printed),
                tolerance=g,material_mm2=material,paths=metrics['total'],rings=metrics['loops'],printed=evidence['visible_samples'],
                frame_leader_contact=len(info['near_lines']),source=approved,status='REVIEW',approved=False,
                files={fn:hash_file(n/fn) for fn in ['sheet.pdf','sheet.dwg','readback.dxf','measured.json']})

if __name__=='__main__':
    src,page,profile,digest=sys.argv[1:5]
    print(json.dumps(audit(src,page,profile,digest),indent=1))
