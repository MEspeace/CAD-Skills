"""Evidence-bound plate operations. Lengths in mm, stock ranges always per side."""
from pathlib import Path
from decimal import Decimal as D
from requirements161 import load,hash_file,need,limits,scalar,compile_file,text,Hold
from requirements161geom import ledger

# The process contract covers only the declared three plate families.
OPS={
 '10':('S1','RAW',(),('A','X0','Y0'),('RAW_L','RAW_W','RAW_T','A_STOCK')),
 '20':('S2','CUT',('A','X0','Y0'),('B','PRE_F1'),('L','W','T','F1_X','F1_Y','PRE_F1')),
 '30':('S3','TREAT',('PRE_F1',),('POST_F1',),('DELTA','POST_F1','SHIFT','STOCK')),
 '40':('S4','FINISH',('POST_F1','A','X0','Y0'),('F1','E1'),('BORE','RA','CHAMFER','PARALLEL')),
 '50':('S4','THREAD',('F1','B'),('T1',),('LEFT','PITCH','T1_Y','PILOT','DEPTH','THREAD','FULL')),
 '60':('S5','INSPECT',('F1','E1','T1','B'),(),('PIN','CLEARANCE','RIGHT','MATERIAL'))}
OWNERS={field:k for k,v in OPS.items() for field in v[4]}
REFERENCE={'CLEARANCE','RIGHT'}
PROCEDURE={'RAW_L','RAW_W','RAW_T','A_STOCK','PRE_F1','DELTA','POST_F1','SHIFT','STOCK','PILOT','DEPTH'}
ROUTES={'HONE F1 AFTER STABILIZING':('STABILIZE','HONE'),
        'FINISH F1 AFTER COATING':('COAT','FINISH'),
        'GRIND F1 AFTER HEAT TREATMENT':('HEAT TREAT','GRIND')}

def role(field):
    if field in REFERENCE:return 'REF'
    if field in PROCEDURE:return 'PROC'
    if field=='PIN':return 'PAIR'
    return 'FINAL'

def order(steps):
    need(len(steps)==len(OPS) and {s['id'] for s in steps}==set(OPS),'OPERATION_SET')
    pending={s['id']:s for s in steps};done=[];evidence=set();owners={}
    while pending:
        active=[k for k,v in pending.items() if set(v['after'])<=set(done)]
        need(active,'CYCLE_OR_MISSING_PREDECESSOR')
        ready=[k for k in active if set(pending[k]['requires'])<=evidence]
        need(ready,'UNAVAILABLE_DATUM')
        k=min(ready);s=pending.pop(k)
        setup,kind,inputs,outputs,fields=OPS[k]
        need(len(s['after'])==len(set(s['after'])) and len(s['requires'])==len(set(s['requires'])) and len(s['creates'])==len(set(s['creates'])),'REPEATED_SETUP_DEPENDENCY')
        need(set(s)=={'id','setup','kind','requires','creates','after','assign'},'OPERATION_SCHEMA')
        need((s['setup'],s['kind'])==(setup,kind),'WRONG_SETUP')
        need(set(s['requires'])==set(inputs) and set(s['creates'])==set(outputs),'DATUM_CONTRACT')
        need(set(s['assign'])==set(fields),'OWNER_FIELDS')
        for field,value in s['assign'].items():
            need(field not in owners and OWNERS[field]==k,'DUPLICATE_OWNER')
            need(role(field)==value,'ROLE_CONFLICT '+field)
            owners[field]=[k,setup,value]
        evidence.update(outputs);done.append(k)
    need(set(owners)==set(OWNERS),'INCOMPLETE_OWNERSHIP')
    return done,owners

def interval(x):
    low,high=limits(x);need(low<high,'ZERO_INTERVAL');return low,high

def inside(q,band,code):
    lo,hi=interval(band)
    need(lo<=scalar(q)<=hi,code)
    return lo,hi

def f(x):
    return format(scalar(x).normalize(),'f')

