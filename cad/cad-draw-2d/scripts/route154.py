"""Side-specific axial accessibility and exact cover on six candidate approach vectors."""
import itertools,math
from collections import Counter
import numpy as np
from draft_sheet import Page
from draft_sources import require
from detail151 import table

def directions(lo,hi,obstructions):
    """Touch at the intended shoulder is allowed. Stock, shank and fixture remain separate checks."""
    eps=1.e-5
    require(hi>lo and all(b>a for a,b in obstructions),'BAD_SEGMENT')
    if any(min(hi,b)-max(lo,a)>eps for a,b in obstructions):return []
    out=[]
    if not any(a<lo-eps for a,b in obstructions):out.append('-')
    if not any(b>hi+eps for a,b in obstructions):out.append('+')
    return out

def cover(jobs):
    options=sorted({side for t in jobs for side in t['entry']})
    require(set(options)<=set(x+y for x in 'XYZ' for y in '+-'),'UNKNOWN_APPROACH')
    work=[t for t in jobs if t['entry']]
    # Exhaust the 64 subsets. Prefer lower sum of conservative reaches, then stable IDs.
    for count in range(len(options)+1):
        valid=[]
        for subset in itertools.combinations(options,count):
            if not all(set(t['entry'])&set(subset) for t in work):continue
            selected=[min((t['reach_mm'][q],q) for q in t['entry'] if q in subset) for t in work]
            valid.append((round(sum(a for a,b in selected),7),subset,[b for a,b in selected]))
        if valid:
            cost,best,picks=min(valid)
            return list(best),dict(zip([t['id'] for t in work],picks))
    raise ValueError('DIRECTION_COVER')

def annulus(s,t):
    return abs(t['diameter']-s['diameter'])>.0001 and min(abs(s['hi']-t['lo']),abs(t['hi']-s['lo']))<.0001

def process(r,seal):
    checks={x['id']:x for x in seal['segments']}
    jobs=[];groups={}
    for row,prob in zip(r['forms'],r['gauges'],strict=True):
        k=row['axis'];key=row['key'];ax='XYZ'.index(k)
        low=r['origins_mm'][ax];high=low+r['overall_mm'][ax]
        cylinders=[s for s in row['segments'] if s['kind']=='cylinder']
        for seg in cylinders:
            d=seg['diameter'];lo,hi=seg['lo'],seg['hi']
            probe=next(q for q in prob['diameters'] if abs(q['d_mm']+2*prob['radial_guard_mm']-d)<1.e-7)
            sides=directions(lo,hi,probe['obstructions_mm'])
            ev=checks[seg['id']]
            full=ev['full_wall']
            wider=[c['id'] for c in cylinders if c['diameter']>d and annulus(seg,c)]
            pilot=[c['id'] for c in cylinders if c['diameter']<d and annulus(seg,c)]
            tags=[]
            if not full:tags.append('INTERRUPTED')
            if row['edges']:tags.append('CROSS')
            if 'SPLIT' in row['forms']:tags.append('GAP')
            if any(t['kind']=='cone' and min(abs(t['lo']-hi),abs(t['hi']-lo))<.003 for t in row['segments']):tags.append('CONE')
            if any(c['kind']=='WEB' for c in prob['gaps']):tags.append('WEB')
            if prob['unresolved_ray_mm']:tags.append('INDETERMINATE')
            if not sides:action='NO AXIAL'
            elif 'INDETERMINATE' in tags:action='HOLD'
            elif not full or row['edges']:action='INTERRUPTED'
            elif pilot:action='SHOULDER'
            elif wider:action='PILOT'
            elif 'CONE' in tags:action='BORE + CONE'
            elif len(sides)==1:action='DEPTH CHECK'
            else:action='THRU BORE'
            entry=[] if action=='HOLD' else [k+q for q in sides]
            reach={k+q:float(high-lo if q=='+' else hi-low) for q in sides}
            jobs.append(dict(id=seg['id'],group=key,axis=k,d_mm=d,lo_mm=lo,hi_mm=hi,entry=entry,
                reach_mm=reach,probe_mm=probe['d_mm'],action=action,checks=tags,
                after=pilot,wall_complete=full,permitted=False))
    best,picks=cover(jobs)
    for j in jobs:
        j['chosen']=picks.get(j['id'])
        j['reach_bound_mm']=j['reach_mm'].get(j['chosen'])
        j['ld_bound']=j['reach_bound_mm']/j['d_mm'] if j['chosen'] else None
    # Plan only supported operations, respecting pilot -> shoulder links.
    ready=[];deferred={j['id'] for j in jobs if not j['chosen']}
    for j in sorted(jobs,key=lambda q:(q['d_mm'],q['id'])):
        if any(i in deferred for i in j['after']):deferred.add(j['id'])
        if j['id'] not in deferred:ready.append(j['id'])
    for j in jobs:j['sequence']=ready.index(j['id'])+1 if j['id'] in ready else None
    return dict(jobs=jobs,directions=best,blocked=sorted(deferred),sequence=ready,basis='finished solid / axial / no fixture or holder',approved=False)

def setup_pages(key,title,meta,r,start):
    plan=r['process'];pages=[]
    for begin in range(0,len(plan['jobs']),14):
        batch=plan['jobs'][begin:begin+14]
        p=Page(key,title,1,meta,'APPROACH PLAN',start+len(pages))
        p.items=batch
        p.text(34,256,'AXIAL ACCESS   /   SETUP DIRECTIONS    '+('   '.join(plan['directions']) or 'NONE'))
        rows=[]
        for t in batch:
            rd=t['reach_bound_mm']
            rows.append([str(t['sequence'] or '-'),t['id'],p.number(t['d_mm'],5),' '.join(t['entry']) or '-',
                  t['chosen'] or '-',p.number(rd,5) if rd is not None else '-',t['action'],' '.join(t['checks'][:3]) or '-'])
        table(p,'APPROACH OPTIONS   /   '+p.unit.upper(),['SEQ','REF','D','OPEN','USE','REACH','CANDIDATE','REVIEW'],rows,
              [21,33,38,39,25,45,67,103],34,245)
        p.text(34,85,'REACH FROM MODEL LIMIT   /   CHECK STOCK, HOLDER, CLAMPS AND TOOL DATA',2.7)
        p.text(34,68,'DIRECTIONS ARE A LOWER BOUND FOR ACCESSIBLE SEGMENTS.   SEQUENCE IS PROVISIONAL.',2.6)
        p.text(34,51,'NO AXIAL   /   CHECK OTHER PROCESSES.     OPEN ENDS DO NOT PROVE A CONTINUOUS WALL.',2.6)
        pages.append(p)
    return pages

def check_process(r,pages,seal,f):
    from proof151 import quantitative
    q=r['process'];require(q==process(r,seal),'PROCESS_REPLAY')
    require([j for p in pages for j in p['linked_items']]==q['jobs'],'SEGMENT_PLAN')
    quantitative([j for p in pages for j in p['native']['rows'][2:]],[[str(t['sequence'] or '-'),t['id'],t['d_mm'],
        ' '.join(t['entry']) or '-',t['chosen'] or '-',t['reach_bound_mm'],t['action'],' '.join(t['checks'][:3]) or '-'] for t in q['jobs']],f,5)
    return dict(actions=dict(Counter(t['action'] for t in q['jobs'])),directions=q['directions'],segments=len(q['jobs']),blocked=len(q['blocked']))
