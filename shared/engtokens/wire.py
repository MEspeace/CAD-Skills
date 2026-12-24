"""Self-describing column transport. Data is never interpreted as a control tag."""
from .core import canon,require,digest,parse,validate
from collections import defaultdict
from itertools import chain
from copy import deepcopy
LIMIT=100000

def smallest(candidates):return min(candidates,key=lambda x:len(canon(x)))
def count(n):
    require(type(n)==int and 0<n<=LIMIT,'bad size')
    return n

def col(vals,level=0):
    n=count(len(vals))
    # Table of repeated feature witnesses or source records in one nested cell.
    if level<4 and n==1 and type(vals[0])==list and len(vals[0])>=2 and all(type(r)==dict for r in vals[0]):
        return smallest([['rows',table(vals[0],level+1)],['v',vals]])
    if n<2:return ['v',vals]
    codes=[canon(v) for v in vals]
    if len(set(codes))==1:return ['=',vals[0]]
    options=[['v',vals]]
    if all(type(x)==int for x in vals):
        step=vals[1]-vals[0]
        if all(v==vals[0]+step*i for i,v in enumerate(vals)):options.append(['i',vals[0],step])
    if n>=6 and all(type(x)==float for x in vals):
        from .series import encode_series,decode_series
        raw=[repr(x).removesuffix('.0') for x in vals]
        seq=encode_series(raw)
        if seq['k']!='lit' and [canon(float(z)) for z in decode_series(seq)]==codes:
            options.append(['f',seq])
    if n>=4 and all(type(x)==str for x in vals):
        from .series import encode_series,decode_series
        enc=encode_series(vals)
        if decode_series(enc)==vals:options.append(['s',enc])
    if len(set(codes))*2<=n:
        d={};ids=[];values=[]
        for code,val in zip(codes,vals):
            if code not in d:d[code]=len(values);values.append(val)
            ids.append(d[code])
        options.append(['d',values,ids])
    if level<4 and type(vals[0])==list and 0<len(vals[0])<=16 and all(type(v)==list and len(v)==len(vals[0]) for v in vals):
        options.append(['c',[col(list(ar),level+1) for ar in zip(*vals)]])
    if level<3 and all(type(v)==list for v in vals) and 16<sum(map(len,vals))<=LIMIT:
        # Ragged polylines: preserve each vertex, original split, widths and signed bulges.
        flat=list(chain.from_iterable(vals))
        if type(flat[0])==list and 2<=len(flat[0])<=8 and all(type(v)==list and len(v)==len(flat[0]) for v in flat):
            options.append(['b',[[len(v) for v in vals],col(flat,level+1)]])
    if level<4 and all(type(v)==list for v in vals) and any(len(v)>=3 for v in vals) and all(type(obj)==dict for v in vals for obj in v):
        options.append(['r',[table(v,level+1) for v in vals]])
    return smallest(options)

def uncol(obj,n,level=0):
    count(n);require(level<=5 and type(obj)==list and len(obj)>=2,'invalid column')
    op,v,*tail=obj
    require(len(tail)==int(op in ('i','d')),'column arity')
    if op=='=':out=[deepcopy(v) for _ in range(n)]
    elif op=='v':out=v
    elif op=='i':
        require(type(v)==type(tail[0])==int,'integer sequence')
        out=[v+i*tail[0] for i in range(n)]
    elif op in ('s','f'):
        from .series import decode_series
        require(type(v)==dict and v.get('n')==n,'sequence size')
        out=decode_series(v)
        if op=='f':out=[float(t) for t in out]
    elif op=='d':
        ids=tail[0]
        require(type(v)==list and type(ids)==list and len(ids)==n and
            all(type(j)==int and 0<=j<len(v) for j in ids) and set(ids)==set(range(len(v))),'dictionary coverage')
        out=[deepcopy(v[j]) for j in ids]
    elif op=='c':
        require(type(v)==list and 0<len(v)<=16,'component shape')
        out=list(map(list,zip(*(uncol(x,n,level+1) for x in v))))
    elif op=='b':
        lengths,values=v
        require(type(lengths)==list and len(lengths)==n and all(type(x)==int and x>=0 for x in lengths),'bad polyline lengths')
        flat=uncol(values,count(sum(lengths)),level+1)
        require(all(type(x)==list and 2<=len(x)<=8 for x in flat),'inconsistent vertices')
        out=[];pos=0
        for m in lengths:
            out.append(flat[pos:pos+m]);pos+=m
    elif op=='rows':
        require(n==1,'rows shape');out=[untable(v,level+1)]
    elif op=='r':
        require(type(v)==list and len(v)==n,'subtable count')
        out=[untable(vv,level+1) for vv in v]
    else:raise ValueError('unknown tag')
    require(type(out)==list and len(out)==n,'wrong row count')
    return out

def table(rows,level=0):
    require(len(rows)<=LIMIT,'table too long')
    groups=defaultdict(list)
    for i,record in enumerate(rows):
        # Separate families when this yields constant shape parameters.
        groups[tuple(sorted(record)),record.get('surface') if isinstance(record.get('surface'),str) else None].append(i)
    return [len(rows),[[col(ids),len(ids),{k:col([rows[i][k] for i in ids],level) for k in keys}]
                         for (keys,_),ids in groups.items()]]
def untable(data,level=0):
    n,groups=data;require(type(n)==int and 0<=n<=LIMIT and level<=5,'bad table size')
    out=[None]*n
    for encoded,m,c in groups:
        keys=uncol(encoded,m,level)
        require(type(c)==dict and all(type(i)==int and 0<=i<n for i in keys),'bad row id')
        cols={k:uncol(v,m,level) for k,v in c.items()}
        for j,i in enumerate(keys):
            require(out[i] is None,'duplicate row')
            out[i]={k:v[j] for k,v in cols.items()}
    require(None not in out,'missing rows')
    return out
def columns(nodes):
    groups=defaultdict(list)
    for key in sorted(nodes):
        r=nodes[key]
        groups[r['kind'],tuple(sorted(r['data']))].append(key)
    return [[kind,len(ids),col(ids),col([nodes[i]['deps'] for i in ids]),
        {key:col([nodes[i]['data'][key] for i in ids]) for key in keys}] for (kind,keys),ids in groups.items()]

def uncolumns(fields):
    rows={}
    for kind,n,ids,ds,cs in fields:
        keys=uncol(ids,n);deps=uncol(ds,n)
        require(type(cs)==dict and len(rows)+n<=LIMIT,'node budget')
        cols={k:uncol(coldata,n) for k,coldata in cs.items()}
        for j,key in enumerate(keys):
            require(type(key)==str and key not in rows,'duplicate ID')
            rows[key]=dict(kind=kind,deps=deps[j],data={k:v[j] for k,v in cols.items()})
    return rows

def pack(doc):
    validate(doc)
    return dict(op='et-columns/1',header=doc['header'],files=doc['files'],sha256=digest(doc),tables=columns(doc['nodes']))
def unpack(w):
    require(type(w)==dict and set(w)=={'op','header','files','sha256','tables'} and w['op']=='et-columns/1','bad wire')
    doc=dict(header=w['header'],files=w['files'],nodes=uncolumns(w['tables']))
    require(digest(doc)==w['sha256'],'wrong snapshot')
    validate(doc)
    return parse(canon(doc))