def resolve(design,route):
    expected={'status','length','texture','part','drawing','revision','route','issue','design_sha256',
              'grade','locators','operations','treatment','finish','transfer','after_failure',
              'bands','max_radial_shift','axis_shift_limit','min_floor','rough_nominal',
              'radial_unit','drift_unit'}
    need(set(route)==expected,'UNSUPPORTED_PROCESS_FIELD')
    need(route['status'] in ('SYNTHETIC_TEST','APPROVED_FOR_REVIEW'),'PROCESS_AUTHORITY')
    need(not design['synthetic'] or route['status']=='SYNTHETIC_TEST','SYNTHETIC_BASIS')
    need(route['length']=='mm' and route['texture']=='um','PROCESS_UNITS')
    need(route['design_sha256']==design['authority_sha256'],'WRONG_DESIGN')
    need([route[k] for k in ('part','drawing','revision')]==[design[k] for k in ('part','drawing','rev')],'STALE_REVISION')
    for k in ['route','issue']:text(route[k])
    order_ids,owners=order(route['operations'])
    c=design['clauses'];m=design['geometry'];r=route['bands']
    need(set(r)=={'raw_l','raw_w','raw_t','stock_t','w','t','rough','drift','post','allowance','pilot','depth','x','y','hole_y'},'BAND_SCOPE')
    need(route['locators']=={'S1':'RAW CLAMPS','S2':'A X0 Y0','S3':'TREATMENT','S4':'A X0 Y0','S5':'A X0 Y0'},'CLAMP_BASIS')
    need(route['grade']==c['material']['grade'],'MATERIAL')
    need(ROUTES.get(c['process']['instruction'])==(route['treatment'],route['finish']),'TREATMENT_ORDER')
    need(route['transfer']=='RECHECK A X0 Y0 L W T BEFORE CUT','TRANSFER_GATE')
    need(route['after_failure']=='HOLD','UNSAFE_REWORK')
    need(route['radial_unit']=='PER_SIDE' and route['drift_unit']=='DIAMETER','ALLOWANCE_CONVENTION')
    lo,hi=interval(c['chain']['terms'][0]['limits'])
    width=inside(m['width'],r['w'],'WIDTH');thick=inside(m['thickness'],r['t'],'THICKNESS')
    for raw,final in [('raw_l',hi),('raw_w',width[1]),('raw_t',interval(r['stock_t'])[1]),('stock_t',thick[1])]:
        need(interval(r[raw])[0]>final,'BLANK_TOO_SMALL '+raw)
    for key,dimension in [('x','length'),('y','width'),('hole_y','width')]:
        inside(D(str(m[dimension]))/2,r[key],'LOCATION '+key)
    step=inside(route['rough_nominal'],r['rough'],'ROUGH_NOMINAL')
    shift=scalar(route['max_radial_shift']);need(shift>=0,'NEGATIVE_SHIFT')
    drift=interval(r['drift']);post=interval(r['post'])
    need((step[0]+drift[0],step[1]+drift[1])==post,'POST_TREATMENT_LIMITS')
    final=interval(c['fit']['bore_limits'])
    stock=((final[0]-post[1])/2-shift,(final[1]-post[0])/2+shift)
    bounds=interval(r['allowance'])
    need(0<bounds[0]<=stock[0]<=stock[1]<=bounds[1],'RADIAL_ALLOWANCE')
    t=c['thread']
    pilot=inside(t['pilot'],r['pilot'],'PILOT')
    need(0<pilot[0] and pilot[1]<scalar(t['major']),'PILOT_MAJOR')
    depth=inside(t['drill_depth'],r['depth'],'DEPTH')
    if t['through']:need(depth==thick,'THRU_LIMITS')
    else:need(thick[0]-depth[1]>=scalar(route['min_floor'])>0,'BLIND_FLOOR')
    need(scalar(t['effective'])+scalar(t['runout'])<=depth[0],'FULL_THREAD_DEPTH')
    # Conservative transition between any two accepted centre locations,
    # including shifts in both axes. This does not relax final location.
    spans=[interval(r[k])[1]-interval(r[k])[0] for k in ('x','y')]
    need(scalar(route['axis_shift_limit'])>=shift and shift**2>=sum(d**2 for d in spans),'RELOCATION_ERROR')
    need(scalar(route['rough_nominal'])>0,'INVALID_STOCK')
    return dict(status='REVIEW',approved=False,sequence=order_ids,assignments=owners,
                stock_mm=list(map(f,stock)),design=design,route=route)

def compile_case(folder,digest):
    root=Path(folder)
    need((root/'route.json').is_file(),'MISSING_ROUTE')
    need(hash_file(root/'route.json')==digest,'UNTRUSTED_ROUTE')
    route=load(root/'route.json')
    rel=load(root/'release.json');desc=ledger(root/'plate.step',root/'pin.step',rel)
    design=compile_file(root/'card.json',desc,route['design_sha256'])
    need(rel['authority_sha256']==route['design_sha256'],'RELEASE_MISMATCH')
    try:result=resolve(design,route)
    except (KeyError,IndexError,TypeError) as e:raise Hold('INCOMPLETE_ROUTE '+str(e)) from None
    need(hash_file(root/'route.json')==digest,'ROUTE_CHANGED')
    return dict(result,route_sha256=digest)
