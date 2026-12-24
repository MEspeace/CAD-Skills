"""Cross-check final original/error/reversed triads, edits and receipts with sealed truth only at evaluation."""
from pathlib import Path
from collections import Counter
from review190.ledger import read,write,file_hash,require,load
from review190.visual import verify
from review190.drawing import base_doc,signature,FAC
from audit182 import discrepancy,raster
import sys,time
import geom190,numpy as np

def compare(p,q):
    a,x=base_doc(p/'readback.dxf');b,y=base_doc(q/'readback.dxf')
    require(a.units==b.units,'UNITS')
    pairs={};peak=0.;count=0
    for e in x.values():
        if e.dxftype() in geom190.CURVES:pairs.setdefault(signature(e),[]).append(e)
    for e in y.values():
        if e.dxftype() not in geom190.CURVES:continue
        old=pairs[signature(e)].pop()
        u,v=[geom190.drawing_points(obj,FAC[a.units]) for obj in (old,e)]
        require(u.shape==v.shape,'CHANGED_PATH')
        if e.dxftype()=='LWPOLYLINE':require(old.dxf.flags==e.dxf.flags,'STYLE_DRIFT')
        peak=max(peak,float(min(np.linalg.norm(u-w,axis=1).max() for w in (v,v[::-1]))));count+=1
    require(not any(pairs.values()) and peak<1e-7,'DIFFERENCE')
    return dict(curves=count,max_mm=peak,pixels=discrepancy(raster(p/'sheet.pdf',3000),raster(q/'sheet.pdf',3000)))

def evaluate(h):
    job=h/'checked';d=job/'draw'
    sel=read(d/'selection.json')['all_ids'];data=[];usage=Counter();totals=Counter()
    for i in range(12):
        clean,k,reverse=sel[i*3:i*3+3]
        base=h/('dash' if i<5 else 'issue')
        visual=verify(base/'sheets'/clean,base/'live-sheets'/clean)
        require(visual==read(base/'live-sheets'/clean/'result.json') and not any(visual['ai'][v] for v in ('errors','missing')),'RECEIPT')
        usage.update(visual['usage']);usage.update(answers=len(visual['answers']),batches=visual['batches'])
        group=dict(ids=[clean,k,reverse],visual=visual['ai'],stages=[])
        for j,key in enumerate((clean,k,reverse)):
            f=job/'full'/key
            for _ in range(210):
                if (f/'report.json').exists():break
                time.sleep(2)
            r,rows=load(f)
            p=d/'cases'/key;truth=read(d/'truth'/(key+'.json'));cfg=read(p/'contract.json')
            require(r['files']['dwg']==file_hash(p/'native/sheet.dwg') and r['files']['pdf']==file_hash(p/'native/sheet.pdf') and cfg['source']==r['files']['step'],'BIND')
            require(truth['phase']==j,'VARIANT')
            if j==0:
                require(r['files']==read(base/'sheets'/key/'report.json')['files'],'COVERAGE')
                group.update(profile=cfg['profile'],kind=truth['k'],title=cfg['name'],number=cfg['number'],unit=cfg['unit'],format=cfg['format'],scale=cfg['scale'],dash=r['info']['dash_print'])
                for trace in group['dash']:
                    totals.update(long=trace['long_paths'],unresolved=len(trace['unresolved']),gaps=trace['gaps'],probes=trace['probes'])
            totals.update(r['counts']);totals.update(checks=r['checks'])
            group['stages'].append(dict(key=key,flags=r['flags'],unknown=r['unknown'],status=r['status'],checks=r['checks'],files=r['files']))
            if j==1:
                geo,other=truth['changes']
                target='DIMENSION/'+other['handle'] if other['kind']=='override' else 'REQUIRED_TEXT/'+str(cfg['texts'].index(other['before']))
                geo_hit=any(rows[oid]['kind']=='GEOMETRY' and rows[oid]['evidence']['data'].get('view')==geo['view'] for oid in r['flags'])
                hits=int(geo_hit)+int(target in r['flags'])
                totals.update(hits=hits,misses=2-hits)
                group.update(hits=hits,changes=truth['changes'])
            else:
                unrelated=[key for key in r['flags'] if not key.startswith('DASH_PRINT/')]
                totals.update(controls=1,geometric_or_label_alert=int(bool(unrelated)),control_hold=int(r['status']=='HOLD'))
        root=base/'repair'/k
        for _ in range(180):
            if (root/'ticket.json').exists():break
            time.sleep(2)
        raw=read(root/'ticket.json');ok=raw['result']['status']=='REVIEW'
        group['repair']=ok;group['reason']=raw['result'].get('reason')
        if ok:
            require(raw['before']['snapshot']==raw['restore']['snapshot'] and raw['restore']['status']=='ROLLED_BACK' and
                file_hash(root/'verified/sheet.dwg')==raw['result']['evidence']['dwg'],'ROLLBACK')
            group['delta']=compare(d/'cases'/clean/'native',root/'verified')
            totals.update(repair=1,printed_curves=group['delta']['curves'])
        else:
            require(not (root/'verified').exists() and 'DASH_PRINT/' in group['reason'],'UNEXPECTED_HOLD')
            from checkpoint180 import current
            require(file_hash(current(root/'transaction')/'sheet.dwg')==file_hash(d/'cases'/k/'native/sheet.dwg'),'FAILED_EDIT')
            proof=read(h/'detail-last'/clean/'detail-1/review.json')
            require(proof['status']=='REVIEW' and proof['source']==file_hash(d/'cases'/clean/'native/readback.dxf'),'DETAIL')
            totals.update(details=len(proof['targets']))
        data.append(group);print(clean,group['hits'],ok,visual['ai']['status'],flush=True)
    print(totals,usage,flush=True)
    write(h/'final-results.json',dict(approved=False,cases=data,counts=totals,usage=usage))
if __name__=='__main__':evaluate(Path(sys.argv[1]))
