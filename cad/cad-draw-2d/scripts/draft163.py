"""1.6.3 nominal feature study. A verified drawing of a feature does not clear a whole model."""
import argparse,json,re
from pathlib import Path
from native14 import digest,read
from draft154 import save
from draft_sources import require
from draft_sheet import cards
from detail158 import export
from incline163 import inventory,choose
from ring163 import extra
from axisview163 import make
from axischeck163 import check
import coverage163,shape163


def inspect(step):
    body=inventory(step);book=coverage163.inventory(step);sha=body['source']
    require(sha==book['sha256'] and len(body['bodies'])==book['bodies'],'SOURCE_REVISION')
    features=choose(body)
    for obj in body['bodies']:
        require(len(obj['faces'])==book['body_faces'][obj['body']-1],'BODY_INDEX')
    slots=shape163.recognize(step)
    require(slots['sha256']==sha,'SHAPE_SOURCE')
    compressed=[]
    if len(body['bodies'])==1:
        import shape163draw
        for plane in sorted({r['plane'] for r in slots['features']}):
            try:slot,boss=shape163draw.select(slots,plane)
            except ValueError:continue
            compressed.append(dict(id='B1-S'+str(plane),body=1,face=plane,view='PAIR',kind='SLOT_BOSS',
                score=400,walls=sorted(set(slot['walls']+boss['walls'])),features=[slot,boss]))
    rings=extra(step,features,book)
    queue=sorted(compressed+features+rings,key=lambda e:-e['score'])
    # Paired features on a known support own their walls. Keep alternatives visible.
    grouped={(t['body'],i) for t in compressed for i in t['walls']}
    for item in queue:
        item['alternative']=bool(item['view']=='AXIAL' and any((item['body'],i) in grouped for i in item['walls']))
    return dict(source=sha,models=body['bodies'],queue=queue,shape=slots,total=book['total'],approved=False)


def select(info,ids=None,limit=None):
    require(limit is None or type(limit)==int and limit>0,'PAGE_LIMIT')
    if ids is not None:
        require(isinstance(ids,(tuple,list)) and ids and len(set(ids))==len(ids),'TARGETS')
        lookup={f['id']:f for f in info['queue']}
        require(set(ids)<=set(lookup),'UNKNOWN_FEATURE')
        require(not limit or len(ids)<=limit,'MANDATORY_FEATURE_LIMIT')
        return [lookup[k] for k in ids]
    selected=[];support=set()
    for f in info['queue']:
        if f['alternative']:continue
        if f['view']=='AUX' and (f['body'],f['face']) in support:continue
        selected.append(f)
        if f['view'] in ('AXIAL','PAIR'):support.add((f['body'],f['face']))
    return selected[:limit]


def ledger(step,info,accepted):
    """All source faces remain in the result. CUT samples never discharge an entire face."""
    book=coverage163.inventory(step)
    require(book['sha256']==info['source'],'LEDGER_REVISION')
    proof={};readbacks={};identified={}
    for b in info['models']:
        for face in b['faces']:
            ix=b['body'],face['face']
            if face['kind'] in ('Plane','Cylinder','Cone','Sphere','Torus'):
                identified[ix]='Analytic '+face['kind']+' / location or coverage pending'
    for i,(target,file) in enumerate(accepted,1):
        readbacks[i]=file;sha=digest(file)
        bid=target['body'];code=target['id'];mode=target['view']
        traced=[]
        if mode in ('AUX','AXIAL'):traced.append(target['face'])
        if mode in ('AXIAL','PAIR'):traced.extend(target.get('walls',[]))
        if mode=='RING':
            for j in target['walls']:identified[bid,j]=code+' / two sampled cuts only, ends unresolved'
        for j in traced:
            proof.setdefault((bid,j),dict(body=bid,face=j,status='DRAWN',page=i,
                              readback_sha256=sha,evidence=code+' / '+mode))
    rows=list(proof.values())+[dict(body=b,face=f,status='IDENTIFIED',evidence=text)
                               for (b,f),text in identified.items() if (b,f) not in proof]
    return coverage163.assess(step,rows,info['source'],readbacks)


def audit_pair(step,loc,key,t):
    from shape163check import audit
    z=audit(step,loc,key,t['face'])
    return dict(status=z['status'],source=z['sha256'],feature=t['id'],profile=key,approved=False,
                kind=t['kind'],body=t['body'],paths=sum(z['views']),thin=[],readback_sha256=z['dxf'],
                printed=z['plot']['visible_samples'],details=z)


def single(step,title,key,dest,dll,t,number,background=None):
    if t['view']=='PAIR':
        import shape163draw
        shape163draw.native(step,dest/'1',key,title,dll,t['face'])
        save(dest/'request.json',dict(sha256=digest(step),sample=title,profile=key,target=t))
        return audit_pair(step,dest/'1',key,t)
    p,record=make(step,key,title,t,number,background)
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/'request.json',dict(sha256=digest(step),sample=title,profile=key,target=record))
    export(p,dest/'1',dll)
    result=check(step,dest)
    if result['thin']:
        require(result['thin']==[1] and t['view']!='RING','NEED_SECTION_DETAIL')
        from enlarge163 import add
        result['enlargement']=add(step,dest,dll)
    return result


