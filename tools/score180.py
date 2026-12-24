"""Offline scoring only. Run after collecting blinded opinions. No truth keys enter a reviewer workspace."""
import sys,statistics,hashlib,json,subprocess,tempfile
from pathlib import Path
from collections import Counter
from PIL import Image,ImageChops
from opinion180 import receipt
from native14 import digest,read
from prepare180 import findings
from engine180 import matrix,SCOPES
from engtokens import canon,unpack
import tiktoken

def pixels(a,b):
    with tempfile.TemporaryDirectory() as d:
        imgs=[]
        for i,p in enumerate((a,b)):
            t=Path(d)/str(i)
            subprocess.run(['pdftoppm','-scale-to','3000','-singlefile','-gray','-png',str(p/'sheet.pdf'),str(t)],check=True,capture_output=True)
            with Image.open(t.with_suffix('.png')) as im:imgs.append(im.copy())
        diff=ImageChops.difference(*imgs).convert('L')
        return dict(size=diff.size,pixels=sum(diff.histogram()[1:]),bounds=diff.getbbox())
def expected(changes):
    truth=set()
    for name,row in changes.items():
        if name=='reverse':continue
        if 'layer' in row:code=SCOPES[5+int(row['layer'][2])]
        else:code=dict(title='ID',rev='ID',angle='ANGLE',body='COUNT',units='UNITS',fill='FILL',semantic='NOTE',override='SIZE')[name]
        truth.add(code)
    return truth

def used(rows):
    c=Counter()
    for r in rows:c.update(r['usage'])
    return dict(c,turnInput=c['cacheReadInputTokens']+c['cacheCreationInputTokens']+c['inputTokens'],sessions=len(rows),calls=sum(x['calls'] for x in rows),failed=sum(len(x['failed_calls']) for x in rows))
def measure(h):
    codec=tiktoken.get_encoding('o200k_base')
    size=lambda x:len(codec.encode_ordinary(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))))
    results={};sheets={};totals={};paired={};proofs={}
    for f in sorted((h/'opinions').glob('*/out.jsonl')):
        spec=f.parent.name;label=spec.split('-')[0]
        path=h/('work' if label in ['77BA42F8','AB0A8F5F','4AA6D5E7'] else 'review')/label
        args=read(f.parent/'args.json')
        assert args[args.index('--effort')+1]=='max' and args[args.index('--model')+1]=='claude-opus-5-6'
        results[spec]=receipt(path,f)
        results[spec]['log_hash']=digest(f)
        if spec.endswith('-eager'):paired[label]=[used([results[label]]),used([results[spec]])]
    for f in sorted((h/'truth').glob('*.json')):
        label=f.stem;t=read(f);k=t['k'];d=h/'verified'/label
        job=read(d/'contract.json');report=results[label]
        assert read(d/'L0.json')['inputs']['sheet.dwg']==digest(h/'raw'/label/'native/sheet.dwg')
        checks=findings(d);want=expected(t['changes'])
        assert checks==report['program'] and report['coverage']['answered']==12
        inp=read(d/'L0.json')
        assert inp['inputs']['step']==read(h/'samples'/(k+'.json'))['sha256']
        old=findings(h/'index'/label);et=read(d/'et.json')
        source=read(h/'samples'/(k+'.json'))
        sheets[label]=dict(job=job,source=source,phase=t['phase'],changes=t['changes'],expected=sorted(want),counts=inp['counts'],hashes=inp['inputs'],
           observed=dict(program=checks['flags'],initial=old['flags'],ai=report['coverage']['flags'],merged=report['flags']),
           tokens=dict(wire=size(et),unpacked=size(unpack(et)),matrix=size(matrix(d,report['revision']))),
           receipt=report)
        if want:
            proof=read(h/'receipts'/(label+'.json'))
            proofs[label]=proof
            if proof['receipt']['status']=='REVIEW':
                c=h/'repaired'/label
                assert proof['receipt']['evidence']['dwg']==digest(c/'sheet.dwg')
                assert proof['rollback']['status']=='ROLLED_BACK' and proof['stale']['status']=='HOLD'
                assert results['R'+label]['status']=='REVIEW' and not findings(c)['flags']
                sheets[label]['second']=results['R'+label]
                sheets[label]['proof']=proof
                clean=next(h/'verified'/g.stem for g in (h/'truth').glob('*.json') if read(g)['k']==k and not read(g)['phase'])
                sheets[label]['printDifference']=pixels(clean,c)
    for col in ('initial','program','ai','merged'):
        row=Counter(tp=0,fp=0,fn=0,tn=0)
        for v in sheets.values():
            want=set(v['expected']);got=set(v['observed'][col])
            row.update(tp=len(want&got),fp=len(got-want),fn=len(want-got),tn=len(set(SCOPES)-want-got))
        totals[col]=dict(row)
    totals['primary']=used([results[k] for k in sheets])
    totals['lazy']=used([results[k] for k in paired])
    totals['eager']=used([results[k+'-eager'] for k in paired])
    totals['repaired']=used([v for k,v in results.items() if k.startswith('R')])
    totals['all']=used(list(results.values()))
    totals['unknown']=sum(len(results[k]['coverage']['unknown']) for k in sheets)
    assert len(paired)==5 and len(sheets)==24 and len(results)==36
    totals['difference']={k:v['printDifference'] for k,v in sheets.items() if 'second' in v}
    totals['data']={k:sum(x['tokens'][k] for x in sheets.values()) for k in ['wire','unpacked','matrix']}
    totals['turns']=sum(len(x['receipt']['images']) for x in sheets.values())
    totals['pairedMedianPct']=round(statistics.median(100*(1-a['turnInput']/b['turnInput']) for a,b in paired.values()),2)
    return dict(sheets=sheets,paired=paired,totals=totals,receipts=proofs)
if __name__=='__main__':
    h=Path(sys.argv[1]);data=measure(h)
    (h/'summary.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1),'utf8')
    print(json.dumps(data['totals'],indent=1))
