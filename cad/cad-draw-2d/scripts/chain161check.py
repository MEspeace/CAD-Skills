"""Independent acceptance of 1D driving dimensions from a readback.

The reader does not import or regenerate a proposed tree. A graph cut for each
driving edge determines the sign of its sensitivity to a span. Arithmetic uses
rational values from decimal inputs. References never participate in a cut.
"""
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
import numbers

def _need(ok,tag):
    if not ok:raise ValueError('CHAIN161_'+tag)

def _q(x):
    _need(isinstance(x,(numbers.Real,Decimal)) and not isinstance(x,bool),'NOT_NUMERIC')
    try:v=Fraction(str(x))
    except (ValueError,ZeroDivisionError,TypeError,OverflowError):raise ValueError('CHAIN161_NOT_FINITE') from None
    _need(abs(v)<=10**12 and (not v or abs(v)>=Fraction(1,10**300)),'OUT_OF_RANGE')
    return v

def _idx(x,n):
    _need(isinstance(x,numbers.Integral) and not isinstance(x,bool) and 0<=x<n,'BAD_INDEX')
    return int(x)

def _ends(d,n):
    _need(isinstance(d,dict) and 'i' in d and 'j' in d,'ENDPOINTS')
    a,b=_idx(d['i'],n),_idx(d['j'],n)
    _need(a<b,'DIRECTION')
    return (a,b)

def _read_policy(p,x):
    n=len(x)
    p={} if p is None else p
    _need(isinstance(p,dict) and all(k in ('datum','datum_mm','mode','functional','limits','references','tolerances','evidence') for k in p),'POLICY')
    mode=p.get('mode','auto')
    _need(mode in ('baseline','chain','hybrid','auto'),'MODE')
    datum=_idx(p['datum'],n) if 'datum' in p else None
    if 'datum_mm' in p:
        positions=[i for i,t in enumerate(x) if t==_q(p['datum_mm'])]
        _need(len(positions)==1 and (datum is None or positions[0]==datum),'MISSING_OR_CONFLICTING_DATUM')
        datum=positions[0]
    bags=[]
    for k in ('functional','references','tolerances','limits'):
        records=p.get(k,[])
        _need(isinstance(records,(list,tuple)),'POLICY_LIST')
        bag={}
        for item in records:
            if k in ('functional','references'):
                _need(isinstance(item,(list,tuple)) and len(item)==2,'PAIR')
                key=_ends({'i':item[0],'j':item[1]},n)
                val=None
            else:
                key=_ends(item,n)
                _need(set(item)=={'i','j','minus','plus'},'TOLERANCE_FIELDS')
                val=(_q(item['minus']),_q(item['plus']))
                _need(min(val)>=0,'NEGATIVE_TOLERANCE')
            _need(key not in bag,'REPEATED_REQUIREMENT')
            bag[key]=val
        bags.append(bag)
    text=p.get('evidence','')
    _need(isinstance(text,str) and (text.strip() or (not any(bags) and datum is None)),'MISSING_EVIDENCE')
    forms,refs,tol,targets=bags
    mandatory=set(forms)|set(tol)
    _need(not mandatory&set(refs),'REFERENCE_IS_DRIVING')
    return mode,datum,mandatory,set(refs),tol,targets

def _side(graph,start,skip=None):
    reached={start}
    todo=[start]
    while todo:
        u=todo.pop()
        for v in graph[u]:
            if v not in reached and (min(u,v),max(u,v))!=skip:
                reached.add(v);todo.append(v)
    return reached

def _number_matches(edge,nominal):
    _need('mm' in edge,'NO_VALUE')
    mm=_q(edge['mm'])
    _need(mm>0 and abs(mm-nominal)<=min(Fraction(1,100000),nominal/1000),'SIZE_MISMATCH')
    _need(not edge.get('override',False) and not edge.get('hidden',False),'HIDDEN_OR_OVERRIDDEN')

