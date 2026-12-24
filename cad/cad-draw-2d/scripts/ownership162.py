"""One linear-dimension owner per physical span, independently of view or sheet.

Inputs describe model-space projections in millimetres, never paper coordinates.
The planner returns a non-destructive proposal. The auditor checks actual rows.
"""
from itertools import combinations
from numbers import Real,Integral
from decimal import Decimal
from fractions import Fraction
from math import dist,isfinite,hypot

# Numeric noise in model-space transformations. These are not design tolerances.
EPS=1e-6
AXIS_EPS=1e-10
NEAR=10

def _need(condition,msg):
    if not condition:raise ValueError('OWNERSHIP162_'+msg)

def _label(s,field):
    _need((isinstance(s,str) and s.strip()==s and s and s.isprintable()) or
          (isinstance(s,Integral) and not isinstance(s,bool)),field)
    return str(s)

def _num(x,field):
    _need(isinstance(x,(Real,Decimal)) and not isinstance(x,bool),field)
    try:y=float(x)
    except (OverflowError,ValueError):raise ValueError('OWNERSHIP162_'+field) from None
    _need(isfinite(y) and abs(y)<=1e9,field)
    return y

def _direction(x):
    if isinstance(x,str):
        _need(x in ('X','Y','Z','-X','-Y','-Z'),'AXIS')
        return tuple((1. if x[0]!='-' else -1.) if c==x[-1] else 0. for c in 'XYZ')
    _need(isinstance(x,(list,tuple)) and len(x)==3,'AXIS')
    vector=tuple(_num(t,'AXIS') for t in x)
    length=hypot(*vector)
    _need(abs(length-1.)<=1e-9,'UNIT_AXIS')
    return tuple(t/length for t in vector)

def _row(row):
    _need(isinstance(row,dict),'ROW')
    required={'id','page','view','body','feature','axis','a','b','role','stage','mm'}
    optional={'priority','reference','minus','plus','lower','upper','revision','hidden','override',
              'faces','anchors','qualifier','detached'}
    _need(required<=row.keys(),'MISSING_FIELD')
    _need(row.keys()<=required|optional,'UNKNOWN_FIELD')
    d={k:_label(row[k],k.upper()) for k in ('id','page','view','body','feature','role','stage')}
    d['revision']=_label(row['revision'],'REVISION') if 'revision' in row else None
    _need(all(isinstance(row.get(k,False),bool) for k in ('reference','hidden','override','detached')),'BOOLEAN')
    _need(not row.get('hidden') and not row.get('override'),'HIDDEN_OR_OVERRIDDEN')
    _need(not row.get('detached'),'DETACHED')
    d['reference']=row.get('reference',False)
    d['qualifier']=_label(row['qualifier'],'QUALIFIER') if 'qualifier' in row else None
    _need(isinstance(row.get('priority',0),Integral) and not isinstance(row.get('priority',0),bool),'PRIORITY')
    d['priority']=int(row.get('priority',0))
    d['axis']=_direction(row['axis'])
    raw=[_num(row[k],'ENDPOINT') for k in ('a','b')]
    d['a'],d['b']=sorted(raw)
    d['faces']=d['anchors']=None
    if 'faces' in row:
        faces=row['faces']
        _need(isinstance(faces,(list,tuple)) and len(faces)==2,'FACES')
        labels=tuple(_label(f,'FACE') for f in faces)
        _need(labels[0]!=labels[1],'FACES')
        d['faces']=labels if raw[0]<raw[1] else labels[::-1]
    if 'anchors' in row:
        anchors=row['anchors']
        _need(isinstance(anchors,(list,tuple)) and len(anchors)==2,'ANCHORS')
        points=[]
        for target,pt in zip(raw,anchors):
            _need(isinstance(pt,(tuple,list)) and len(pt)==3,'ANCHOR')
            point=tuple(_num(c,'ANCHOR') for c in pt)
            _need(abs(sum(c*v for c,v in zip(point,d['axis']))-target)<=EPS,'ANCHOR_PROJECTION')
            points.append(point)
        d['anchors']=points if raw[0]<raw[1] else points[::-1]
    span=d['b']-d['a']
    d['mm']=_num(row['mm'],'VALUE')
    _need(span>EPS and d['mm']>0 and abs(span-d['mm'])<=min(EPS,span/1000),'LENGTH_MISMATCH')
    _need(('minus' in row)==('plus' in row) and ('lower' in row)==('upper' in row),'PARTIAL_TOLERANCE')
    _need(not ('minus' in row and 'lower' in row),'MIXED_TOLERANCE')
    tol=None
    if 'minus' in row or 'lower' in row:
        _need(not d['reference'],'REFERENCE_TOLERANCE')
        magnitude='minus' in row
        keys=('minus','plus') if magnitude else ('lower','upper')
        for k in keys:_num(row[k],'TOLERANCE')
        lo,hi=(Fraction(str(row[k])) for k in keys)
        if magnitude:
            _need(min(lo,hi)>=0,'TOLERANCE')
            lo=-lo
        _need(lo<=hi and lo>-span,'TOLERANCE')
        tol=(lo,hi)
    d['tol']=tol
    return d