def run(step,key,title,out,dll=None,ids=None,limit=None,plan_only=False):
    require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9 _.\\-]{0,19}',title) and key in cards and key.endswith('-M'),'TITLE_OR_PROFILE')
    require(step.suffix.lower() in ('.step','.stp') and (plan_only or dll is not None),'STEP_OR_DLL')
    out.mkdir(parents=True,exist_ok=False)
    report=dict(status='HOLD',version='1.6.3-local',profile=key,title=title,approved=False,complete_design=False,
                pages=[],holds=[],attempts=[])
    try:
        info=inspect(step)
        targets=select(info,ids,limit);save(out/'inventory.json',info)
        report.update(source=info['source'],requested=[q['id'] for q in targets],total=info['total'])
        require(targets,'NO_SUPPORTED_FEATURES')
        if plan_only:report['status']='PLAN_ONLY'
        else:
            accepted=[]
            for t in targets:
                i=len(accepted)+1;last=None
                modes=[None,False] if t['view']=='AXIAL' and len(info['models'])==1 else [None]
                for use in modes:
                    folder=out/(t['id']+('-removed' if use is False else ''))
                    try:
                        verified=single(step,title,key,folder,dll,t,i,use)
                    except (ValueError,RuntimeError) as exc:
                        last=str(exc)[:260];report['attempts'].append(dict(feature=t['id'],folder=folder.name,reason=last))
                        if last.startswith(('SECTION157_','HALF_SPACE','SECTION_VOLUME','NO_RETAINED_INK')):continue
                        break
                    save(folder/'audit.json',verified)
                    report['pages'].append(dict(id=t['id'],folder=folder.name,thin=verified['thin']))
                    accepted.append((t,folder/'1/native/readback.dxf'));last=None;break
                if last is not None:report['holds'].append(dict(id=t['id'],reason=last))
            report.update(balance=ledger(step,info,accepted))
            report['status']='HOLD' if not accepted or report['holds'] else 'PARTIAL'
            report['pending']=[f['id'] for f in info['queue'] if f['id'] not in [t['id'] for t,_ in accepted]]
        require(digest(step)==info['source'],'REVISION_CHANGED')
    except Exception as exc:
        report['reason']=str(exc)[:280];report['status']='HOLD'
    save(out/'status.json',report)
    return report


def verify(step,out):
    r=read(out/'status.json');require(r['pages'] and r['source']==digest(step),'EMPTY_OR_STALE')
    info=inspect(step);lookup={t['id']:t for t in info['queue']};accepted=[]
    require(json.loads(json.dumps(info))==read(out/'inventory.json'),'INVENTORY_CHANGED')
    for item in r['pages']:
        ident=item['id']
        require(ident in lookup and item['folder'] in (ident,ident+'-removed'),'UNKNOWN_STUDY')
        folder=out/item['folder'];task=read(folder/'request.json')
        require(task['profile']==r['profile'] and task['target']['id']==ident,'REQUEST_CHANGED')
        target=lookup[ident]
        if target['view']=='PAIR':obs=audit_pair(step,folder/'1',r['profile'],target)
        else:
            obs=check(step,folder)
            if obs['thin']:
                import enlarge163
                obs['enlargement']=enlarge163.verify(step,folder)
        require(json.loads(json.dumps(obs))==read(folder/'audit.json'),'AUDIT_CHANGED')
        accepted.append((target,folder/'1/native/readback.dxf'))
    require(json.loads(json.dumps(ledger(step,info,accepted)))==r['balance'],'COVERAGE_CHANGED')
    require(not r['approved'] and not r['complete_design'] and r['status'] in ('PARTIAL','HOLD'),'FALSE_APPROVAL')
    require([f['id'] for f in info['queue'] if f['id'] not in [t['id'] for t,_ in accepted]]==r['pending'],'SILENT_DROP')
    return r


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('step',type=Path);a.add_argument('--out',type=Path,required=True)
    a.add_argument('--profile');a.add_argument('--title',default='STUDY');a.add_argument('--dll',type=Path)
    a.add_argument('--feature',action='append');a.add_argument('--limit',type=int)
    mode=a.add_mutually_exclusive_group()
    mode.add_argument('--plan-only',action='store_true');mode.add_argument('--verify',action='store_true')
    args=a.parse_args()
    result=verify(args.step,args.out) if args.verify else run(args.step,args.profile,args.title,args.out,args.dll,args.feature,args.limit,args.plan_only)
    print(result['status'],len(result['pages']),result.get('reason',''))
    raise SystemExit({'PLAN_ONLY':0,'HOLD':1,'PARTIAL':2}[result['status']])
