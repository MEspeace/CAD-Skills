"""Build a hierarchical ledger for native trees recovered by this adapter.
Detect missing and reordered operations before comparing their dimensions.
This does not infer the historical author's original feature order.
"""
from pathlib import Path
import sys,json
from et190 import expected,dimensions,inspect,poses
from plan190 import check,read,sha
from verify190 import evaluate

def branches(p):
    """Return the ordered neutral operations in the adapter's native representation."""
    kind=p['kind']
    if kind=='plate':
        result=[('stock','PlateBase')]
        for f in p['operations']:
            prefix=f['id']+'_'+f['kind']
            suffixes=['_Web','_Start','_End'] if f['kind'].startswith('slot_') else ['', '_Seat'] if f['kind']=='counterbore' else ['']
            result.extend((f['id'],prefix+s) for s in suffixes)
        return result
    if kind=='pin':return [('stem','Stem'),('step','PinHead')]
    if kind=='sleeve':return [('outside','Bush'),('opening','BushBore')]
    check(kind=='profile','unknown operation')
    q=p['profile']
    return [('outline','Blank')]+[('opening','Slot'+str(i+1)) for i in range(len(q['openings']))]+[('diameter_group','Bores'+str(i+1)) for i in range(len({x['diameter'] for x in q['holes']}))]

def validate_tree(p,native,et,change=0):
    ordered=branches(p);steps=native['features']
    types={'ProfileFeature','Extrusion','ICE','Boss','Cut','BossThin'}
    raw=et['tree']['data']['features']
    check(not any(k['type'].lower().startswith('imported') for k in raw),'imported body')
    observed=[(f['name'],f['type']) for f in raw if f['type'] in types]
    check(observed==[(f['name'],f['type']) for f in steps],'snapshot drift')
    check(len(observed)==2*len(ordered),'feature coverage')
    dim=dimensions(et,expected(p,change));rows=[];used=set();unknown=0
    for j,(group,key) in enumerate(ordered):
        sk,op=steps[2*j:2*j+2]
        check((sk['name'],sk['type'])==(key+'Sketch','ProfileFeature') and op['name']==key and op['type']!='ProfileFeature','wrong operation order')
        check(not any(f['error'] or f['warn'] for f in (sk,op)),'feature rebuild problem')
        check(sk['constraint'] in (2,3),'invalid constraint status')
        weak=sk['constraint']==2
        unknown+=weak
        own=[item for item in dim if item['id'].split('@')[1] in (sk['name'],key)]
        check(all(item['id'] not in used for item in own),'duplicate driver')
        used.update(item['id'] for item in own)
        status='FLAG' if any(item['status']=='FLAG' for item in own) else 'PARTIAL' if weak else 'OK'
        rows.append(dict(group=group,operation=key,sketch=sk['name'],constraint_code=sk['constraint'],dimensions=own,status=status))
    check(len(used)==len(dim),'unowned dimension')
    check(unknown==native['under'] and native['sketchCount']==len(ordered),'sketch count drift')
    return dict(body=p['body'],kind=p['kind'],features=rows,drivers=len(dim),underdefined=unknown,
                flagged=sum(d['status']=='FLAG' for d in dim))

def assemble(source,plan,work,et):
    check(sha(source)==plan['source'],'source drift')
    geometry=evaluate(source,plan,work)
    docs={};poses_read=[]
    for p in plan['parts']:
        for suffix,change in ([('',0),('_edit',1)] if p['kind'] in ('plate','profile') else [('',0)]):
            key=p['id']+suffix
            native=read(work/(key+'-tree.json'));nodes=inspect(work,et,key,'SLDPRT')
            check(native['id']==key and native['body']==p['body'] and native['edited']==bool(change),'wrong native context')
            item=validate_tree(p,native,nodes,change);item['variant']=bool(change)
            item['native_sha256']=sha(work/(key+'.SLDPRT'));item['step_sha256']=sha(work/(key+'.step'))
            docs[key]=item
    if len(plan['parts'])>1:poses_read=poses(work,et,plan)
    flagged=sum(r['flagged'] for r in docs.values())+sum(r['status']=='FLAG' for r in poses_read)
    under=sum(v['underdefined'] for v in docs.values())
    status='HOLD' if geometry['status']!='REVIEW' or flagged else 'PARTIAL' if under else 'REVIEW'
    return dict(schema='native-tree-review/1',status=status,approved=False,source=plan['source'],
                geometry_status=geometry['status'],features=sum(len(v['features']) for v in docs.values()),
                drivers=sum(v['drivers'] for v in docs.values()),underdefined=under,flags=flagged,documents=docs,poses=poses_read)

if __name__=='__main__':
    source,plan,work,et=map(Path,sys.argv[1:5])
    try:report=assemble(source,read(plan),work,et)
    except (ValueError,KeyError,IndexError,TypeError,OSError,RuntimeError) as e:
        report=dict(status='HOLD',approved=False,error=str(e)[:250])
    with (work/'hierarchy.json').open('x',encoding='utf8') as f:json.dump(report,f,indent=1,allow_nan=False)
    print(work.name,report['status'],report.get('features'),report.get('drivers'),report.get('underdefined'),report.get('error'))
    if report['status']=='HOLD':raise SystemExit(1)