def check(stations,edges,policy=None,references=None):
    """Validate actual nominal measurements (mm) and explicit references. Raise on failure."""
    _need(not isinstance(stations,(str,bytes,set,dict)),'STATIONS')
    x=list(map(_q,stations));n=len(x)
    _need(n>=2 and all(a<b and float(a)<float(b) for a,b in zip(x,x[1:])),'BAD_STATIONS')
    mode,datum,direct,refs,tol,targets=_read_policy(policy,x)
    graph=defaultdict(set);all_edges=set();common=set(range(n));declared=[]
    for edge in edges:
        pair=_ends(edge,n);a,b=pair
        _need(pair not in all_edges,'DUPLICATE_SPAN')
        _need(pair not in refs and not edge.get('reference',False),'REFERENCE_IS_DRIVING')
        _number_matches(edge,x[b]-x[a])
        role=edge.get('role')
        if role is not None:
            _need(role in ('chain','baseline','functional','bridge'),'ROLE')
            _need((role=='functional')==(pair in direct),'ROLE_FUNCTION')
            if role=='chain':_need(b==a+1,'ROLE_ADJACENCY')
            if role=='baseline':
                common.intersection_update(pair);declared.append(pair)
        if pair in tol:
            _need('minus' in edge and 'plus' in edge,'TOLERANCE_MISSING')
            actual=_q(edge['minus']),_q(edge['plus'])
            _need(actual==tol[pair] and actual[0]<x[b]-x[a],'TOLERANCE_CHANGED')
        else:_need('minus' not in edge and 'plus' not in edge,'UNAUTHORIZED_TOLERANCE')
        graph[a].add(b);graph[b].add(a);all_edges.add(pair)
    unvisited=set(range(n));components=0
    while unvisited:
        unvisited-=_side(graph,min(unvisited));components+=1
    redundant=len(all_edges)>n-components
    _need(components==1,'UNREACHABLE_STATION'+('_AND_CLOSED_CHAIN' if redundant else ''))
    _need(not redundant,'CLOSED_CHAIN')
    _need(direct<=all_edges,'DIRECT_SPAN_MISSING')
    _need(not declared or (bool(common) and (datum is None or datum in common)),'DATUM_CONFLICT')
    provided=set()
    for edge in ([] if references is None else references):
        pair=_ends(edge,n)
        _need(pair not in all_edges and pair not in provided,'DUPLICATE_REFERENCE')
        _need(edge.get('role')=='reference' and edge.get('reference',True) and 'minus' not in edge and 'plus' not in edge,'REFERENCE_MARK')
        _number_matches(edge,x[pair[1]]-x[pair[0]])
        provided.add(pair)
    _need(provided==refs,'REFERENCE_SET')
    selector=mode
    if mode=='auto' and datum is not None:selector='baseline'
    # Reject a gratuitous substitution if a preferred connection could still
    # connect the two remaining components and is not reserved as a reference.
    for pair in all_edges-direct:
        a,b=pair
        if selector=='baseline' and datum is not None and datum not in pair:
            side=_side(graph,datum,pair)
            _need(all((min(datum,k),max(datum,k)) in refs for k in set(range(n))-side),'WRONG_DATUM')
        if selector=='chain' and b>a+1:
            side=_side(graph,a,pair)
            _need(all((k,k+1) in refs for k in range(n-1) if (k in side)!=(k+1 in side)),'NONADJACENT_SPAN')
    stacks=[]
    for start,end in sorted(set(targets)|refs):
        minus=plus=nominal=Fraction(0);missing=[];coeffs=[]
        for a,b in sorted(all_edges):
            side=_side(graph,a,(a,b))
            sign=int(start in side)-int(end in side)
            if not sign:continue
            coeffs.append([a,b,sign])
            nominal+=sign*(x[b]-x[a])
            if (a,b) not in tol:missing.append([a,b]);continue
            neg,pos=tol[a,b]
            minus+=neg if sign>0 else pos
            plus+=pos if sign>0 else neg
        _need(nominal==x[end]-x[start],'NOMINAL_CLOSURE')
        if not missing:_need(minus<nominal,'ZERO_OR_REVERSED_SPAN')
        status='UNSPECIFIED' if missing else 'COMPUTED'
        if (start,end) in targets:
            _need(not missing,'MISSING_TOLERANCE')
            a,b=targets[start,end]
            _need(minus<=a and plus<=b,'LIMIT_EXCEEDED')
            status='WITHIN_LIMIT'
        stacks.append(dict(i=start,j=end,status=status,mm=float(nominal),coefficients=coeffs,missing=missing,
                           minus=None if missing else float(minus),plus=None if missing else float(plus)))
    return dict(status='REVIEW',approved=False,stations=n,edges=len(all_edges),references=len(provided),
                functional=len(direct),tolerance_stacks=stacks,missing_tolerances=len(all_edges-set(tol)),
                datum=datum,independent=True)

def check_plan(stations,proposal,policy=None):
    """Test a proposal and its stack report. A real drawing also needs check() on actual evidence."""
    _need(proposal.get('status')=='REVIEW' and proposal.get('approved') is False,'STATUS')
    result=check(stations,proposal['edges'],policy,proposal.get('references'))
    src=policy or {}
    _need(proposal.get('evidence')==src.get('evidence','').strip(),'EVIDENCE_CHANGED')
    _need(proposal.get('station_count')==result['stations'],'STATION_COUNT')
    _need(proposal.get('datum_basis')==('specified' if result['datum'] is not None else 'candidate'),'DATUM_BASIS')
    _need(proposal.get('flags')==[],'DIAGNOSTIC_FLAGS')
    if result['datum'] is not None:_need(proposal['datum']==result['datum'],'DATUM_CHANGED')
    datum=_idx(proposal['datum'],result['stations'])
    _need(all(e['role']!='baseline' or datum in (e['i'],e['j']) for e in proposal['edges']),'DATUM_ROLE')
    if proposal['mode']=='baseline':
        _need(all(datum in (e['i'],e['j']) for e in proposal['edges']),'BASELINE_CONFLICT')
    elif proposal['mode']=='chain':
        _need(all(e['j']==e['i']+1 for e in proposal['edges']),'CHAIN_CONFLICT')
    else:_need(proposal['mode']=='hybrid','LAYOUT')
    _need(result['missing_tolerances']==proposal['missing_tolerances'],'TOLERANCE_COVERAGE')
    rows=proposal.get('tolerance_stacks',[])
    _need(len(rows)==len(result['tolerance_stacks']),'STACK_TOTAL')
    targets={(t['i'],t['j']):(t['minus'],t['plus']) for t in src.get('limits',[])}
    for row,ind in zip(rows,result['tolerance_stacks']):
        expected=targets.get((ind['i'],ind['j']))
        if expected is not None:
            _need((row.get('limit_minus'),row.get('limit_plus'))==tuple(map(float,expected)),'LIMIT_CHANGED')
        else:_need('limit_minus' not in row and 'limit_plus' not in row,'LIMIT_UNAUTHORIZED')
        _need(all(row[k]==ind[k] for k in ('i','j','status','mm','minus','plus')) and
              sorted(row['path'])==ind['coefficients'] and sorted(row['missing'])==ind['missing'],'STACK_REPORT')
    return result
