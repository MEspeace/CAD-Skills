"""TokenReview 0.4 adapter. Keep the full external scope, original literal text, order, and evidence IDs."""
from .core import *
from .incremental import keys
SCOPES='ID UNITS ANGLE COUNT ROUTE SIZE FRONT TOP RIGHT SECTION FILL NOTE'.split()
GUIDE='Input rows: [id, scope, evidence, values]. Map values to fields[scope] in order. Use - for missing scope; * means raw array. Reply with the required original id and evidence.'
def compact(packet):
    require(set(packet)=={'batch','items'} and packet['items'],'packet shape')
    fields={};rows=[]
    for q in packet['items']:
        require(set(q) in ({'id','data','evidence'}, {'id','data','evidence','scope'}),'unexpected packet fields')
        scope=q.get('scope','-');v=q['data']
        if type(v)==dict:pattern=sorted(v);data=[v[k] for k in pattern]
        else:pattern='*';data=v
        require(fields.setdefault(scope,pattern)==pattern,'mixed scope definitions')
        rows.append([q['id'],scope,q['evidence'],data])
    out=dict(batch=packet['batch'],fields=fields,rows=rows)
    require(canon(restore(out))==canon(packet),'round trip failure')
    return out
def restore(msg):
    require(set(msg)=={'batch','fields','rows'} and len(msg['rows'])>0,'incomplete AI packet')
    ids=set();items=[];used=set()
    for i,s,e,d in msg['rows']:
        require(type(i)==str and i and i not in ids and type(e)==list and e and len(set(e))==len(e),'bad row')
        ids.add(i);used.add(s)
        cols=msg['fields'][s]
        if cols!='*':
            require(type(d)==list and type(cols)==list and len(d)==len(cols)==len(set(cols)),'missing field')
            d=dict(zip(cols,d))
        r=dict(id=i,evidence=e,data=d)
        if s!='-':r['scope']=s
        items.append(r)
    require(used==set(msg['fields']),'unreferenced schema')
    return dict(batch=msg['batch'],items=items)

def capture(folder,label,project):
    from pathlib import Path
    base=Path(folder);t=base/'tokens'/label
    root=read(t/'L0.json');obs=read(t/'observations.json');dr=read(t/'drawing.json')
    require(root['id']==label and root['rules']==SCOPES and set(obs['facts'])==set(obs['checks'])==set(obs['links'])==set(SCOPES),'scope missing')
    files=dict(root['inputs'])
    model=base/'tokens/models'/(root['model']+'.json')
    require(root['layers']==dict(model=file_hash(model),drawing=file_hash(t/'drawing.json'),facts=file_hash(t/'observations.json')),'token tree mismatch')
    require(file_hash(base/'samples'/(root['model']+'.step'))==files['step'] and
            file_hash(base/'contracts'/(root['model']+'.json'))==files['job'],'input changed')
    for n in ['sheet.dwg','sheet.pdf','readback.dxf','measured.json']:
        require(files[n]==file_hash(base/'capture'/label/n),'native file mismatch')
    require(not dr['issues'] and dr['L3'].keys()==dr['L4'].keys() and
        len(dr['L3'])==dr['counts']['native']==root['counts']['entities'],'unresolved inventory')
    files.update(root['layers'])
    doc=new('review',project,dict(step=files['step'],contract=files['job'],scopes=SCOPES,
        engine='TokenReview/04',unit='mm',document_identity=root['model']),files)
    for scope in SCOPES:
        deps=['policy']
        if scope not in ('ID','UNITS','ANGLE'):deps+=['ID','UNITS','ANGLE']
        if scope in ('SECTION','FILL'):deps+=['ROUTE','COUNT']
        if scope=='SIZE':deps+=['FRONT','TOP','RIGHT']
        if scope=='FILL':deps+=['SECTION']
        refs=obs['links'][scope]
        # Handles are snapshot-local. Bind semantic reuse to ordered content, not renumbered handles.
        # Native geometry, text and numeric audits are always rerun on new files before these local checks.
        evidence=[]
        for key in refs:
            entry=dr['L4'][key]
            evidence.append({k:({a:b for a,b in v.items() if a!='id'} if type(v)==dict else v) for k,v in entry.items()})
        add(doc,scope,'observation',dict(facts=obs['facts'][scope],decision=obs['checks'][scope],
            support=digest(evidence),count=len(refs)),*deps)
    add(doc,'global','full_rescan',dict(evidence=root['inputs'],summary=obs['issues'],auxiliary=obs['auxiliary']),*SCOPES)
    validate(doc)
    return doc
def required(before,after,protocol):
    scope=change(before,after)
    k1=keys(before,protocol);k2=keys(after,protocol)
    active=set(scope['affected'])&set(SCOPES)
    require(active=={k for k in SCOPES if k1[k]!=k2[k]},'scope conflict')
    # Free-text authority and previous failures always get a fresh opinion.
    active.add('NOTE')
    active.update(k for k in SCOPES if before['nodes'][k]['data']['decision']=='FLAG' or not after['nodes'][k]['data']['count'])
    if before['nodes']['global']['data']['summary'] or after['nodes']['global']['data']['summary']:active=set(SCOPES)
    return sorted(active)

def decisions(before,after,old,new,old_protocol,new_protocol):
    # old and new decisions are verified receipt projections, keyed by the original obligation.
    changed=set(SCOPES) if old_protocol!=new_protocol else set(required(before,after,new_protocol))
    changed.update(k for k in SCOPES if old.get(k)!='OK')
    require(set(old)==set(SCOPES) and set(new)==changed,'incomplete delta reply')
    out={k:(new[k] if k in changed else old[k]) for k in SCOPES}
    require(all(v in ('OK','FLAG','UNKNOWN') for v in out.values()),'unknown decision')
    g=after['nodes']['global']['data']
    hold=any(v!='OK' for v in out.values()) or any(after['nodes'][k]['data']['decision']=='FLAG' for k in SCOPES) or bool(g['summary'] or g['auxiliary'])
    return dict(answers=out,status='HOLD' if hold else 'REVIEW',approved=False,reused=len(SCOPES)-len(changed))
