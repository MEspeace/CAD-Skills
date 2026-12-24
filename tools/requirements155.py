"""Parse the short mechanical notation into a checked, unit-normalized job. All lengths become mm."""
from pathlib import Path
from decimal import Decimal
import re,math,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
PROFILES=json.loads((ROOT/'sw/solidworks-automation/scripts/five/editions.json').read_text('utf-8-sig'))
FAMILIES={'转接板':'adapter','法兰':'flange','台阶轴':'shaft','腔体':'tray'}
FIELDS={'长':'length','宽':'width','厚':'thick','孔径':'mount','横距':'px','纵距':'py','沉孔径':'counter',
        '沉深':'seat','凸台径':'hub','凸高':'rise','中心孔':'bore','外径':'outer','分度圆':'pcd','孔数':'count',
        '轴径':'journal','肩径':'shoulder','肩长':'reach','挡径':'collar','挡长':'stop','腔长':'pocket_x','腔宽':'pocket_y','腔深':'pocket_z'}
FIELDS.update({v:v for v in list(FIELDS.values())})
RULES=dict(adapter='length width thick px py mount counter seat hub rise bore',flange='outer thick hub rise bore pcd count mount',
           shaft='length journal shoulder reach collar stop bore',tray='length width thick px py mount pocket_x pocket_y pocket_z bore')
ANGLE={'第一角':'first','第三角':'third','first':'first','third':'third'}
UNITS={'毫米':'mm','英寸':'in','mm':'mm','in':'in'}
def require(ok,why):
    if not ok:raise ValueError(why)
def directions(s):
    return ANGLE.get(s)
def fields(chunk,unit):
    data={}
    for atom in re.split(r'[\s,，;；]+',chunk.strip()):
        t=re.fullmatch(r'([a-zA-Z_\u4e00-\u9fff]+)(?:=|＝|:|：)?[∅Φφ⌀]?([0-9]+(?:\.[0-9]+)?)(mm|in|毫米|英寸)?',atom)
        require(t is not None,'UNPARSED_FIELD '+atom)
        name,number,suffix=t.groups()
        require(name in FIELDS,'UNKNOWN_FIELD '+name)
        key=FIELDS[name]; require(key not in data,'DUPLICATE_FIELD '+name)
        value=Decimal(number); require(0<value<=10000,'INVALID_NUMBER '+name)
        if key=='count':
            require(not suffix and value==int(value),'COUNT_MUST_BE_INTEGER'); data[key]=int(value)
        else:
            actual=UNITS[suffix] if suffix else unit
            data[key]=float(value*(Decimal('25.4') if actual=='in' else Decimal(1)))
    return data
def validate(kind,x):
    expected=set(RULES[kind].split())
    require(set(x)==expected,'FIELDS missing='+','.join(sorted(expected-set(x)))+' extra='+','.join(sorted(set(x)-expected)))
    require(all(type(n) in [int,float] and math.isfinite(n) and n>=.05 and n<=5000. for n in x.values()),'OUTSIDE_MODEL_RANGE')
    if kind in ('adapter','tray'):
        dx=x['counter'] if kind=='adapter' else x['mount']
        require(min(x['length']-x['px'],x['width']-x['py'])>dx,'OPEN_EDGE')
        require(min(x['px'],x['py'])>dx,'HOLES_INTERSECT')
        if kind=='tray':
            require(x['bore']<min(x['pocket_x'],x['pocket_y']) and x['pocket_z']<x['thick'],'POCKET_PORT')
            require(x['pocket_x']<x['length'] and x['pocket_y']<x['width'],'POCKET_OUTSIDE')
            require(math.hypot(max(0,x['px']-x['pocket_x']),max(0,x['py']-x['pocket_y']))>dx,'POCKET_BREAKOUT')
        else:
            require(x['hub']<min(x['length'],x['width']) and x['bore']<x['hub'],'HUB_LIMIT')
            require(x['seat']<x['thick'] and x['counter']>x['mount'],'COUNTERBORE')
            require(math.hypot(x['px'],x['py'])>x['hub']+dx,'HUB_INTERFERENCE')
    if kind=='flange':
        require(3<=x['count']<=32 and int(x['count'])==x['count'],'COUNT_RANGE')
        require(x['outer']>x['pcd']+x['mount'] and x['pcd']-x['mount']>x['hub']>x['bore'],'FLANGE_LIMIT')
        require(x['pcd']*math.sin(math.pi/x['count'])>x['mount'],'ADJACENT_HOLES')
    if kind=='shaft':
        require(x['length']>x['reach']>x['stop'] and x['collar']>x['shoulder']>x['journal']>x['bore'],'SHAFT_ORDER')
def dimensions(kind,x):
    if kind=='shaft':return [x['collar'],x['collar'],x['length']]
    return ([x['outer']]*2 if kind=='flange' else [x['length'],x['width']])+[x['thick']+x.get('rise',0)]
def volume(kind,x):
    c=lambda d:math.pi*d*d/4
    if kind=='shaft':
        return c(x['journal'])*(x['length']-x['reach'])+c(x['shoulder'])*(x['reach']-x['stop'])+c(x['collar'])*x['stop']-c(x['bore'])*x['length']
    h=x['thick']
    base=c(x['outer']) if kind=='flange' else x['length']*x['width']
    v=(base-x.get('count',4)*c(x['mount'])-c(x['bore']))*h
    if kind=='tray':return v-(x['pocket_x']*x['pocket_y']-c(x['bore']))*x['pocket_z']
    v+=(c(x['hub'])-c(x['bore']))*x['rise']
    if kind=='adapter':v-=4*(c(x['counter'])-c(x['mount']))*x['seat']
    return v
def parse(line):
    raw=line.strip();head=raw.split(maxsplit=5)
    require(len(head)==6,'NEED_ID_FAMILY_PROFILE_PROJECTION_UNIT_FIELDS')
    name,label,profile,angle,u,tail=head
    require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,19}',name) and not re.fullmatch('CON|PRN|NUL|AUX|COM[0-9]|LPT[0-9]',name,re.I),'BAD_ID')
    kind=FAMILIES.get(label,label);proj=directions(angle)
    require(kind in RULES and profile in PROFILES and proj and u in UNITS,'BAD_HEADER')
    chunks=re.split(r'\s*(?:=>|→)\s*',tail)
    require(len(chunks)<=2 and all(chunks),'BAD_EDIT')
    x=fields(chunks[0],UNITS[u]);validate(kind,x)
    y=dict(x)
    if len(chunks)>1:
        y.update(fields(chunks[1],UNITS[u]));validate(kind,y)
        require(y.get('count')==x.get('count'),'NEW_PATTERN_REQUIRED')
        require(x!=y,'NO_CHANGE')
    states=[]
    for q in ([x,y] if len(chunks)==2 else [x]):
        states.append(dict(mm=q,box=dimensions(kind,q),volume=volume(kind,q)))
    return dict(id=name,family=kind,profile=profile,projection=proj,unit=UNITS[u],requirement=raw,
       sourceHash=hashlib.sha256(raw.encode('utf8')).hexdigest(),states=states)
def read_jobs(file):
    lines=Path(file).read_text('utf-8-sig').splitlines();result=[]
    for i,row in enumerate(lines,1):
        if not row.strip() or row.lstrip().startswith('#'):continue
        try:result.append(parse(row))
        except ValueError as exc:raise ValueError('line '+str(i)+' '+str(exc)) from exc
    require(result and len(set(q['id'].lower() for q in result))==len(result),'EMPTY_OR_DUPLICATE_ID')
    return result
