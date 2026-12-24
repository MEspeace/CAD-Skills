"""Small candidate patches. The drawing producer may propose, never authorize, an edit."""
from collections import defaultdict,Counter
from pathlib import Path
import json,tempfile,os,hashlib
from prepare180 import index,read,must,findings,digest,measure
import checkpoint180 as cp

def stamp(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def snap(point,f):return tuple(round(float(x)*f,6) for x in point[:2])
def groups(doc,f):
    from audit156 import poly
    rows=defaultdict(list);words=defaultdict(list)
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer.startswith('V'):
            pts=poly(e);sig=tuple(snap(row,f) for row in pts)
            rows[(layer,min(sig,sig[::-1]))].append((e.dxf.handle,pts.tolist()))
        if e.dxftype()=='TEXT' and layer=='text':
            words[snap(tuple(e.dxf.insert),f)].append((e.dxf.handle,e.dxf.text))
    return rows,words
def scope(layer):return ('FRONT','TOP','RIGHT','SECTION')[int(layer[2])-1]
def calculate(p):
    import ezdxf
    from sheet180 import generate
    job=read(p/'contract.json');checks=findings(p);flags=set(checks['flags']);ops=[];covered=set()
    must(not checks['issues'] and not flags.intersection(('NOTE','FILL','SIZE','ROUTE')),'MANUAL_EVIDENCE')
    must(flags,'NO_REPAIR_NEEDED')
    f=25.4 if job['unit']=='in' else 1.
    doc=ezdxf.readfile(p/'readback.dxf')
    must(doc.units==(1 if f>1 else 4),'UNIT_CONFLICT')
    with tempfile.TemporaryDirectory(prefix='cad-proposal-') as tmp:
        t=Path(tmp)/'candidate'
        generate(p/'model.step',job,t)
        expected,words=groups(ezdxf.readfile(t/'draft.dxf'),f)
    actual,labels=groups(doc,f)
    # Round-trip DXF values can straddle the last decimal. Reconcile unique
    # equal paths with a very small pointwise mm tolerance before differencing.
    import math
    for sig in list(actual.keys()-expected.keys()):
        candidates=[]
        for alt in expected.keys()-actual.keys():
            if alt[0]!=sig[0] or len(alt[1])!=len(sig[1]):continue
            aa=actual[sig][0][1];bb=expected[alt][0][1]
            if any(all(math.dist(u,v)*f<1.e-7 for u,v in zip(aa,q)) for q in (bb,bb[::-1])):candidates.append(alt)
        if len(candidates)==1:actual[candidates[0]]=actual.pop(sig)
        must(len(candidates)<2,'NONUNIQUE_MATCH')
    missing=[];extras=[]
    for sig in sorted(actual.keys()|expected.keys()):
        x=actual.get(sig,[]);y=expected.get(sig,[])
        if len(x)==len(y):continue
        layer=sig[0];k=scope(layer)
        must(k in flags and doc.layers.get(layer).is_on() and not doc.layers.get(layer).is_frozen() and not doc.layers.get(layer).is_locked(),'UNEXPECTED_LAYER_DELTA')
        covered.add(k)
        for h,_ in x[len(y):]:
            if not y:extras.append((sig,h))
            ops.append(dict(action='erase',handle=h,layer=layer))
        for _,pts in y[len(x):]:
            missing.append(sig)
            ops.append(dict(action='add',layer=layer,points=pts))
    if extras:
        # Never erase unexplained construction lines. Accept one near-identical
        # translated/shortened path only with an independently flagged view.
        must(len(extras)==len(missing)==1,'UNEXPLAINED_EXTRA')
        a=extras[0][0];b=missing[0]
        must(a[0]==b[0] and len(a[1])==len(b[1]),'AMBIGUOUS_REPLACEMENT')
        import math
        distances=[math.dist(x,y) for x,y in zip(a[1],b[1])]
        must(max(distances)<=.5,'LARGE_SHIFT')
        h=extras[0][1]
        if len(a[1])==2 and doc.entitydb[h].dxftype()=='LINE':
            # Preserve the handle, owner and draw order of a shortened straight line.
            old=actual[a][0][1];target=expected[b][0][1]
            target=min((target,target[::-1]),key=lambda q:max(math.dist(u,v) for u,v in zip(old,q)))
            must(max(math.dist(u,v)*f for u,v in zip(old,target))<=.500001,'ENDPOINT_DRIFT')
            ops=[o for o in ops if o['action']!='add' and o.get('handle')!=h]
            ops.append(dict(action='reshape',layer=a[0],handle=h,points=target))
    for old_at in list(labels.keys()-words.keys()):
        near=[pt for pt in words.keys()-labels.keys() if math.dist(old_at,pt)<.000002]
        must(len(near)==1,'AMBIGUOUS_PLACEMENT')
        labels[near[0]]=labels.pop(old_at)
    must(labels.keys()==words.keys(),'TEXT_ANCHORS')
    for pt,orig in words.items():
        if labels[pt]==orig:continue
        must(len(orig)==len(labels[pt])==1,'AMBIGUOUS_ANCHOR')
        h,old=labels[pt][0];new=orig[0][1]
        if old==new:continue
        k='ID' if new==job['name'] or new.startswith('REV   ') else 'ANGLE' if new.endswith(' ANGLE') else 'UNITS' if new==job['profile']+'    /    '+job['unit'].upper() else 'COUNT' if ' BODY / ' in new else None
        must(k in flags,'UNAUTHORIZED_TEXT')
        ops.append(dict(action='text',layer='text',handle=h,oldText=old,newText=new));covered.add(k)
    must(covered==flags and 0<len(ops)<=8,'INCOMPLETE_PROPOSAL')
    return ops

def preview(p,revision):
    try:ops=calculate(p)
    except ValueError as ex:return dict(status='HOLD',approved=False,reason=str(ex)[:110])
    changes=[dict({k:v for k,v in o.items() if k!='points'},vertices=len(o.get('points',[])),digest=stamp(o)) for o in ops]
    return dict(status='PROPOSED',approved=False,revision=revision,plan=stamp([revision,ops]),changes=changes)
def normal(x):
    if isinstance(x,float):return round(x,7)
    if isinstance(x,list):return list(map(normal,x))
    if isinstance(x,dict):return {k:normal(v) for k,v in x.items()}
    return x

def compare(before,stage,ops):
    from audit156 import poly
    import ezdxf
    prev=read(before/'drawing.json')['L4'];after=read(stage/'drawing.json')['L4']
    erased={x['handle'] for x in ops if x['action']=='erase'}
    replaced={x['handle']:x for x in ops if x['action']=='text'}
    reshaped={x['handle']:x for x in ops if x['action']=='reshape'}
    added=after.keys()-prev.keys()
    must(prev.keys()-after.keys()==erased,'UNEXPECTED_ERASURE')
    for key in (prev.keys()&after.keys())-replaced.keys()-reshaped.keys():
        must(normal(prev[key])==normal(after[key]),'UNEXPECTED_EDIT_'+key)
    old=ezdxf.readfile(before/'readback.dxf');new=ezdxf.readfile(stage/'readback.dxf')
    for h,o in replaced.items():
        x=old.entitydb[h];y=new.entitydb[h]
        must(x.dxf.text==o['oldText'] and y.dxf.text==o['newText'] and x.dxf.layer==y.dxf.layer=='text' and
            x.dxf.style==y.dxf.style and x.dxf.insert.isclose(y.dxf.insert) and x.dxf.height==y.dxf.height,'WRONG_TEXT')
    def geom(layer,pts):return layer,tuple(snap(q,1) for q in pts)
    for h,o in reshaped.items():
        e=new.entitydb[h]
        must(e.dxftype()=='LINE' and prev[h]['native']==after[h]['native'] and
             geom(e.dxf.layer,poly(e))==geom(o['layer'],o['points']),'WRONG_RESHAPE')
    must(Counter(geom(new.entitydb[h].dxf.layer,poly(new.entitydb[h])) for h in added)==
         Counter(geom(o['layer'],o['points']) for o in ops if o['action']=='add'),'WRONG_NEW_GEOMETRY')
    def properties(doc):
        return {v.dxf.name:(v.dxf.color,v.dxf.flags,v.dxf.lineweight,v.dxf.linetype,v.dxf.plot) for v in doc.layers}
    must(properties(old)==properties(new),'LAYER_DRIFT')
def verify(stage):
    state=findings(stage)
    must(not (state['flags'] or state['issues'] or state['auxiliary']),'NOT_RESOLVED')
    from engtokens import unpack
    et=unpack(read(stage/'et.json'))
    proof=read(stage/'L0.json')['inputs']
    must(all(digest(stage/f)==proof[f] for f in ('sheet.dwg','sheet.pdf','readback.dxf','measured.json')),'HASH_DRIFT')
    return dict(status='REVIEW',approved=False,evidence=dict(dwg=proof['sheet.dwg'],pdf=proof['sheet.pdf'],
           readback=proof['readback.dxf'],measured=proof['measured.json'],checks=len(et['nodes'])-1))
def apply(root,revision,plan):
    def build(before,stage):
        ops=calculate(before)
        must(stamp([revision,ops])==plan,'STALE_PROPOSAL')
        with tempfile.TemporaryDirectory(prefix='cad-patch-') as tmp:
            output=Path(tmp)/'native'
            measure(before/'sheet.dwg',output,read(before/'contract.json'),os.environ['CAD180_DLL'],ops)
            index(before/'model.step',before/'contract.json',output,stage)
        compare(before,stage,ops)
        return dict(status='REOPENED',approved=False)
    return cp.transact(root,revision,'bounded verified copy',build,verify)
