"""Independent contract reader for bounded plate descriptions.

The text reader uses a quantity token stream and an explicit feature ledger.
The two observers are lazy imports so neither needs the other's file or CAD library.
"""
from collections import Counter
from pathlib import Path
from fractions import Fraction
import hashlib
import re
import unicodedata
import shapely as sh

UNITS={'in':Fraction(127,5),'mm':Fraction(1),'cm':Fraction(10)}
KEYS=('CN-M','EN-M','ISO-M','UK-M','JP-M','DE-M','US-M')
VALUE=r'(?:[0-9]{1,6}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})'
TOKEN=re.compile(r'(?P<number>'+VALUE+r')(?P<unit>cm|mm|in)?')

def _check(ok,code):
    if not ok:raise ValueError('INTENT170_'+code)

def _sentences(text):
    # Distinguish the English full stop from a decimal and keep the original clause.
    t=unicodedata.normalize('NFKC',text).strip()
    return [clause.strip() for clause in re.split(r'[;。\r\n]+|\.(?!\d)',t) if clause.strip()]

def _tokens(line):
    s=line.lower().replace('×','x').replace('∅','ø').replace('′′','in')
    s=re.sub(r'inches|inch|英寸|["″]','in',s)
    s=s.replace('厘米','cm').replace('毫米','mm')
    _check(not re.search(r'[0-9]\s+[0-9]',s),'BROKEN_NUMBER')
    s=re.sub(r'\s+','',s)
    _check(not re.search(r'\d[、:]\d|[#@~]',s),'NUMBER_DELIMITER')
    _check(not re.search(r'\.\.|\d{7,}',s),'NUMBER_FORMAT')
    # Coordinates are the only place where a digit-comma-digit pair is legal.
    s=re.sub(r'\(([^(),]+),([^(),]+)\)',r'(\1@\2)',s)
    _check(not re.search(r'\d,\d',s),'AMBIGUOUS_COMMA')
    s=re.sub(r'\)(?:,?(?:and|以及)|[,、和及与+&])\(',')+(',s)
    s=s.replace('、','').replace(':','').replace(',','')
    values=[]
    def encode(m):
        values.append((m['number'],m['unit']))
        return '#'
    return TOKEN.sub(encode,s),values

def _header(stream,values,data,roles):
    while stream:
        before=stream
        unit=re.match(r'(?:尺寸单位|单位|units?|all(?:dimensions)?in)(?:为|用|are|is)?(mm|cm|in)',stream)
        if unit:
            _check(data.get('unit',unit[1])==unit[1],'UNIT_CONFLICT')
            data['unit']=unit[1];roles.append('unit');stream=stream[unit.end():];continue
        datum=re.match(r'(?:原点[在为](?:毛坯)?左下角|以(?:外接矩形|板件|毛坯|板)?左下角(?:作为|为|作)(?:坐标)?原点|(?:origin|datum)(?:at)?(?:stock)?(?:bottom|lower)left(?:corner)?)',stream)
        if datum:
            _check('datum' not in data,'DUPLICATE_DATUM')
            roles.append('datum');data['datum']=datum[0]
            stream=stream[datum.end():];continue
        stock=re.match(r'(?:请)?(?:绘制|制作|设计|画|draft|draw)?(?:一块|一个|an?)?'
                       r'(?:rectangularplate|plate|矩形板|板件|底板|平板|板)?'
                       r'(?:长(?:度)?(?:为)?#宽(?:度)?(?:为)?#厚(?:度)?(?:为)?#|(?:with)?length#width#thickness#|'
                       r'(?:长x宽x厚|lxwxt)=?#(?:by|x)#(?:by|x)#)'
                       r'(?:的)?(?:矩形板|板件|底板|平板|板|rectangularplate|plate)?',stream)
        if stock:
            _check('base' not in data and ('板' in stock[0] or 'plate' in stock[0]),'STOCK_AMBIGUOUS')
            data['base']=values[:3];del values[:3];roles.append('stock')
            stream=stream[stock.end():];continue
        if before==stream:break
    return stream

def _metric(pair,unit):
    digits,suffix=pair
    return float(Fraction(digits)*UNITS[suffix or unit])

