"""Readback audit. Shares the input grammar but never calls the owner planner.

An all-pairs comparison uses the signed model axis and both interval endpoints.
Reconstruct minimum-rank owners by elimination. No geometry is redrawn here.
"""
from itertools import combinations
from math import hypot
from ownership162 import _load,_need,EPS,AXIS_EPS,NEAR

def _identical(a,b):
    if any(a[k]!=b[k] for k in ('body','feature','role','stage','revision')):return False
    u,v=a['axis'],b['axis']
    sign=1 if sum(x*y for x,y in zip(u,v))>=0 else -1
    direction=hypot(*(x-sign*y for x,y in zip(u,v)))
    p,q=(b['a'],b['b']) if sign>0 else (-b['b'],-b['a'])
    positional=max(abs(a['a']-p),abs(a['b']-q))
    if direction>NEAR*AXIS_EPS:return False
    if positional>NEAR*EPS:
        _need(not(a['faces'] and b['faces'] and sorted(a['faces'])==sorted(b['faces'])),'NAMED_ENDPOINT_MOVED')
        return False
    _need(direction<=AXIS_EPS and positional<=EPS,'AMBIGUOUS_COINCIDENCE')
    _need(abs(a['mm']-b['mm'])<=EPS,'VALUE_CONFLICT')
    for label in ('anchors','faces'):
        x,y=a[label],b[label]
        if x is None and y is None:continue
        _need(x is not None and y is not None,'MISSING_ANCHOR_DATA')
        for i in (0,1):
            l,r=x[i],y[i if sign>0 else 1-i]
            if label=='faces':_need(l==r,'FACE_CONFLICT')
            else:_need(sum((m-n)**2 for m,n in zip(l,r))<=EPS**2,'ANCHOR_CONFLICT')
    if a['reference']==b['reference']:
        _need(a['qualifier']==b['qualifier'],'QUALIFIER_CONFLICT')
        _need(a['tol']==b['tol'],'TOLERANCE_CONFLICT')
    return True

def _same_site(a,b):
    return a['page']==b['page'] and a['view']==b['view']

def _order(entry):
    key=entry['page']
    numeric=key.isascii() and key.isdigit() and len(key)<16
    return (entry['priority'],0 if numeric else 1,int(key) if numeric else key,entry['view'],entry['id'])

def _audit(data,candidates):
    discarded=set()
    for a,b in combinations(data,2):
        if not _identical(a,b):continue
        if a['reference'] and b['reference']:
            _need(not _same_site(a,b),'DUPLICATE_REFERENCE')
        elif a['reference']!=b['reference']:
            _need(not _same_site(a,b),'SAME_VIEW_REFERENCE')
        elif candidates:
            discarded.add(max((a,b),key=_order)['id'])
        else:
            _need(False,'DUPLICATE_DRIVING')
    return [r for r in data if r['id'] not in discarded]

def verify(rows,expected=None):
    observed=_audit(_load(rows),False)
    checked=expected is not None
    if checked:
        required=_audit(_load(expected),True)
        _need(len(required)==len(observed),'OWNER_COUNT')
        seen=set()
        for actual in observed:
            choices=[e for e in required if e['reference']==actual['reference'] and
                     _same_site(actual,e) and _identical(e,actual)]
            _need(len(choices)==1,'OWNER_MISSING_OR_CHANGED')
            hit=choices[0]['id']
            _need(hit not in seen,'OWNER_REUSED')
            seen.add(hit)
        _need(seen=={r['id'] for r in required},'INCOMPLETE')
    nref=sum(r['reference'] for r in observed)
    return dict(status='REVIEW',approved=False,independent=True,compared_to_expected=checked,
                dimensions=len(observed),driving=len(observed)-nref,references=nref,
                pages=len({r['page'] for r in observed}),
                views=len({(r['page'],r['view']) for r in observed}))
