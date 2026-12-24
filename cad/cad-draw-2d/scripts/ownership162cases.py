"""Read-only 1.6.1 NVU320 regression. Replays three *separate* design variants.
No native program is launched. All fault injection uses in-memory row copies.
"""
from collections import Counter
from pathlib import Path
import argparse,hashlib,json
from ownership162 import plan,check

def _read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def _need(ok,tag):
    if not ok:raise ValueError('REPLAY162_'+tag)

def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def _reverse(axis):
    return axis[1:] if axis.startswith('-') else '-'+axis

def faults(rows):
    """Exercise each actual measured item. A successful duplicate proposal
    never licenses accepting an extra dimension on a reopened drawing.
    """
    negatives=Counter();controls=Counter()
    for index,row in enumerate(rows):
        other=rows[:index]+rows[index+1:]
        extra=dict(row,id='copy',page=3,view='detail',priority=2)
        mirror=dict(extra,axis=_reverse(extra['axis']),a=-extra['b'],b=-extra['a'])
        def reject(tag,actual,required=rows):
            try:check(actual,required)
            except ValueError as exc:
                _need(str(exc).startswith('OWNERSHIP162_'),'WRONG_FAILURE')
                negatives[tag]+=1
            else:raise ValueError('MISSED_'+tag)
        for key,copy in [('cross_sheet',extra),('cross_view',dict(extra,page=1)),
                         ('mirrored',mirror),('swapped',dict(extra,a=extra['b'],b=extra['a']))]:
            hypothesis=rows+[copy];p=plan(hypothesis)
            _need(p['suppress']==['copy'] and p['owners']=={'copy':row['id']},'OWNER')
            check(rows,hypothesis)
            reject(key,hypothesis)
        reject('missing',other)
        for tag,change in [('wrong_length',dict(mm=row['mm']+.2)),('wrong_unit',dict(mm=row['mm']/25.4)),
                           ('override',dict(override=True)),('hidden',dict(hidden=True)),
                           ('same_value_moved',dict(a=row['a']+2,b=row['b']+2)),
                           ('different_body',dict(body='other')),('wrong_feature',dict(feature='other')),
                           ('wrong_role',dict(role='other')),('wrong_process',dict(stage='other')),
                           ('wrong_view',dict(view='other')),('wrong_page',dict(page=77)),
                           ('mixed_revision',dict(revision='other')),('renamed_ref',dict(reference=True)),
                           ('added_tolerance',dict(minus=0,plus=.001))]:
            reject(tag,other+[dict(row,**change)])
        for kind,alter in [('feature',dict(feature='independent')),('body',dict(body='other')),
                           ('role',dict(role='inspection')),('stage',dict(stage='blank')),
                           ('position',dict(a=extra['a']+200,b=extra['b']+200))]:
            plus=rows+[dict(extra,**alter)]
            _need(len(plan(plus)['keep'])==len(plus),'FALSE_MERGE')
            check(plus,plus)
            controls[kind]+=1
        ref=rows+[dict(mirror,reference=True)]
        _need(plan(ref)['references']==['copy'] and check(ref,ref)['references']==1,'REFERENCE')
        controls['reference']+=1
        check(other+[dict(mirror,view=row['view'],page=row['page'])],rows)
        controls['valid_reversal']+=1
        bad=rows+[dict(mirror,minus=0,plus=.02)]
        _need(plan(bad)['reason']=='TOLERANCE_CONFLICT','TOLERANCE_CONFLICT')
        reject('tolerance_conflict',bad)
    return dict(rejected=dict(negatives),accepted=dict(controls))