def _cuts(stream,values,data,stock,clause):
    length,width,t=stock
    s=re.sub(r'^(?:请)?(?:然后|同时|再|并|另)?','',stream)
    v=[_metric(pair,data['unit']) for pair in values]
    def feature(kind,x,y,a,b=None,depth=t,**kw):
        return dict(kind=kind,x=x,y=y,a=a,b=b,depth=depth,clause=clause,**kw)
    # An edge cut is reconstructed in sheet XY, not in the local depth/width frame.
    if s.startswith(('cut','remove','upper','lower','bottom','top','左','右','在左','在右')) and 'edge' not in s and '边' not in s:
        corner=re.fullmatch(r'在?([左右])([上下])角(?:处)?(?:切去|切掉|去掉|开)宽?#(?:高|x)#的?(?:矩形)?贯穿(?:矩形)?(?:台阶|缺口|切口)',s)
        if corner:
            loc=('T' if corner[2]=='上' else 'B')+('R' if corner[1]=='右' else 'L')
        else:
            corner=re.fullmatch(r'(?:cut|remove)?a?(upper|top|lower|bottom)(left|right)(?:corner)?through(?:step|notch|cut)(?:width)?#(?:height|by|x)#',s)
            _check(corner,'CORNER_OR_UNKNOWN_'+str(clause))
            loc=('T' if corner[1] in ('upper','top') else 'B')+corner[2][0].upper()
        if loc=='BL':_check(any(k in data['datum'] for k in ('外接矩形','毛坯','stock')),'DATUM_REMOVED')
        a,b=v
        return [feature('corner',length-a if loc.endswith('R') else 0.,width-b if loc.startswith('T') else 0.,a,b,tag=loc)]
    if '边' in s or 'edge' in s:
        m=re.fullmatch(r'在?(上|下|左|右|top|bottom|left|right)(?:侧边|边|edge)(?:中心(?:位于|在)?|centeredat|centreat|at)(x|y)=?#处?(?:切去|切掉|开|cut)?a?(?:rectangularthroughnotch)?(?:宽度?|width)#(?:深度?|depth)#的?(?:矩形贯穿缺口)?',s)
        _check(m and ('矩形贯穿缺口' in s or 'rectangularthroughnotch' in s),'EDGE_TYPE')
        side={'上':'T','右':'R','左':'L','下':'B'}.get(m[1],m[1][0].upper())
        at,span,drop=v
        if side in 'TB':
            _check(m[2]=='x' and span/2<at<length-span/2,'EDGE_X')
            return [feature('notch',at-span/2,width-drop if side=='T' else 0.,span,drop,tag=side)]
        _check(m[2]=='y' and span/2<at<width-span/2,'EDGE_Y')
        return [feature('notch',length-drop if side=='R' else 0.,at-span/2,drop,span,tag=side)]
    # Normalize only complete technical nouns, leaving any unknown qualifier visible.
    for pat,key in [(r'直径为?|孔径|diameter|dia|[φø⌀]','D'),
                    (r'的?(?:贯穿孔|通孔|throughholes?)','T'),
                    (r'的?(?:平底盲孔|flatbottomblindhole)','B'),
                    (r'(?:加|带|并开|withcounterbore)','C'),
                    (r'深度?|depth','H'),(r'宽度?|width','W')]:
        s=re.sub(pat,key,s)
    if '沿' in s or 'along' in s:
        line=re.fullmatch(r'(?:startingat|自|从)\(#@#\)起?(?:沿|along)\+([xy])(?:方向)?(?:每隔|间距|pitch)#(?:排|开|布置|place)?#(?:个|x)?D#T',s)
        _check(line,'ROW_SYNTAX')
        x,y,delta,_,d=v;count,suffix=values[3]
        _check(not suffix and re.fullmatch('[1-9]|10',count) and delta>0,'PATTERN')
        return [feature('through',x+(i*delta if line[1]=='x' else 0),y+(i*delta if line[1]=='y' else 0),d,
                        pattern=dict(index=i+1,count=int(count),pitch_mm=delta,axis=line[1].upper()))
                for i in range(int(count))]
    head,at,tail=s.partition('(#@#)')
    _check(at and re.fullmatch(r'(?:从正面|正面|frontface|fromfront)?(?:在孔中心|在孔心|孔中心在?|在中心|中心位于|中心在?|孔心在?|cent(?:er|re)(?:edat|at|s)?)',head),'CENTRE_AND_SIDE_'+str(clause))
    points=1
    while tail.startswith('+(#@#)'):
        points+=1;tail=tail[6:]
    shape=re.sub(r'^处?(?:分别|各)?(?:开设|加工|开|打|钻|做|add|cut|drill)?','',tail)
    sizes=v[2*points:]
    if shape in ('D#T','TD#'):kind='through'
    elif shape in ('D#H#B','BD#H#'):kind='blind'
    elif shape in ('D#TCD#H#的柱形沉孔','D#TCD#H#柱形沉孔','D#TCD#H#的平底沉孔','D#TCD#H#平底沉孔','TD#CD#H#'):
        kind='counterbore'
    elif re.fullmatch(r'总长#W#的?(?:水平|垂直|竖直)(?:腰形|圆端)(?:通槽|贯穿槽)',shape):
        kind='slot_x' if '水平' in shape else 'slot_y'
    elif re.fullmatch(r'(?:horizontal|vertical)(?:obround|roundended)throughslot(?:overalllength|totallength)#W#',shape):
        kind='slot_x' if shape.startswith('horizontal') else 'slot_y'
    else:raise ValueError('INTENT170_UNKNOWN_FEATURE_'+str(clause))
    if kind in ('blind','counterbore'):_check('正面' in head or 'front' in head,'MISSING_FRONT')
    b=sizes[1] if kind in ('slot_x','slot_y','counterbore') else None
    depth=sizes[-1] if kind in ('blind','counterbore') else t
    return [feature(kind,v[2*i],v[2*i+1],sizes[0],b,depth) for i in range(points)]

