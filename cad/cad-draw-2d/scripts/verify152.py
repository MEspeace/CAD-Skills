"""Compare issue sheets with independent registers. Requires JSON-normalized input."""
from collections import Counter
import numpy as np
import shapely as sh
from draft_sources import require
from proof151 import coverage,quantitative

def extended(reg,plans,seal):
    kind=reg['kind'];select=lambda k:[p for p in plans if p['mode']==k]
    rows=lambda k:[t for p in select(k) for t in p['native']['rows'][2:]]
    items=lambda k:[t for p in select(k) for t in p['linked_items']]
    unit=25.4 if plans[0]['unit']=='in' else 1.
    if kind=='part':
        from process152 import audit_forms
        metrics=audit_forms(reg,seal)
        require(reg['forms']==items('HOLE FORM REVIEW'),'FEATURE_LIST')
        require(rows('HOLE FORM REVIEW')==[[t['key'],t['axis'],str(len(t['segments'])),t['forms'][0],t['access'],t['operation']] for t in reg['forms']],'HOLE_FORM_TABLE')
        for p in select('HOLE FORM REVIEW'):
            link=p['notes'][0]
            t=next((t for t in p['linked_items'] if t['key']==link['key']),None)
            require(t and t['axis']==link['axis'],'MISMATCHED_AXIAL_SLICE')
            centre=np.insert(t['centre'],'XYZ'.index(t['axis']),0.)
            values=np.asarray(link['frame'])@centre
            require(np.allclose(values,[link['coordinate'],link['offset'],0.],rtol=0,atol=1.e-5),'AXIAL_CENTRE')
            require(p['views'][0]['proof']['section_mm2']>0,'AXIAL_SECTION')
        return metrics
    if kind=='assembly':
        from section152 import check_section
        c=reg['cut'];check_section(c)
        pages=select('ASSEMBLY CUT')
        require(len(pages)==1 and pages[0]['views'][1]['proof']==c and c['objects']==items('ASSEMBLY CUT'),'SECTION_PROOF')
        require([(t['item'],t['definition']) for t in c['objects']]==[(t['item'],t['code']) for t in reg['occurrences']],'CUT_IDENTITY')
        view=pages[0]['views'][1];solids={t['item']:t for t in c['objects'] if t['role']=='cut'}
        area=Counter()
        for ring in view['rings']:
            i=ring['item']
            require(i in solids and ring['hatch']==solids[i]['hatch'],'PATTERN_REFERENCE')
            area[i]+=sh.Polygon(ring['outer'],ring['holes']).area
        require(set(solids)==set(area) and all(abs(area[i]-s['proof']['drawn_mm2'])<.001 for i,s in solids.items()),'MISSING_MATERIAL')
        quantitative(rows('ASSEMBLY CUT'),[[str(i),s['definition'],str(int(s['hatch'][0])),s['proof']['section_mm2']] for i,s in solids.items()],unit**2,5)
        return dict(cut_bodies=len(solids),pairs=c['angle_pairs'],rings=len(view['rings']),behind_mm=c['behind_mm'])
    if 'facades' in reg:
        fac=reg['facades'];v=fac['views']
        require([a['name'] for a in v]==['FROM -Y','FROM +X','FROM +Y','FROM -X'] and v==items('ELEVATIONS'),'ELEVATION_SET')
        views=[q for p in select('ELEVATIONS') for q in p['views']]
        require(len(views)==4,'ELEVATION_COUNT')
        for a,b in zip(v,views):
            require(all(a[n]==b[n] for n in ['name','exact_box','proof']),'ELEVATION_LINK')
        levels=reg['storeys']
        require(sorted({t['z_mm'] for t in levels})==sorted({h+1200 for h in reg['levels_mm'] if abs(h+1200-reg['cut_z_mm'])>.01}),'LEVEL_COVERAGE')
        require([t for t in levels if not t['empty']]==items('STOREY PLAN'),'STOREY_LINK')
        ids={x['id'] for x in fac['items']}
        require(all(set(t['ids'])<=ids and (len(t['ids'])==0)==t['empty'] for t in levels),'UNKNOWN_LEVEL_OBJECT')
        stairs=reg['stair_flights']
        require(stairs==items('STAIR CHECK'),'STAIR_MAP')
        quantitative(rows('STAIR CHECK'),[[str(t['id']),str(t['risers'] or '-'),str(t['treads'] or '-'),t['rise_mm'],t['step_mm'],t['run_mm'],t['going_mm'],t['review']] for t in stairs],unit,4 if unit>1 else 2)
        for t in stairs:
            if 'centres_mm' not in t:continue
            d=np.diff(t['centres_mm'],axis=0).mean(0)
            require(max(abs(t['step_mm']-d[2]),abs(t['going_mm']-np.linalg.norm(d[:2])))<.01,'TREAD_SPACING')
            if None not in (t['rise_mm'],t['run_mm']):
                bad=max(abs(t['rise_mm']-t['step_mm']),abs(t['run_mm']-t['going_mm']))>.1
                require(t['review']==('CONFLICT' if bad else 'MATCH'),'UNREPORTED_STAIR_CONFLICT')
        return dict(elevations=4,elements=len(ids),extra_plans=len(items('STOREY PLAN')),empty=sum(t['empty'] for t in levels),
                    stair_conflicts=sum(t['review']=='CONFLICT' for t in stairs))
    labels=reg['spaces']
    require(items('ROOM INDEX')==labels,'ROOM_TAGS')
    quantitative(rows('ROOM INDEX'),[[t['tag'],t['text'],*np.subtract(t['point_mm'],reg['origin_mm'])] for t in labels],unit,4 if unit>1 else 2)
    for p in select('ROOM INDEX'):
        points={a['key']:a['anchor_mm'] for a in p['notes'] if 'key' in a}
        require(all(t['tag'] in points and np.linalg.norm(np.subtract(points[t['tag']],t['point_mm']))<.001 for t in p['linked_items']),'ROOM_ANCHOR')
    return dict(rooms=len(labels))

def verify(reg,plans,seal):
    a=coverage(reg,plans)
    a['detail']=extended(reg,plans,seal)
    return a