def _load(rows):
    _need(not isinstance(rows,(str,bytes,dict,set)) and hasattr(rows,'__iter__'),'ROWS')
    data=list(map(_row,rows))
    _need(bool(data),'EMPTY_REGISTER')
    _need(len({r['id'] for r in data})==len(data),'REPEATED_ID')
    _need(len({r['revision'] for r in data})==1,'MIXED_REVISIONS')
    return data

def _scope(r):
    return (r['body'],r['feature'],r['role'],r['stage'],r['revision'])

def _site(r):
    return r['page'],r['view']

def _rank(r):
    sheet=r['page']
    return (r['priority'],(0,int(sheet)) if sheet.isascii() and sheet.isdigit() and len(sheet)<16 else (1,sheet),
            r['view'],r['id'])

def _gap(u,v):
    forward=dist(u['axis'],v['axis'])
    backward=dist(u['axis'],tuple(-x for x in v['axis']))
    tangent=min(forward,backward)
    if forward<=backward:
        delta=max(abs(u['a']-v['a']),abs(u['b']-v['b']))
    else:
        delta=max(abs(u['a']+v['b']),abs(u['b']+v['a']))
    # A named face pair cannot move along the same direction without a
    # revision or setup change. Bring shifted copies into conflict analysis.
    if tangent<=NEAR*AXIS_EPS and u['faces'] and v['faces'] and set(u['faces'])==set(v['faces']) and delta>NEAR*EPS:
        return NEAR
    return max(tangent/AXIS_EPS,delta/EPS)

def _match_group(group):
    rows=sorted(group,key=_rank)
    errors=[]
    for a,b in combinations(rows,2):
        tag=None
        same=sum(x*y for x,y in zip(a['axis'],b['axis']))>0
        faces=b['faces'] if same or not b['faces'] else b['faces'][::-1]
        points=b['anchors'] if same or not b['anchors'] else b['anchors'][::-1]
        if _gap(a,b)>1:tag='AMBIGUOUS_COINCIDENCE'
        elif a['faces']!=faces:tag='FACE_CONFLICT'
        elif bool(a['anchors'])!=bool(points) or (points and any(dist(x,y)>EPS for x,y in zip(points,a['anchors']))):
            tag='ANCHOR_CONFLICT'
        elif a['reference']==b['reference'] and a['qualifier']!=b['qualifier']:tag='QUALIFIER_CONFLICT'
        elif abs(a['mm']-b['mm'])>EPS:tag='VALUE_CONFLICT'
        elif not a['reference'] and not b['reference'] and a['tol']!=b['tol']:tag='TOLERANCE_CONFLICT'
        elif a['reference'] and b['reference'] and _site(a)==_site(b):tag='DUPLICATE_REFERENCE'
        elif a['reference']!=b['reference'] and _site(a)==_site(b):tag='SAME_VIEW_REFERENCE'
        if tag:errors.append(dict(reason=tag,ids=[a['id'],b['id']]))
    return rows,errors

def plan(rows):
    """Choose the lowest-priority-number occurrence without modifying inputs."""
    try:
        data=_load(rows)
    except ValueError as exc:
        reason=str(exc).removeprefix('OWNERSHIP162_')
        return _hold([dict(reason=reason,ids=[])])
    groups={};assign={};kept=[];ref=[];unbound=[];issues=[]
    for row in data:groups.setdefault(_scope(row),[]).append(row)
    for scope in groups.values():
        # Cluster all near matches, then require full pairwise agreement.
        # This avoids silently merging A~B and B~C when A and C disagree.
        todo=list(scope)
        while todo:
            part=[todo.pop()]
            for seed in part:
                near=[r for r in todo if _gap(seed,r)<=NEAR]
                todo=[r for r in todo if r not in near]
                part.extend(near)
            part,errors=_match_group(part)
            issues.extend(errors)
            control=[r for r in part if not r['reference']]
            refs=[r['id'] for r in part if r['reference']]
            ref.extend(refs)
            if not control:
                unbound.extend(refs)
                continue
            owner=control[0]['id'];kept.append(owner)
            for other in control[1:]:assign[other['id']]=owner
    if issues:return _hold(issues)
    return dict(status='REVIEW',approved=False,keep=sorted(kept),suppress=sorted(assign),owners=assign,
                references=sorted(ref),reference_only=sorted(unbound),conflicts=[],reason='PROPOSAL')

def _hold(errors):
    return dict(status='HOLD',approved=False,keep=[],suppress=[],owners={},references=[],reference_only=[],
                conflicts=errors,reason=errors[0]['reason'])

def check(rows,expected=None):
    """Accept actual readback rows with optional unsuppressed source candidates.

    Identifiers may change after reopening. Owner placement, source identity and
    measurable evidence may not. No printed copy is silently filtered here.
    """
    from ownership162check import verify
    return verify(rows,expected)
