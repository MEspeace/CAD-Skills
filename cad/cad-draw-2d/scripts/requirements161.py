"""Compile only source-backed technical clauses. No standard, material or process defaults."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import hashlib,json,re

TYPES={'fit','parallel','surface','chamfer','thread','chain','material','process'}
TARGETS={'fit':'F1','parallel':'B','surface':'F1','chamfer':'E1','thread':'T1',
         'chain':'X1','material':'BODY','process':'BODY'}
SCHEMA={
    'fit':'nominal role mate bore_limits pin_limits intent allowed_gap',
    'parallel':'datum zone modifier value','surface':'parameter condition value stage',
    'chamfer':'leg angle_deg count side','thread':'system hand major pitch pilot model_as count x effective runout drill_depth through class',
    'chain':'terms right_nominal right_allowed right_role','material':'grade',
    'process':'stage for_material instruction'}
D=Decimal
class Hold(ValueError):pass

def need(flag,code):
    if not flag:raise Hold(code)

def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load(path):
    def distinct(items):
        out={}
        for k,v in items:
            need(k not in out,'DUPLICATE_FIELD '+k);out[k]=v
        return out
    return json.loads(Path(path).read_text('utf-8-sig'),object_pairs_hook=distinct)

def scalar(v):
    need(isinstance(v,(str,int,float,D)) and not isinstance(v,bool),'NUMBER')
    try:q=D(str(v))
    except InvalidOperation:raise Hold('NUMBER') from None
    need(q.is_finite() and abs(q)<D('1000000') and q.as_tuple().exponent>=-8,'NUMBER')
    return q

def text(v):
    need(isinstance(v,str) and re.fullmatch(r'[A-Z0-9][A-Z0-9 ./+_-]{0,39}',v),'UNSAFE_OR_LONG_NOTE')
    return v

def close(actual,wanted,code):
    need(abs(scalar(actual)-scalar(wanted))<=D('.00001'),code)

def limits(band):
    need(isinstance(band,list) and len(band)==2,'LIMITS_REQUIRED')
    lo,hi=map(scalar,band)
    need(lo<=hi,'LIMIT_ORDER')
    return lo,hi

def clearance(hole,shaft):
    lo,hi=limits(hole);a,b=limits(shaft)
    need(lo>0 and a>0,'NEGATIVE_DIAMETER')
    gap=(lo-b,hi-a)
    need(gap!=(D(0),D(0)),'ZERO_BAND')
    kind='CLEARANCE' if gap[0]>=0 else 'INTERFERENCE' if gap[1]<=0 else 'TRANSITION'
    return kind,gap

def stack(rows):
    # Independent linear worst-case interval. A diameter entering a radial
    # distance requires an explicit coefficient of 1/2, never an implicit one.
    result=[D(0),D(0)]
    for feature,band,factor in rows:
        a,b=limits(band);k=scalar(factor)
        need(abs(k)==(D('.5') if feature=='RADIAL_DIAMETER' else D(1)),'STACK_FACTOR')
        result[0]+=min(a*k,b*k);result[1]+=max(a*k,b*k)
    return tuple(result)

def resolve(spec,ledger):
    need(spec.get('doc') and spec.get('revision'),'MISSING_AUTHORITY')
    need(spec.get('status') in ('APPROVED_FOR_REVIEW','SYNTHETIC_TEST'),'UNAPPROVED_SOURCE')
    need(spec['length']=='mm' and spec['texture']=='um','SOURCE_UNITS')
    need(spec['revision']==ledger['revision'] and spec['part']==ledger['part'],'WRONG_REVISION')
    need(spec['drawing']==ledger['drawing'],'WRONG_DRAWING')
    need(spec['models']==ledger['models'],'STALE_MODEL')
    text(spec['doc']);text(spec['revision']);text(spec['part']);text(spec['drawing'])
    need(set(spec)=={'doc','revision','length','texture','part','drawing','models','required','clauses','status'},'UNSUPPORTED_SCOPE')
    need(set(spec['required'])==TYPES and len(spec['required'])==len(TYPES),'REQUIRED_SCOPE')
    items={};ids=set()
    for rule in spec['clauses']:
        k=rule['type'];need(k in TYPES,'UNSUPPORTED_CLAUSE')
        need(rule['rev']==spec['revision'],'STALE_CLAUSE')
        expected={'type','target','id','rev'}|set(SCHEMA[k].split())
        need(set(rule)==expected,'CLAUSE_SCHEMA '+k)
        need(k not in items,'SCOPE_CONFLICT '+k)
        need(rule['target']==TARGETS[k],'WRONG_FEATURE '+k)
        ref=text(rule['id']);need(ref not in ids and len(ref)<=6,'DUPLICATE_REFERENCE')
        ids.add(ref);items[k]=rule
    need(set(items)==TYPES,'UNRESOLVED '+','.join(sorted(TYPES-set(items))))
    m=ledger['geometry'];fit=items['fit'];n=scalar(fit['nominal'])
    close(m['bore'],n,'BORE_NOMINAL');close(m['pin'],n,'MATE_NOMINAL')
    need(fit['role']=='BORE' and fit['mate']=='P1' and m['axial_overlap']>0,'MATING_PAIR')
    kind,gap=clearance(fit['bore_limits'],fit['pin_limits'])
    need(kind==fit['intent'],'FIT_INTENT')
    lo,hi=limits(fit['allowed_gap'])
    need(lo<=gap[0] and gap[1]<=hi,'FIT_ENVELOPE')
    g=items['parallel']
    need(g['datum']=='A' and g['zone']=='TWO_PLANES' and g['modifier']=='NONE','DATUM_OR_ZONE')
    need(m['primary']=='A' and m['opposite']=='B' and m['parallel'],'PLANE_RELATION')
    need(0<scalar(g['value'])<scalar(m['thickness']),'GDT_LIMIT')
    r=items['surface']
    need(r['parameter'] in ('RA','RZ') and r['condition']=='MAX' and scalar(r['value'])>0,'TEXTURE')
    need(r['stage']=='FINAL' and 'roughness' not in items['process'],'FINISH_SCOPE')
    e=items['chamfer']
    need(type(e['count']) is int and e['count']==1 and e['side']=='ENTRY' and m['cones']==1,'EDGE_COUNT')
    close(m['chamfer'],e['leg'],'CHAMFER_LENGTH');close(m['angle'],e['angle_deg'],'CHAMFER_ANGLE')
    t=items['thread']
    need(type(t['count']) is int and len(t['x'])==2 and type(t['through']) is bool,'THREAD_COUNT')
    need(t['model_as']=='PILOT' and t['system']=='M' and t['hand'] in ('RH','LH'),'THREAD_ROLE')
    need(re.fullmatch(r'[0-9][A-Z]',t['class']),'THREAD_CLASS')
    need(len(m['pilots'])==t['count']==2,'THREAD_COUNT')
    need(scalar(t['major'])>scalar(t['pilot'])>scalar(t['pitch'])>0,'THREAD_DIAMETERS')
    need(scalar(t['effective'])>0 and scalar(t['runout'])>=0,'ENGAGEMENT')
    need(scalar(t['effective'])+scalar(t['runout'])<=scalar(t['drill_depth']),'THREAD_DEPTH')
    for index,p in enumerate(m['pilots']):
        close(p['diameter'],t['pilot'],'PILOT_DIAMETER')
        close(p['depth'],t['drill_depth'],'PILOT_DEPTH')
        need(p['through'] is t['through'],'END_CONDITION')
        close(p['x'],t['x'][index],'PILOT_POSITION')
        close(p['y'],m['width']/2,'PILOT_CENTERLINE')
    c=items['chain']
    xs=[scalar(q['x']) for q in m['pilots']]
    actual=[scalar(m['length']),xs[0],xs[1]-xs[0]]
    expected=[('L',1),('LEFT',-1),('PITCH',-1)]
    need(len(c['terms'])==3 and c['right_role']=='REFERENCE','CHAIN_CLOSURE')
    bands=[]
    for row,(name,factor),value in zip(c['terms'],expected,actual):
        need(set(row)=={'field','nominal','limits','factor'} and row['field']==name and row['factor']==factor,'CHAIN_DIRECTION')
        close(value,row['nominal'],'CHAIN_NOMINAL')
        a,b=limits(row['limits']);need(a<=value<=b,'CHAIN_LIMIT')
        bands.append((name,row['limits'],factor))
    rem=stack(bands);l,h=limits(c['right_allowed'])
    need(l<=rem[0]<=rem[1]<=h and l>0,'CHAIN_ENVELOPE')
    close(actual[0]-xs[1],c['right_nominal'],'CHAIN_CLOSURE')
    mat=items['material'];route=items['process']
    text(mat['grade']);text(route['instruction'])
    need(route['for_material']==mat['grade'] and route['stage']=='FINAL','PROCESS_CONFLICT')
    need(not re.search(r'[0-9]',route['instruction'].replace('F1','').replace('T1','').replace('E1','')),'UNSTRUCTURED_PROCESS_NUMBER')
    need(not re.search(r'\b(?:RA|RZ|HRC|THREAD|TOLERANCE|LIMIT|DRILL)\b',route['instruction']),'UNSTRUCTURED_PROCESS_REQUIREMENT')
    return dict(status='REVIEW',approved=False,authority=spec['doc'],rev=spec['revision'],
                synthetic=spec['status']=='SYNTHETIC_TEST',part=spec['part'],drawing=spec['drawing'],
                clauses=items,geometry=m,fit=kind,gap=list(map(str,gap)),right=list(map(str,rem)))

def compile_file(card,ledger,approved_digest):
    # The caller must pin the digest separately from an approved release index.
    need(Path(card).is_file(),'UNRESOLVED NO_DESIGN_CARD')
    need(hash_file(card)==approved_digest,'UNTRUSTED_SOURCE')
    spec=load(card)
    try:result=resolve(spec,ledger)
    except (KeyError,IndexError,TypeError,InvalidOperation) as e:raise Hold('INCOMPLETE_OR_INVALID '+str(e)) from None
    need(hash_file(card)==approved_digest,'SOURCE_CHANGED')
    result['authority_sha256']=approved_digest
    return result
