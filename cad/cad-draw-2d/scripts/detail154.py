"""Node-specific review, including the limits of the evidence."""
from collections import Counter
import numpy as np
from draft_sources import require
from draft_sheet import Page,size,scale_for
from detail151 import table
from coord154 import block,paths_at

def ledger(r):
    trade=r.get('coordination',{})
    results=[]
    for t in r['nodes']:
        what=t['tag']
        if not t['stack']:scope='PLAN ONLY'
        else:scope=t['stack']['check']
        labels={'HEAD':'HEAD RETURN','SILL':'SILL END','JAMB':'JAMB RETURN','THRESHOLD':'THRESHOLD SEAL',
            'WALL / SLAB':'WALL UPSTAND','GLAZING PLAN':'FRAME PERIMETER','SWING PLAN':'DOOR PERIMETER'}
        for i,v in enumerate(t['views']):
            results.append(dict(id=what+'-'+str(i+1),tag=what,feature=t['feature_id'],source=v['name'],scope=scope,
                target_note=labels[v['name']],host=t['stack']['host'] if t['stack'] else None,
                waterproof='NO TRACE' if not trade.get('membrane_count') else 'CHECK TRACE',
                anchor='NO DATA' if not trade.get('anchors') else 'SEE ANCHORS',
                services='SEE SURVEY' if any(q['role']=='SERVICE' for q in trade.get('objects',[])) else 'NO MODEL',
                approved=False))
    return results

def ledger_table(t):
    return [t['id'],t['source'],str(t['host'] or '-'),t['scope'],t['target_note'],t['waterproof'],t['anchor'],t['services']]

def add(key,title,meta,r,start):
    r['control']=ledger(r)
    out=[]
    for i in range(0,len(r['control']),13):
        rows=r['control'][i:i+13]
        p=Page(key,title,1,meta,'NODE REVIEW',start+len(out))
        p.items=rows
        p.text(34,257,'NODE EVIDENCE    /    CHECK PROJECT DETAILS')
        table(p,'COORDINATION REGISTER',['ID','VIEW','HOST','LAYERS','DETAIL','SEAL','FIXING','MEP'],
              [ledger_table(t) for t in rows],[32,54,35,43,68,47,44,48],34,244)
        for j,t in enumerate(['NO TRACE   /   CONFIRM TERMINATIONS, CORNER RETURNS AND PENETRATION SEALS.',
            'NO DATA   /   CONFIRM ANCHOR TYPE, STRUCTURAL SUBSTRATE AND REINFORCEMENT.',
            'VERIFY OPENINGS, SERVICE INSULATION AND ACCESS BEFORE CLOSING THE DETAIL.',
            'MATCH IS A THICKNESS CHECK ONLY.   SOURCE IDENTIFIERS IN REGISTER.']):
            p.text(34,94-13*j,t,2.65)
        out.append(p)
    return out

def centre(obj):
    return obj['box'].mean(0)

def select_view(objects,focus):
    q=objects[focus];mid=centre(q)
    axis=np.argsort(np.ptp(q['box'],axis=0))
    for k in [int(x) for x in axis if x!=2]+[2]:
        for frac in (.017,0.,-.081):
            h=float(mid[k]+frac*np.ptp(q['box'][:,k]))
            try:
                view=paths_at(list(objects.values()),k,h)
                if any(x['key']==focus for x in view['proof']['items']):
                    return view
            except ValueError:pass
    raise ValueError('NO_DUAL_CUT '+focus)

