"""Reuse applies only to declared local checks. No verdict, print or file approval is carried forward."""
from .core import require,validate,digest,canon,change,apply_delta
from collections import defaultdict,deque
from copy import deepcopy
from fractions import Fraction

def keys(doc,protocol):
    # Independent Merkle-style evidence keys over current inputs, policy and dependency results.
    graph=doc['nodes'];n={k:len(o['deps']) for k,o in graph.items()}
    queue=deque([k for k in n if not n[k]]);rev=defaultdict(list);out={}
    prefix=digest([doc['header'],protocol])
    for k,o in graph.items():
        for d in o['deps']:rev[d].append(k)
    while queue:
        k=queue.popleft();o=graph[k]
        out[k]=digest([prefix,k,o,[out[d] for d in o['deps']]])
        for v in rev[k]:
            n[v]-=1
            if not n[v]:queue.append(v)
    require(len(out)==len(n),'unresolved dependency')
    return out
def local(doc,key):
    n=doc['nodes'][key];d=n['data'];errors=[]
    if n['kind']=='occurrence':
        pose=[float(x) for x in d['pose']]
        axes=[pose[q:q+3] for q in (0,4,8)]
        if any(abs(sum(x*y for x,y in zip(u,v))-int(i==j))>1.e-8 for i,u in enumerate(axes) for j,v in enumerate(axes)):
            errors.append('not orthogonal')
        a,b,c=axes
        if abs(sum(a[i]*(b[(i+1)%3]*c[(i+2)%3]-b[(i+2)%3]*c[(i+1)%3]) for i in range(3))-1)>1e-8:errors.append('orientation')
        if 'world' in d:
            parent=d['parent']
            if parent:
                t=doc['nodes'][parent]['data']['world']
                z=[sum(float(t[4*i+k])*pose[4*k+j] for k in range(3))+(float(t[i*4+3]) if j==3 else 0)
                    for i in range(3) for j in range(4)]
            else:z=pose
            if len(d['world'])!=12 or any(abs(a-b)>1.e-8 for a,b in zip(d['world'],z)):errors.append('world pose')
    if n['kind']=='definition' and 'faces' in d:
        if [f['index'] for f in d['faces']]!=list(range(1,len(d['faces'])+1)):errors.append('face order')
        ids={abs(i) for f in d['faces'] for i in f['edge_ids']}
        if ids!=set(range(1,d['edge_count']+1)):errors.append('edge census')
    if n['kind']=='observation' and d.get('decision') in ('FLAG','UNKNOWN'):errors.append(d['decision'])
    if n['kind']=='quantity':
        from .units import verify_quantity
        verify_quantity(d)
    return dict(state='HOLD' if errors else 'CHECKED',issues=errors)
def inspect(doc,protocol,prior=None):
    validate(doc);ks=keys(doc,protocol);matches=0
    tests={}
    previous={} if prior is None else prior['tests']
    for k,v in ks.items():
        if k in previous and previous[k]['key']==v:
            tests[k]=deepcopy(previous[k]);matches+=1
        else:tests[k]=dict(key=v,**local(doc,k))
    # Global census, source/revision binding, visibility and approval disposition never use a cached decision.
    nodes=doc['nodes'];issues=[]
    for k,v in nodes.items():
        if v['kind']=='register' and 'face_count' in v['data']:
            allids={z for z,q in nodes.items() if q['kind']=='occurrence'}
            if set(v['deps'])!=allids:issues.append('occurrence coverage')
            count=sum(len(nodes[nodes[i]['data']['ref']]['data'].get('faces',[])) for i in allids)
            if count!=v['data']['face_count']:issues.append('face coverage')
    state='HOLD' if issues or any(x['issues'] for x in tests.values()) else 'REVIEW'
    body=dict(artifact=digest(doc),protocol=protocol,tests=tests,global_issues=issues,state=state,approved=False)
    return dict(report=body,receipt=digest(body),reused=matches,rechecked=len(ks)-matches)
def replay(before,patch,prior,protocol):
    require(prior['receipt']==digest(prior['report']) and prior['report']['artifact']==digest(before)
            and set(prior['report']['tests'])==set(before['nodes']),'cache mismatch')
    after,scope=apply_delta(before,patch)
    now=inspect(after,protocol,prior['report'])
    if protocol==prior['report']['protocol']:require(now['reused']==len(scope['keep']),'reuse outside dependency scope')
    else:require(not now['reused'],'cross-policy reuse')
    return now