def _case(r,master,register,step):
    import ezdxf
    import numpy as np
    from inspect161 import check as verify161
    q=_read(r/'layout.json');revision=_hash(step)
    _need(revision==q['source'],'SOURCE')
    # Keep all old STEP / register / native view and plane tests in force.
    report=verify161(step,master,r,register,q['requested'])
    _need(report['status']=='REVIEW' and report['profile']=='EN-M' and not report['approved'],'PROFILE')
    _need(_read(master/'route.json')['axes']=='XZ','FRAME')
    bounds=_read(master/'inventory.json')['box']
    origins=[np.array(v['origin']) for v in _read(r/'1/proof.json')['views']]
    required=[];actual=[];manifest=[]
    def make(label,view,feature,axis,a,b,mm,role):
        return dict(id=label,revision=revision,page=1,body='NVU320',view=view,feature=feature,
                    axis=axis,a=float(a),b=float(b),mm=float(mm),role=role,stage='nominal')
    def pair(chain,i,j):
        return '|'.join(sorted([chain['ids'][i],chain['ids'][j]]))
    def role(chain,i,j):
        functional=q['requested'].get('xy'[chain['axis']],{}).get('policy',{}).get('functional',[])
        return 'functional' if [i,j] in functional else 'linear'
    for chain in q['chains']:
        k=chain['axis']
        for edge in chain['proposal']['edges']:
            i,j=edge['i'],edge['j']
            a,b=(chain['witnesses'][t][k] for t in (i,j))
            required.append(make('S'+str(len(required)),'V01',pair(chain,i,j),'XY'[k],a,b,edge['mm'],role(chain,i,j)))
    required.append(make('depth','V03','EXTENT|EXTENT','Z',bounds[0][2],bounds[1][2],
                         bounds[1][2]-bounds[0][2],'linear'))
    for page in (1,2):
        folder=r/str(page)/'native'
        d=ezdxf.readfile(folder/'readback.dxf');_need(d.units==4,'MM')
        nominal=_read(folder/'measured.json')
        m=[e for e in nominal if e['kind']=='DIM']
        by={e['id']:e for e in m}
        dims=list(d.modelspace().query('DIMENSION'))
        _need(len(by)==len(m)==len(dims)==report['pages'][page-1]['dimensions'],'READBACK')
        manifest.append(dict(page=page,dimensions=len(dims),hashes={f:_hash(folder/f) for f in
                              ('readback.dxf','sheet.dwg','measured.json')}))
        for e in dims:
            _need(page==1 and e.dxf.handle in by and e.dxf.text in ('','<>'),'TEXT_OR_PAGE')
            reading=by.pop(e.dxf.handle)
            texts=[t.dxf.text for t in e.virtual_entities() if t.dxftype() in ('TEXT','MTEXT')]
            amount=float(e.get_measurement())
            _need(texts==reading['values'] and len(texts)==1 and abs(float(texts[0])-amount)<1e-6 and
                  abs(reading['measure']-amount)<1e-6,'BLOCK_OR_VALUE')
            k=int(round(e.dxf.angle/90));_need(k in (0,1),'ANGLE')
            pts=np.array([list(e.dxf.defpoint2)[:2],list(e.dxf.defpoint3)[:2]])
            endpoints=pts-origins[0]
            chain=q['chains'][k]
            matches=[np.flatnonzero(np.linalg.norm(np.array(chain['witnesses'])-p,axis=1)<1e-5) for p in endpoints]
            if all(len(t)==1 for t in matches):
                i,j=sorted(int(t[0]) for t in matches);a,b=endpoints[:,k]
                row=make(e.dxf.handle,'V01',pair(chain,i,j),'XY'[k],a,b,amount,role(chain,i,j))
            else:
                _need(k==0 and all(not len(t) for t in matches),'UNMATCHED')
                a,b=(pts-origins[2])[:,0]
                row=make(e.dxf.handle,'V03','EXTENT|EXTENT','-Z',a,b,amount,'linear')
            actual.append(row)
    _need(len(actual)==6,'COUNT')
    return dict(approved=False,variant=r.name,native=manifest,readback=actual,
                audit=check(actual,required),faults=faults(actual))

def collision_trial(cases):
    # Intentional fault: three mutually exclusive layouts are mistaken for
    # simultaneous sheets. This is never a proposed drawing configuration.
    stack=[]
    for page,case in enumerate(cases,1):
        for row in case['readback']:
            stack.append(dict(row,id=case['variant']+'/'+row['id'],page=page))
    p=plan(stack)
    _need(p['status']=='REVIEW' and len(p['suppress'])==9,'OVERLAY')
    try:check(stack)
    except ValueError as exc:
        _need(str(exc)=='OWNERSHIP162_DUPLICATE_DRIVING','OVERLAY_CAUSE')
    else:raise ValueError('MISSED_OVERLAY')
    filtered=[r for r in stack if r['id'] in p['keep']]
    check(filtered,stack)
    return dict(scope='INTENTIONAL_MIXING_OF_ALTERNATIVES',owners=p['owners'],
                dimensions=len(stack),unique=len(filtered),detected=True,approved=False)

def run(folder):
    old=folder/'1.6.0';group=folder/'1.6.1/contrast'
    paths=[p for p in group.rglob('*') if p.is_file()]
    initial={p:_hash(p) for p in paths}
    cases=[_case(group/name,old/'master/NVU320',old/'register/NVU320.json',old/'samples/NVU320.step')
           for name in ('datum','pitch','span')]
    _need(initial=={p:_hash(p) for p in group.rglob('*') if p.is_file()},'CHANGED_INPUT')
    return dict(status='REVIEW',approved=False,cases=cases,unchanged_files=len(paths),fault_media='MEMORY_ONLY',
                artificial_overlay=collision_trial(cases),
                totals={key:sum(sum(c['faults'][key].values()) for c in cases) for key in ('rejected','accepted')})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('runs',type=Path)
    p.add_argument('evidence',type=Path)
    p.add_argument('--record',action='store_true')
    a=p.parse_args()
    data=run(a.runs.resolve())
    if a.record:
        with a.evidence.open('x',encoding='utf-8') as stream:json.dump(data,stream,allow_nan=False,indent=1)
    else:_need(data==_read(a.evidence),'EVIDENCE')
    print(data['totals'],data['unchanged_files'])