def survey(key,title,meta,r,obj,start):
    pages=[];data=[]
    tests=r['services']
    for i in range(0,len(tests),12):
        batch=tests[i:i+12]
        focus=next((x['a'] for x in batch if x['finding']=='INTRUSION'),batch[0]['a'])
        view=select_view(obj,focus)
        data.append(('SERVICES',batch,view))
    if not tests and block('SERVICE',obj):
        view=select_view(obj,block('SERVICE',obj)[0]['key'])
        data.append(('SERVICES',[],view))
    for i in range(0,len(r['anchors']),12):
        batch=r['anchors'][i:i+12]
        # A common section when the anchor centres lie in a shared plane.
        base=[obj[t['id']] for t in batch]
        k=int(np.argmin(np.ptp([centre(o) for o in base],axis=0)[:2]))
        h=float(centre(base[0])[k])
        view=paths_at(list(obj.values()),k,h)
        used={x['key'] for x in view['proof']['items']}
        require(batch[0]['id'] in used,'ANCHOR_SECTION')
        data.append(('ANCHORS',batch,view))
    if r['seams'] or r['penetrations']:
        batch=r['seams']+r['penetrations']
        for i in range(0,len(batch),12):
            items=batch[i:i+12]
            a=obj[items[0]['a']]
            view=paths_at(list(obj.values()),1,float(centre(a)[1]))
            require(a['key'] in {t['key'] for t in view['proof']['items']},'MISSING_MEMBRANE')
            data.append(('WATER BARRIER',items,view))
    r['cuts']=[]
    for mode,rows,view in data:
        s=scale_for(max(size(view)/[168,139]),key)
        p=Page(key,title,s,meta,mode,start+len(pages))
        p.line(228,36,228,269)
        p.items=rows
        pl=view['proof'];q=p.locate(view,[129,157])
        p.dimension(q,0,-9);p.dimension(q,1,-9)
        p.text(33,257,'SECTION   /   '+'XYZ'[pl['axis']]+' = '+p.number(pl['level_mm'])+' '+p.unit.upper())
        p.text(33,242,'SOURCE FILES    '+str(len(r['files']))+'     CUT OBJECTS    '+str(len(pl['items'])),2.7)
        p.text(33,49,'GEOMETRY ONLY    /    VERIFY PROJECT REQUIREMENTS',2.7)
        val=lambda n:'-' if n is None else p.number(n,5)
        if mode=='SERVICES':
            cols=['MEP','HOST','GAP','FINDING']
            cells=[[t['a'],t['b'],val(t['distance_mm']),t['finding']] for t in rows]
            notes=['DISTANCE IS TO THE SOURCE SOLID','CHECK INSULATION AND OPENING LIMITS','CONTACT DOES NOT VERIFY A SEAL']
        elif mode=='ANCHORS':
            cols=['ID','HOST','SPAN','BAR GAP']
            cells=[[t['id'],t['host'] or '-',val(t['host_span_mm']),val(t['bar_gap_mm'])] for t in rows]
            notes=['SPAN   /   COMMON EXTENT ON LONG AXIS','VERIFY SUBSTRATE AND REBAR COVER','CAPACITY AND EFFECTIVE DEPTH UNKNOWN']
        else:
            cols=['FROM','TO','LAP / GAP','FINDING']
            cells=[[t['a'],t['b'],val(t['lap_span_mm'] if t.get('relation')=='CONTACT' and 'lap_span_mm' in t else t['distance_mm']),t.get('finding','PENETRATION')] for t in rows]
            notes=['CONTACT LAP OR SHORTEST GAP','SEE REGISTER FOR LAP AND RETURN DATA','VERIFY SEAL AT EVERY PENETRATION']
        table(p,mode+'   /   '+p.unit.upper(),cols,cells or [['-','-','-','NO NEAR PAIR']],[34,34,45,59],235,249)
        p.text(236,257,'FIELD CHECKS    /    HOLD')
        for j,note in enumerate(notes):p.text(236,96-19*j,note,2.7)
        r['cuts'].append(dict(mode=mode,proof=pl,rows=rows,table=p.native['rows']))
        pages.append(p)
    return pages

def audit(r,plans):
    require(not r['approved'] and all(x['sha256'] for x in r['files']),'RELEASE_OR_ORIGIN')
    from coord154 import compatible
    for doc in r['files'][1:]:compatible(r['files'][0]['frame'],doc['frame'])
    ids={o['key']:o for o in r['objects']}
    require(len(ids)==len(r['objects']),'DUPLICATE_TRADE_OBJECT')
    for t in r['services']+r['penetrations']+r['seams']:
        require(t['a'] in ids and t['b'] in ids,'MISSING_REFERENCE')
        if t['relation']=='UNKNOWN':require(not t.get('volume_mm3'),'UNCERTAIN_VOLUME')
        else:
            require(t['distance_mm']>=0 and t['volume_mm3']>=0,'NEGATIVE_METRIC')
            require((t['volume_mm3']>.0001)==(t['relation']=='OVERLAP'),'RELATION')
    for t in r['anchors']:
        require(not t['approved'] and t['capacity']=='UNASSESSED' and t['id'] in ids,'ANCHOR_DECISION')
        if t['host'] is not None:
            overlap=next((q for q in t['hosts'] if q['b']==t['host'] and q['relation']=='OVERLAP'),None)
            require(overlap and abs(np.ptp(np.array(overlap['overlap_bounds'])[:,'XYZ'.index(t['axis'])])-t['host_span_mm'])<1.e-6,'ANCHOR_SPAN')
    for t in r['seams']:
        require(t['watertight']=='UNASSESSED','SEAL_UNPROVED')
        expect='INTERSECT' if t['relation']=='OVERLAP' else 'UNKNOWN' if t['lap_span_mm'] is None else 'OPEN GAP' if t['relation']=='CLEAR' else 'SHORT' if t['lap_span_mm']<t['required_mm'] else 'SPAN MET'
        require(t['finding']==expect,'SEAM_STATUS')
    require(len(plans)==len(r['cuts']),'TRADE_SHEET_COUNT')
    for p,c in zip(plans,r['cuts']):
        require(p['mode']==c['mode'] and p['linked_items']==c['rows'] and c['proof']==p['views'][0]['proof'] and p['native']['rows']==c['table'],'TRADE_LINK')
        require(all(t['guid']==ids[t['key']]['guid'] for t in c['proof']['items']),'TRADE_GUID')
    for mode,contents in [('ANCHORS',r['anchors']),('SERVICES',r['services']),('WATER BARRIER',r['seams']+r['penetrations'])]:
        require([t for c in r['cuts'] if c['mode']==mode for t in c['rows']]==contents,'TRADE_RECORDS')
    return dict(sources=len(r['files']),service_pairs=len(r['services']),anchors=len(r['anchors']),membranes=r['membrane_count'],seams=len(r['seams']),penetrations=len(r['penetrations']))
