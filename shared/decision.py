"""Fail closed on omissions, stale files or ambiguous evidence. No benchmark keys are used here."""
from collections import Counter,defaultdict
from pathlib import Path
from blind import read,make,validate,digest as stamp,CODES
from native14 import digest

def need(ok,msg):
    if not ok:raise ValueError(msg)
def audit_graph(m,d):
    faces=set(k for k in m['L3'] if '.F' in k)
    edges=set(k for k in m['L3'] if '.E' in k)
    points=set(k for k in m['L3'] if '.P' in k)
    n=m['counts']
    need([len(m['L1']),len(faces),len(edges),len(points)]==[n[x] for x in ('solids','faces','edges','vertices')],'MODEL_NODE_COUNT')
    need(faces|edges|points==m['L3'].keys()==m['L4'].keys(),'MODEL_DETAIL_CLOSURE')
    groups=[g for v in m['L1'].values() for g in v['groups']]
    need(len(groups)==len(set(groups)) and set(groups)==m['L2'].keys(),'MODEL_GROUP_CLOSURE')
    need(Counter(f for g in m['L2'].values() for f in g['members'])==Counter(faces),'MODEL_FACE_GAP')
    need({x for f in faces for x in m['L3'][f]['edges']}==edges,'EDGE_GAP')
    need({x for e in edges for x in m['L3'][e]['vertices']}==points,'VERTEX_GAP')
    for f in faces:
        node=m['L3'][f];need(f in m['L2'][node['parent']]['members'],'FACE_PARENT')
        need(all(f in m['L3'][e]['faces'] for e in node['edges']),'NEIGHBOUR_GAP')
    for e in edges:
        need(all(e in m['L3'][f]['edges'] for f in m['L3'][e]['faces']),'EDGE_PARENT')
    need(d['counts']['native']==d['counts']['entities']==len(d['L3']),'DRAWING_ENTITY_COUNT')
    need(d['L3'].keys()==d['L4'].keys(),'DRAWING_DETAIL_GAP')
    need(set(d['L1']['layers'])==d['L2'].keys(),'LAYER_GAP')
    need(Counter(x for lst in d['L2'].values() for x in lst)==Counter(d['L3'].keys()),'ENTITY_ORPHAN')
    for h,item in d['L3'].items():
        need(h==d['L4'][h]['native']['id'] and h in d['L2'][item['layer']],'HANDLE_REUSE')
    need(not d['issues'],'UNVERIFIED_ENTITIES')
    return True

def receive(folder,packet):
    need(packet==read(folder/'packet.json') and folder.name==packet['batch'],'PACKET_CHANGED')
    need(stamp(packet['items'])[:14]==packet['batch'],'BATCH_CHANGED')
    r=read(folder/'result.json');args=read(folder/'args.json')
    need(args==['-p','--model','claude-opus-5-6','--effort','max','--tools','','--no-session-persistence','--output-format','json'],'REVIEW_SETTINGS')
    need(r['run'] in (0,1),'BAD_RECEIPT')
    response=read(folder/('response'+str(r['run'])+'.json'))
    need(stamp(response)==r['receipt'] and response['session_id']==r['session'],'STALE_RECEIPT')
    reply,m=validate(packet,response)
    need(m==r['ledger'] and reply==r['answer'] and not m['errors'],'INVALID_REPLY')
    return response['session_id'],reply['rows']

def cases(h):
    src={p.parent.name for p in (h/'files').glob('*/source.json')}
    folders={p.parent.name for p in (h/'capture').glob('*/capture.json')}
    need(src and src==folders,'CAPTURE_COVERAGE')
    need(src=={p.name for p in (h/'files').iterdir() if p.is_dir()},'SOURCE_OMITTED')
    return sorted(src)