def support(f):
    x,y,a,b=f['x'],f['y'],f['a'],f['b']
    if f['kind'] in ('corner','notch'):return sh.box(x,y,x+a,y+b),0.
    if f['kind'].startswith('slot_'):
        half=(a-b)/2
        return (sh.LineString([(x-half,y),(x+half,y)]) if f['kind']=='slot_x' else
                sh.LineString([(x,y-half),(x,y+half)])),b/2
    return sh.Point(x,y),(b or a)/2

def _validate(stock,features):
    L,W,T=stock
    _check(min(stock)>.1 and max(stock)<100000 and T<min(L,W),'STOCK_LIMITS')
    _check(1<=len(features)<=10,'QUANTITY')
    bounds=sh.box(0,0,L,W);prior=[]
    for i,f in enumerate(features,1):
        f['id']='F'+str(i)
        k,a,b=f['kind'],f['a'],f['b']
        _check(a>0 and (b is None or b>0),'SIZE')
        if k in ('corner','notch'):_check(a<L and b<W,'EDGE_EXTENTS')
        if k=='counterbore':_check(b>a,'COUNTERBORE_SIZE')
        if k in ('counterbore','blind'):_check(0<f['depth']<T,'FRONT_DEPTH')
        if k.startswith('slot'):_check(a>b,'OVERALL_LENGTH')
        axis,r=support(f)
        if r:_check(bounds.contains(axis) and axis.distance(bounds.boundary)>r+.02,'CLEARANCE')
        for other,s in prior:_check(axis.distance(other)>r+s+.02,'INTERSECTION')
        prior.append((axis,r))

def read_source(text,key,projection):
    """Return a JSON-safe feature ledger; a source mismatch is an exception."""
    _check(key in KEYS and projection in ('first','third'),'PROFILE')
    _check(isinstance(text,str) and 0<len(text)<8000,'TEXT')
    data={};evidence=[];cuts=[]
    for i,line in enumerate(_sentences(text),1):
        stream,v=_tokens(line);roles=[]
        tail=_header(stream,v,data,roles)
        if tail:
            cuts.append((tail,v,i));roles.append('cut')
        _check(roles,'EMPTY_CLAUSE')
        evidence.append(dict(clause=i,source=line,roles=roles))
    _check(set(data)=={'base','unit','datum'},'INCOMPLETE_HEADER')
    stock=[_metric(q,data['unit']) for q in data['base']]
    features=[f for stream,values,index in cuts for f in _cuts(stream,values,data,stock,index)]
    _validate(stock,features)
    return dict(status='REVIEW',approved=False,request_sha256=hashlib.sha256(text.encode()).hexdigest(),
                origin='front stock lower left',unit=data['unit'],stock_mm=stock,profile=key,projection=projection,
                evidence=evidence,features=features,counts=dict(Counter(f['kind'] for f in features)),
                quantity=len(features),scope='DECLARED_PLATE_FEATURES')

def _observe(observer,text,path,key,projection):
    req=read_source(text,key,projection)
    try:
        result=observer(req,Path(path))
    except ValueError:raise
    except Exception as err:raise ValueError('INTENT170_UNREADABLE_'+type(err).__name__) from err
    result.update(status='REVIEW',approved=False,request_sha256=req['request_sha256'],profile=key,
                  projection=projection,counts=req['counts'],quantity=len(req['features']),unit=req['unit'],
                  stock_mm=req['stock_mm'])
    return result

def model(text,step,key,projection):
    from intent170model import observe
    return _observe(observe,text,step,key,projection)

def drawing(text,folder,key,projection):
    from intent170drawing import observe
    return _observe(observe,text,folder,key,projection)
