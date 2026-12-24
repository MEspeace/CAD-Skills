"""Plan one mechanical dimension axis from absolute nominal stations in mm.

Return REVIEW with an independent-edge proposal, or HOLD without a usable chain.
This is a layout and worst-case arithmetic aid, never design approval.
"""
from collections import Counter,defaultdict,deque
from decimal import Decimal,InvalidOperation,localcontext
import numbers

def _require(test,msg):
    if not test:raise ValueError(msg)

def _number(x):
    _require(not isinstance(x,bool) and isinstance(x,(numbers.Real,Decimal)),'NUMBER_REQUIRED')
    d=Decimal(str(x))
    _require(d.is_finite() and abs(d)<=Decimal('1e12') and (not d or abs(d)>=Decimal('1e-300')),'NUMBER_RANGE')
    return d

def _index(i,n):
    _require(isinstance(i,numbers.Integral) and not isinstance(i,bool) and 0<=i<n,'STATION_INDEX')
    return int(i)

def _pair(q,n):
    _require(isinstance(q,(list,tuple)) and len(q)==2,'PAIR_REQUIRED')
    i,j=(_index(x,n) for x in q)
    _require(i<j,'ORDERED_SPAN_REQUIRED')
    return i,j

def _policy(data,x):
    n=len(x)
    p={} if data is None else data
    _require(isinstance(p,dict),'POLICY_OBJECT')
    _require(set(p)<={'mode','datum','datum_mm','functional','references','tolerances','limits','evidence'},'UNKNOWN_POLICY_FIELD')
    mode=p.get('mode','auto')
    _require(mode in ('auto','baseline','chain','hybrid'),'POLICY_MODE')
    datum=_index(p['datum'],n) if 'datum' in p else None
    if 'datum_mm' in p:
        coordinate=_number(p['datum_mm'])
        _require(coordinate in x,'MISSING_DATUM_STATION')
        position=x.index(coordinate)
        _require(datum is None or position==datum,'DATUM_CONFLICT')
        datum=position
    evidence=p.get('evidence','')
    _require(isinstance(evidence,str),'EVIDENCE_TYPE')
    pairs={}
    for label in ('functional','references','tolerances','limits'):
        rows=p.get(label,[])
        _require(isinstance(rows,(tuple,list)),'POLICY_LIST')
        by={}
        for row in rows:
            if label in ('functional','references'):
                k=_pair(row,n);value=True
            else:
                _require(isinstance(row,dict) and set(row)=={'i','j','minus','plus'},'TOLERANCE_FIELDS')
                k=_pair([row['i'],row['j']],n)
                value=tuple(_number(row[a]) for a in ('minus','plus'))
                _require(min(value)>=0,'NONNEGATIVE_TOLERANCE_REQUIRED')
            _require(k not in by,'DUPLICATE_'+label.upper())
            by[k]=value
        pairs[label]=by
    if datum is not None or any(pairs.values()):
        _require(bool(evidence.strip()),'MISSING_EVIDENCE')
    direct=set(pairs['functional'])|set(pairs['tolerances'])
    refs=set(pairs['references'])
    _require(not refs&direct,'DRIVING_REFERENCE_CONFLICT')
    return mode,datum,direct,refs,pairs['tolerances'],pairs['limits'],evidence.strip()

def _tree(x,datum,preferred,direct,refs):
    n=len(x);parent=list(range(n));rank=[0]*n
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    result={}
    def take(k,role):
        if k in refs:return
        a,b=map(root,k)
        if a==b:
            _require(role!='functional','FUNCTIONAL_LOOP')
            return
        if rank[b]>rank[a]:a,b=b,a
        parent[b]=a
        if rank[a]==rank[b]:rank[a]+=1
        result[k]=role
    # Only approved direct requirements may take precedence over the chosen layout.
    for edge in sorted(direct):take(edge,'functional')
    common=[(min(i,datum),max(i,datum)) for i in range(n) if i!=datum]
    steps=[(i,i+1) for i in range(n-1)]
    if preferred=='chain':
        for e in steps:take(e,'chain')
        for e in common:take(e,'baseline')
    elif preferred=='baseline':
        for e in common:take(e,'baseline')
        for e in steps:take(e,'chain')
    else:
        # Link the closest adjacent pair first. Attach its nearer endpoint to
        # the nominated origin. Remaining branches favour a common origin.
        pairs=[(x[j]-x[i],(i,j)) for i,j in steps if datum not in (i,j) and (i,j) not in refs]
        if pairs:take(min(pairs)[1],'chain')
        for e in sorted(common,key=lambda q:(x[q[1]]-x[q[0]],q)):take(e,'baseline')
        for e in steps:take(e,'chain')
    # References cannot locate a station. Expose a bridge as a distinct role
    # whenever both of the preferred layouts leave disconnected components.
    if len(result)<n-1:
        for distance in range(2,n):
            for i in range(n-distance):
                take((i,i+distance),'bridge')
                if len(result)==n-1:break
            if len(result)==n-1:break
    _require(len(result)==n-1,'UNCONNECTED_STATIONS')
    return result