def verify_run(h):
    targets=cases(h)
    ai=defaultdict(dict);sessions=set();partitions={}
    for p in sorted((h/'blind').glob('*/packet.json')):
        folder=p.parent;link=read(folder/'links.json')
        # Do not rely on sorted JSON object insertion order to reconstruct sharded assignments.
        labels=list(dict.fromkeys(link['index'][i['id']][0] for i in read(p)['items']))
        expected,actual=make(labels,h)
        need(actual==link,'SHEET_BINDINGS')
        sid,rows=receive(folder,expected);need(sid not in sessions,'REUSED_SESSION');sessions.add(sid)
        for row in rows:
            label,k=link['index'][row[0]]
            need(k not in ai[label],'REPEATED_SHEET_CHECK')
            ai[label][k]=dict(status=row[1],reason=row[3],evidence=row[2][0],batch=folder.name)
            partitions[label]=folder.name
    need(set(targets)==set(ai),'SHEET_OMITTED')
    from crosscheck import check as authority_check
    other,second=authority_check(h)
    need(other not in sessions and set(second)==set(targets),'INDEPENDENT_AUTHORITY_REQUIRED')
    sessions.add(other)
    results={}
    for label in targets:
        base=h/'tokens'/label;root=read(base/'L0.json');loc=h/'capture'/label;f=h/'files'/label
        k=root['model'];need(read(f/'source.json')['model']==k and root['id']==label,'ID')
        job=h/'contracts'/(k+'.json');step=h/'samples'/(k+'.step')
        need(root['inputs']==dict(step=digest(step),job=digest(job),**{n:digest(loc/n) for n in ('sheet.dwg','readback.dxf','sheet.pdf','measured.json')}),'STALE_ARTIFACT')
        need(digest(f/'native/sheet.dwg')==root['inputs']['sheet.dwg'] and read(f/'source.json')['job']==digest(job),'STALE_SOURCE')
        model=h/'tokens/models'/(k+'.json')
        need(root['layers']==dict(model=digest(model),drawing=digest(base/'drawing.json'),facts=digest(base/'observations.json')),'TOKEN_CHANGED')
        m=read(model);d=read(base/'drawing.json');audit_graph(m,d)
        need(m['source']==digest(step) and root['counts']==dict(**m['counts'],**d['counts']),'ROOT_COUNTS')
        obs=read(base/'observations.json')
        need(root['rules']==CODES and set(ai[label])==set(obs['checks'])==set(obs['links'])==set(CODES),'OBLIGATION_COUNT')
        need(all(set(items)<=d['L3'].keys() for items in obs['links'].values()),'EVIDENCE_MISSING')
        need(not obs['issues'],'SHEET_ISSUES')
        native={k for k,v in obs['checks'].items() if v=='FLAG'}
        flags={k for k,v in ai[label].items() if v['status']=='FLAG'}
        pending={k for k,v in ai[label].items() if v['status']=='UNKNOWN'}
        need(all(v in ['OK','FLAG'] or (k=='NOTE' and v=='REVIEW_AI') for k,v in obs['checks'].items()),'CHECK_UNAVAILABLE')
        # Lack of a drawing counterpart or an indeterminate second geometry algorithm is never a pass.
        unknown=bool(pending or obs['auxiliary'] or any(not x for x in obs['links'].values()))
        disagreement=second[label]['status']!=ai[label]['NOTE']['status']
        unknown=unknown or disagreement or second[label]['status']=='UNKNOWN'
        if second[label]['status']=='FLAG':flags.add('NOTE')
        state='FLAG' if native|flags else 'UNKNOWN' if unknown else 'REVIEW'
        results[label]=dict(model=k,state=state,approved=False,rule=sorted(native),ai=ai[label],
              flags=sorted(flags),pending=sorted(pending),ambiguous=bool(obs['auxiliary']),auxiliary=obs['auxiliary'],
              findings=sorted(native|flags),counts=root['counts'],note_second=second[label],note_conflict=disagreement)
    return results,sessions

def disposition(h):
    try:
        r,s=verify_run(h)
        return dict(status='HOLD' if any(q['state']!='REVIEW' for q in r.values()) else 'REVIEW',
             cases=r,approved=False,blind_sessions=len(s))
    except Exception as e:return dict(status='HOLD',reason=str(e)[:180],approved=False)
