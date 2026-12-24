"""Bind original (pre-intervention) receipts to six independent new native SW captures."""
from pathlib import Path
from collections import Counter
from review190.ledger import read,write,file_hash,load,require
from review190.solid import inspect_sw
import traceback,sys
pairs=[('PairA','PairP01'),('PairA','Pair'),('AnchorA','AnchorP01'),('AnchorA','Anchor'),('Public210Placed','GVC210P01'),('Public307Placed','GVC307P01')]
def run(h,k,w,folder):
    src=h.parent/'1.9.0';d=src/'sw'/w
    native=h/'sw/native-views'/(k+'.json')
    raw=read(native);prior=src/('sw210b' if '210' in k else 'sw307b' if '307' in k else 'sw-journal')/k
    historical,rows=load(prior);path=lambda end:d/(k+end)
    files=dict(source=path('.SLDPRT') if path('.SLDPRT').exists() else path('.SLDASM'),
        step=path('.step'),views=path('-views.json'),dxf=path('.dxf'),pdf=path('.pdf'),drawing=path('.SLDDRW'),
        et=src/'sw'/('et307' if k.startswith('GVC307') else 'et')/(k+'.et.json'))
    if path('-tree.json').exists():files['tree']=path('-tree.json')
    for tag,f in files.items():require(file_hash(f)==historical['files'][tag],'HISTORIC_FILE_CHANGED_'+tag)
    require(raw['sha256']==historical['files']['drawing'],'SW_REFERENCE_DRIFT')
    raw.update(dxf_sha256=historical['files']['dxf'],step_sha256=historical['files']['step'],baseline_revision=historical['revision'])
    lock=h/'locked'/(k+'.json')
    if not lock.exists():write(lock,raw)
    require(read(lock)==raw,'WITNESS_CHANGED')
    target=h/folder/k
    if not (target/'report.json').exists():inspect_sw(target,**files,witness=lock,normalize=True)
    report,now=load(target)
    eq=report['info']['geometry']['equivalence']
    require(set('GEOMETRY/'+i for i in eq['raw_ids'])==set(historical['flags']),'DIFFERENT_POPULATION')
    proof=read(target/'curve-review.json');summary={}
    for key in historical['flags']:
        x=now[key]['evidence']['data']['equivalence'];old=rows[key]
        require(x['raw_status']==old['status'] and x['raw_reason']==old['reason'],'ORIGINAL_DECISION_CHANGED')
        summary[key]=dict(original=old['reason'],category=x['category'],accepted=x['accepted'],
            proof=x['proof'],view=old['evidence']['data'].get('view'),bbox=old['evidence']['data'].get('bbox_native'),
            after='ORIGINAL_EQUIVALENT' if x['accepted'] else 'REPROJECTED' if proof['status']=='REVIEW' and key[9:] not in proof['remaining'] else 'UNRESOLVED')
    write(target/'cases.json',summary)
    print(k,len(summary),eq['categories'],proof['status'],proof.get('reason'),len(proof.get('changes',[])),flush=True)
if __name__=='__main__':
    for w,k in pairs:
        try:run(Path(sys.argv[1]),k,w,sys.argv[2])
        except Exception:traceback.print_exc()