def _paths(tree,x,tols,limits,refs):
    adjacency=defaultdict(list)
    for i,j in tree:
        adjacency[i].append((j,1,(i,j)))
        adjacency[j].append((i,-1,(i,j)))
    summary=[];flags=[]
    for i,j in sorted(set(limits)|refs):
        prev={i:None};queue=deque([i])
        while j not in prev:
            a=queue.popleft()
            for b,sign,k in adjacency[a]:
                if b not in prev:prev[b]=(a,sign,k);queue.append(b)
        here=j;path=[];missing=[];low=high=nominal=Decimal(0)
        while here!=i:
            here,sign,k=prev[here]
            path.append([*k,sign])
            nominal+=sign*(x[k[1]]-x[k[0]])
            if k not in tols:missing.append(list(k));continue
            a,b=tols[k]
            if sign<0:a,b=b,a
            low+=a;high+=b
        _require(nominal==x[j]-x[i],'INCONSISTENT_NOMINAL_CHAIN')
        row=dict(i=i,j=j,mm=float(nominal),path=path[::-1],missing=missing[::-1],
                 minus=None if missing else float(low),plus=None if missing else float(high),
                 status='UNSPECIFIED' if missing else 'COMPUTED')
        if (i,j) in limits:
            a,b=limits[i,j]
            row['limit_minus']=float(a);row['limit_plus']=float(b)
            row['status']='MISSING_TOLERANCE' if missing else 'LIMIT_EXCEEDED' if low>a or high>b else 'WITHIN_LIMIT'
            if row['status']!='WITHIN_LIMIT':flags.append(row['status'])
        elif not missing and low>=nominal:flags.append('NONPOSITIVE_REFERENCE')
        if not missing and low>=nominal:flags.append('NONPOSITIVE_CHAIN_SPAN')
        summary.append(row)
    return summary,flags

def _propose(stations,policy):
    _require(not isinstance(stations,(str,bytes,dict,set)),'STATIONS_REQUIRED')
    x=[_number(v) for v in stations]
    n=len(x)
    _require(n>=2,'TWO_STATIONS_REQUIRED')
    gaps=[b-a for a,b in zip(x,x[1:])]
    _require(min(gaps)>0,'STRICTLY_INCREASING_REQUIRED')
    _require(all(float(a)<float(b) for a,b in zip(x,x[1:])),'STATION_RESOLUTION')
    mode,given,direct,refs,tol,limits,evidence=_policy(policy,x)
    for (i,j),(a,b) in tol.items():
        _require(a<x[j]-x[i],'NONPOSITIVE_DRIVING_SPAN')
    if given is not None:
        datum=given;origin='specified'
    else:
        weights=Counter(i for pair in sorted(direct) for i in pair)
        datum=min(weights,key=lambda i:(-weights[i],i)) if weights else 0
        origin='candidate'
    preferred=mode
    if mode=='auto':
        if given is not None:preferred='baseline'
        elif n>=4 and max(gaps)-min(gaps)<=Decimal('0.000001'):preferred='chain'
        elif n>=4 and max(gaps)>min(gaps)*4:preferred='hybrid'
        else:preferred='baseline'
    chosen=_tree(x,datum,preferred,direct,refs)
    if preferred=='chain' and all(j==i+1 for i,j in chosen):actual='chain'
    elif all(datum in k for k in chosen):actual='baseline'
    elif all(j==i+1 for i,j in chosen):actual='chain'
    else:actual='hybrid'
    edges=[]
    for (i,j),role in sorted(chosen.items()):
        r=dict(i=i,j=j,mm=float(x[j]-x[i]),role=role)
        if (i,j) in tol:
            minus,plus=tol[i,j]
            r['minus']=float(minus);r['plus']=float(plus)
        edges.append(r)
    ref=[dict(i=i,j=j,mm=float(x[j]-x[i]),role='reference') for i,j in sorted(refs)]
    stack,flags=_paths(chosen,x,tol,limits,refs)
    reason=flags[0] if flags else ('SOURCE_CONSTRAINED' if direct or given is not None or refs or limits else 'LAYOUT_ONLY')
    advisories=[]
    if given is None:advisories.append('NO_APPROVED_DATUM')
    if not direct:advisories.append('NO_DECLARED_FUNCTIONAL_SPANS')
    if len(tol)<n-1:advisories.append('TOLERANCES_INCOMPLETE')
    if any(a==0 and b==0 for a,b in tol.values()):advisories.append('ZERO_BAND_REQUIRES_REVIEW')
    if any(t=='bridge' for t in chosen.values()):advisories.append('REFERENCE_BYPASS')
    if preferred!=actual:advisories.append('LAYOUT_ADAPTED')
    return dict(status='HOLD' if flags else 'REVIEW',mode=actual,reason=reason,advisories=advisories,
                edges=[] if flags else edges,references=[] if flags else ref,datum=datum,
                datum_basis=origin,preferred=preferred,station_count=n,
                tolerance_stacks=stack,evidence=evidence,approved=False,
                missing_tolerances=n-1-len(tol),flags=sorted(set(flags)))

def propose(stations,policy=None):
    """Return a review proposal or reasoned hold; partial failed trees are never printable."""
    try:
        with localcontext() as context:
            context.prec=350  # retain near-zero geometry from STEP transforms
            return _propose(stations,policy)
    except (TypeError,ValueError,OverflowError,InvalidOperation,ArithmeticError) as err:
        return dict(status='HOLD',reason=str(err) or 'INPUT',mode='none',edges=[],references=[],
                    tolerance_stacks=[],approved=False)
