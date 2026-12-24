"""Native history and separate neutral geometry witnesses."""
from .ledger import read,require,digest,plain,unpack,Counter,file_hash
import math
def native_et(journal,wire,prior=None,native=None):
    import numpy as np
    et=unpack(read(wire));nodes=et['nodes']
    if native:require(et['files']['native']==file_hash(native),'NATIVE_ET_MISMATCH')
    old=unpack(read(prior)) if prior else {}
    if prior:require(et['header']['domain']==old['header']['domain'],'ET_DOMAIN')
    base=old.get('nodes',{})
    if et['header']['domain']=='solidworks':
        feat=nodes['tree']['data']['features'];journal.expect('SW_FEATURE',range(len(feat)))
        prev=base.get('tree',{}).get('data',{}).get('features')
        for i,f in enumerate(feat):
            different=prev is not None and (i>=len(prev) or f!=prev[i])
            item=f.get('type','').lower()
            state='FLAG' if different else 'UNKNOWN' if not item or 'imported' in item or f.get('suppressed') else 'OK'
            journal.put('SW_FEATURE',i,state,dict(actual=f,prior=prev[i] if different and i<len(prev) else None),
                'tree difference' if different else 'active configuration inventory')
        if prev and len(prev)>len(feat):journal.issue('REMOVED_FEATURES',prev[len(feat):],'FLAG')
        if not feat:journal.issue('NO_NATIVE_TREE')
        if prior and et['nodes']['policy']!=base['policy']:journal.issue('ACTIVE_CONFIG_OR_CONTEXT_CHANGED',state='FLAG')
        if not native:journal.issue('ET_ONLY_NO_NATIVE_REOPEN')
    n=len(nodes)-1;journal.expect('ET_NODE',[k for k in nodes if k!='policy'])
    known={};occurrences=[]
    for k,v in nodes.items():
        if k=='policy':continue
        t=v['kind'];data=v['data']
        changed=bool(prior) and base.get(k)!=v
        state='FLAG' if changed else 'OK'
        reason='baseline difference' if changed else 'intact ET node'
        if t=='occurrence':
            pose=np.asarray(data['pose'],float).reshape(3,4);a=pose[:,:3]
            if not np.allclose(a.T@a,np.eye(3),rtol=0,atol=1.e-7) or abs(np.linalg.det(a)-1)>1.e-7:
                state='FLAG';reason='non-rigid or mirrored pose'
            occurrences.append(k)
        if t=='measurement' and 'typecode' in data:
            q,=v['deps'];qty=nodes[q]['data'];known[k]=dict(id=data['id'],feature=data['feature'],unit=data['unit'],quantity=qty)
            if not data['id'] or data['unit']!=qty['unit']:state='FLAG';reason='quantity owner'
            if prior and base.get(q)!=nodes[q]:state='FLAG';reason='native value changed'
        if t=='scalar' and et['header']['domain']=='solidworks':known[k]=data
        journal.put('ET_NODE',k,state,dict(kind=t,source=data if t!='tree' else digest(data),prior=base.get(k) if changed else None),reason)
    journal.expect('SW_DIM',known)
    for k,q in known.items():
        journal.put('SW_DIM',k,journal.rows['ET_NODE/'+k]['status'],q,'native configuration value', ['ET_NODE/'+k])
    journal.meta['native']={'domain':et['header']['domain'],'nodes':n,'occurrences':len(occurrences),'comparison':bool(prior)}
    if prior:
        for k in base.keys()-nodes.keys():journal.put('ET_REMOVED',k,'FLAG',dict(previous=base[k]),'missing node')
    elif et['header']['domain']=='solidworks':
        journal.issue('NO_INDEPENDENT_FEATURE_TARGETS')

def geometry(journal,step,dxf,views,tol=.025,*,witness=None):
    import geom190
    report=geom190.review(step,dxf,views,tol_mm=tol)
    if witness is not None:
        import equivalence182
        report=equivalence182.reconcile(step,dxf,views,report,tol_mm=tol,witness=witness)
    if dxf is not None and views:
        for view in views:
            if view.get('tangent_layer'):
                from equivalence182 import validate_tangent_layer
                require(view.get('tangent_policy')=='ALL_VISIBLE_RG1','UNSPECIFIED_TANGENCY')
                extra=validate_tangent_layer(step,dxf,view,tol_mm=tol)
                report['rows'].extend(extra)
                if any(q['status']!='OK' for q in extra):report['status']='HOLD'
    journal.meta['geometry']=plain({k:v for k,v in report.items() if k not in ('rows','approved')})
    rows=report['rows'];journal.expect('GEOMETRY',[x['id'] for x in rows])
    for x in rows:
        journal.put('GEOMETRY',x['id'],x['status'],dict(type=x['kind'],data=x['evidence']),x['reason'])
    if not rows:journal.issue('GEOMETRY_UNAVAILABLE')
    if report['status']=='HOLD' and not any(r['status']!='OK' for r in rows):journal.issue('GEOMETRY_HELD')
    return report
