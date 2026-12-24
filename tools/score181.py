"""Offline evaluator. Truth keys and hand-checked visual classifications are scoring-only."""
from pathlib import Path
from review190.ledger import read,write,file_hash,load,Counter
from review190.visual import verify
from collections import defaultdict
import sys
h=Path(sys.argv[1]);sel=read(h/'draw/selection.json')
stats=Counter();usage=defaultdict(Counter);cases=[]
def opinion(group,k):
    source=h/group/k;dest=h/('live-'+group)/k
    v=verify(source,dest)
    assert read(dest/'result.json')==v and not v['ai']['errors'] and not v['ai']['missing']
    assert v['revision']==read(source/'report.json')['revision']
    use=usage[group]
    use.update(v['usage']);use.update(tasks=len(v['answers']),batches=v['batches'],sheets=1,
            tiles=sum(row[0].startswith('P') for row in v['answers']),flags=len(v['ai']['flags']),unknown=len(v['ai']['unknown']))
    return v
for index,k in enumerate(sel['selected']):
    case=h/'draw/cases'/k;truth=read(h/'draw/truth'/(k+'.json'));cfg=read(case/'contract.json')
    path=next(h/group/k for group in ('latest','final') if (h/group/k/'report.json').is_file())
    r,rows=load(path)
    a=opinion('sheets',k);s=read(h/'sheets'/k/'report.json')
    assert all(r['files'][f]==s['files'][f] for f in ('dwg','dxf','pdf','contract','measure','step'))
    assert truth['phase']==index%3 and r['counts']['DIMENSION']==len(cfg['dimensions'])==3
    assert file_hash(case/'native/sheet.dwg')==r['files']['dwg']
    kinds=Counter(v['evidence']['type'] for v in rows.values() if v['kind']=='GEOMETRY')
    stats.update(kinds);stats.update(r['counts']);stats.update(rows=r['checks'])
    stage=dict(id=k,profile=cfg['profile'],name=cfg['name'],kind=truth['k'],phase=truth['phase'],faults=truth['changes'],
               counts=r['counts'],rows=r['checks'],flags=len(r['flags']),unknown=len(r['unknown']),objects=dict(kinds),
               status=r['status'],opinion=a['ai'],set=path.parent.name)
    if truth['phase']==1:
        geo,other=truth['changes'];layer=geo['layer']
        flagged=[rows[i] for i in r['flags']]
        detected=any(q['kind']=='GEOMETRY' and q['evidence']['data'].get('view')==geo['view'] for q in flagged)
        target='DIMENSION/'+other['handle'] if other['kind']=='override' else 'REQUIRED_TEXT/'+str(cfg['texts'].index(other['before']))
        title=target in r['flags']
        stats.update(tp=int(detected)+int(title),fn=2-int(detected)-int(title),bad_drawings=1)
        stage.update(detected=[detected,title])
        for mode,groups in [('repair',['retry','repair']),('blind',['automatic','auto'])]:
            base=next(h/x/k for x in groups if (h/x/k/'ticket.json').is_file())
            ticket=read(base/'ticket.json')
            ok=ticket.get('result',{}).get('status')=='REVIEW'
            stage[mode]=dict(run=base.parent.name,verified=ok,reason=ticket['plan'].get('reason'),changes=ticket['plan'].get('changes',[]))
            if ok:
                assert ticket['before']['snapshot']==ticket['restore']['snapshot'] and ticket['restore']['status']=='ROLLED_BACK'
                assert file_hash(base/'verified/sheet.dwg')==ticket['result']['evidence']['dwg']
                stats[mode]+=1
        stage['pixels']=read(h/'pixelcheck'/(k+'.json'))['pixels']
        stage['second']=opinion('post',k)['ai']
    else:
        stats.update(controls=1,fp=int(bool(r['flags'])),undecided=int(bool(r['unknown'])),visual_control_alerts=int(bool(a['ai']['flags'])))
    cases.append(stage)
for group,keys in [('sw-journal',['Pair','PairP01','Anchor','AnchorP01','GVC210P01','GVC307P01']),('sw210b',['GVC210P01']),('sw307b',['GVC307P01'])]:
    for k in keys:opinion(group,k)
for k,m in usage.items():m['totalInput']=sum(m[n] for n in ('inputTokens','cacheReadInputTokens','cacheCreationInputTokens'))
regs=read(h/'geometry/batch4-score.json')
result=dict(stats=dict(stats),usage=dict(usage),cases=cases,
   registration=dict(Counter(x['state'] for x in regs)),primary_registration=dict(Counter(x['state'] for x in regs if x['label'] in sel['selected'])))
write(h/'metrics.json',result)
print(stats,dict(usage),result['registration'],result['primary_registration'])
