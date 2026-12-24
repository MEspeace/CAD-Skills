"""Bounded bilingual plate descriptions. Nothing unparsed is silently dropped."""
from __future__ import annotations
from decimal import Decimal
import hashlib
import re
import unicodedata
import shapely as sh

PROFILES=('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M')
UNITS={'mm':'1','cm':'10','in':'25.4'}
METRIC=r'(?:mm|cm|in)'
D=r'(?:[0-9]{1,6}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})'
N=D+METRIC+'?'
X=r'('+N+r')'
PAIR=r'\('+N+'@'+N+r'\)'
LIST=r'('+PAIR+r'(?:(?:和|及|与|and|&|\+)'+PAIR+r')*)'
HEAD=r'(?:请)?(?:画|绘制|制作|设计|draw|draft)?(?:一块|一个|a|an)?'
BASE=HEAD+r'(?:矩形板|板件|平板|底板|板|rectangularplate|plate)?'
START=r'(?:请)?(?:再|然后|并|另|同时)?'
AT=r'(?:在孔中心|在孔心|孔中心在|孔中心|在中心|中心位于|中心在|孔心在|孔心|中心|位置|在|于|centeredat|centredat|centreat|centerat|at|centers|centres|center|centre)?'
MAKE=r'(?:处)?(?:分别|各)?(?:开设|加工|开|打|钻|做|cut|drill|add)?'
DIAM=r'(?:直径(?:为)?|孔径|[φø⌀]|diameter|dia)'
THRU=r'(?:的)?(?:贯穿孔|通孔|throughhole|throughholes)'
ENDS=r'(?:左上|右上|左下|右下|upperleft|upperright|lowerleft|lowerright|topleft|topright|bottomleft|bottomright)'
EDGES=r'(?:上|下|左|右|top|bottom|left|right)'
NW=r'(?:宽度?|width)'
DEPTH=r'(?:深度?|depth)'
CORNERS={'左上':'TL','右上':'TR','左下':'BL','右下':'BR','upperleft':'TL','upperright':'TR',
    'lowerleft':'BL','lowerright':'BR','topleft':'TL','topright':'TR','bottomleft':'BL','bottomright':'BR'}
SIDES=dict(zip(('上','下','左','右','top','bottom','left','right'),('T','B','L','R')*2))

def need(ok,why):
    if not ok:raise ValueError('BRIEF161_'+why)


def normalize(src):
    text=unicodedata.normalize('NFKC',src).lower()
    # Replace punctuation only after recognizing both numeric coordinates.
    for key,to in [('毫米','mm'),('厘米','cm'),('英寸','in'),('inches','in'),('inch','in'),('″','in'),('"','in'),('×','x'),('∅','ø')]:
        text=text.replace(key,to)
    # Reject malformed numerals rather than concatenating separated digits.
    need(not re.search(r'\d\s+\d',text),'SEPARATED_NUMERALS')
    text=re.sub(r'\s+','',text)
    text=re.sub(r'\(('+N+'),('+N+r')\)',r'(\1@\2)',text)
    text=re.sub(r'\),\(',')+(',text)
    text=re.sub(r'(?<=\)),?(?:以及|and)(?=\()','+',text)
    text=text.replace(')、(',')+(')
    need(not re.search(r'\d、\d',text),'AMBIGUOUS_NUMERAL')
    text=text.replace('、','')
    # Only grammatical separators, never strip a comma between digits.
    need(not re.search(r'\d,\d',text),'AMBIGUOUS_DECIMAL')
    return re.sub('[,:]','',text)


def mm(raw,unit):
    m=re.fullmatch('('+D+')('+METRIC+')?',raw)
    need(m,'BAD_VALUE '+raw)
    return float(Decimal(m[1])*Decimal(UNITS[m[2] or unit]))


def clauses(text):
    need(isinstance(text,str) and 0<len(text)<8000,'EMPTY_OR_LONG')
    text=unicodedata.normalize('NFKC',text)
    text=re.sub(r'(?<!\d)\.(?!\d)|(?<=\d)\.(?!\d)',';',text)
    return [t.strip() for t in re.split(r'[;。\n]+',text) if t.strip()]


def _header(clauses):
    body=datum=unit=None;stock_origin=False
    features=[];evidence=[]
    for idx,raw in enumerate(clauses,1):
        t=normalize(raw);tokens=[]
        while t:
            m=re.match(r'(?:尺寸)?(?:单位(?:为|用)?|units?(?:are|is)?|all(?:dimensions)?in)('+METRIC+r')',t)
            if m:
                need(unit is None or unit==m[1],'CONFLICTING_UNITS')
                unit=m[1];t=t[m.end():];tokens.append('unit');continue
            m=re.match(r'(?:以(?:外接矩形|板件|板|毛坯)?左下角(?:作为|为|作)(?:坐标)?原点|原点(?:在|为)(?:毛坯)?左下角|(?:datum|origin)(?:at)?(?:stock)?(?:lower|bottom)left(?:corner)?)',t)
            if m:
                need(datum is None,'DUPLICATE_ORIGIN')
                datum='LL';stock_origin=any(word in m[0] for word in ('毛坯','外接矩形','stock'))
                t=t[m.end():];tokens.append('datum');continue
            m=re.match(BASE+r'(?:长(?:度)?(?:为)?'+X+r'宽(?:度)?(?:为)?'+X+r'厚(?:度)?(?:为)?'+X+r')'+r'(?:的)?(?:矩形板|板件|平板|底板|板|plate)?',t)
            if not m:
                m=re.match(BASE+r'(?:with)?length'+X+r'width'+X+r'thickness'+X,t)
            if not m:
                m=re.match(BASE+r'(?:长x宽x厚|lxwxt)=?'+X+r'(?:x|by)'+X+r'(?:x|by)'+X+r'(?:的)?(?:矩形板|板件|平板|底板|板|rectangularplate|plate)?',t)
            if m:
                need(body is None,'DUPLICATE_BASE')
                need('板' in m[0] or 'plate' in m[0],'PLATE_SHAPE_REQUIRED')
                body=m.groups()
                t=t[m.end():];tokens.append('base');continue
            features.append((idx,t,raw));tokens.append('feature');break
        evidence.append(dict(clause=idx,source=raw,roles=tokens))
    need(unit in UNITS,'UNIT_REQUIRED')
    need(body is not None,'LENGTH_WIDTH_THICKNESS_REQUIRED')
    need(datum=='LL','LOWER_LEFT_ORIGIN_REQUIRED')
    return tuple(mm(v,unit) for v in body),unit,features,evidence,stock_origin


def _features(q,stock,unit,clause):
    L,W,T=stock
    q=re.sub('^'+START,'',q)
    def val(s):return mm(s,unit)
    def corner(name,a,b):
        edge=CORNERS[name];w,h=val(a),val(b)
        return [dict(kind='corner',tag=edge,x=L-w if edge[1]=='R' else 0.,y=W-h if edge[0]=='T' else 0.,a=w,b=h,depth=T)]
    m=re.fullmatch(r'(?:在)?('+ENDS+r')角(?:处)?(?:切去|切掉|去掉|开)(?:宽)?'+X+r'(?:x|高)'+X+r'(?:的)?(?:矩形)?贯穿(?:矩形)?(?:台阶|缺口|切口)',q)
    if m:return corner(*m.groups())
    m=re.fullmatch(r'(?:cut|remove)?(?:a)?('+ENDS+r')(?:corner)?(?:throughstep|throughnotch|throughcut)(?:width)?'+X+r'(?:x|by|height)'+X,q)
    if m:return corner(*m.groups())
    m=re.fullmatch(r'(?:在)?('+EDGES+r')(?:侧边|边|edge)(?:中心(?:在|位于)?|centeredat|centreat|at)([xy])=?'+X+
        r'(?:处)?(?:切去|切掉|开|cut)?(?:a)?(?:rectangularthroughnotch)?'+NW+X+DEPTH+X+r'(?:的)?(?:矩形贯穿缺口)?',q)
    if m and ('贯穿缺口' in q or 'throughnotch' in q):
        side=SIDES[m[1]];horizontal=side in 'TB';need(m[2]==('x' if horizontal else 'y'),'EDGE_DATUM_AXIS')
        pos,w,h=map(val,m.groups()[2:])
        need(w/2<pos<(L if horizontal else W)-w/2,'NOTCH_POSITION')
        if horizontal:x,y=pos-w/2,W-h if side=='T' else 0
        else:x,y=L-h if side=='R' else 0,pos-w/2
        return [dict(kind='notch',tag=side,x=x,y=y,a=w if horizontal else h,b=h if horizontal else w,depth=T)]
    # A row is defined by its first centre, positive axis, count and pitch.
    m=re.fullmatch(r'(?:从|自|startingat)('+PAIR+r')(?:起)?(?:沿|along)\+([xy])(?:方向)?(?:每隔|间距|pitch)'+X+
                   r'(?:排|开|布置|place)?([1-9][0-9]?)(?:个|x)?'+DIAM+X+THRU,q)
    if m:
        first,axis,spacing,n,dia=m.groups();x,y=map(val,first[1:-1].split('@'));pitch=val(spacing)
        need(int(n)<=10 and pitch>0,'ROW_COUNT_OR_PITCH')
        return [dict(kind='through',x=x+(axis=='x')*i*pitch,y=y+(axis=='y')*i*pitch,a=val(dia),b=None,depth=T)
                for i in range(int(n))]
    side=bool(re.match(r'(?:从正面|正面|fromfront|frontface)',q))
    q=re.sub(r'^(?:从正面|正面|fromfront|frontface)','',q)
    m=re.match(AT+LIST+MAKE,q)
    need(m,'UNKNOWN_CLAUSE_'+str(clause))
    explicit_center=any(u in q[:m.end()] for u in ('心','center','centre'))
    pts=[tuple(map(val,pair.split('@'))) for pair in re.findall(r'\(([^()]+)\)',m[1])]
    feature=q[m.end():]
    def shapes(kind,a,b=None,depth=None):
        need(explicit_center,'FEATURE_CENTER_REQUIRED')
        return [dict(kind=kind,x=x,y=y,a=val(a),b=None if b is None else val(b),depth=T if depth is None else val(depth)) for x,y in pts]
    m=re.fullmatch(DIAM+X+THRU,feature) or re.fullmatch(THRU+DIAM+X,feature)
    if m:return shapes('through',m[1])
    m=re.fullmatch(DIAM+X+DEPTH+X+r'(?:的)?平底盲孔',feature) or re.fullmatch(r'flatbottomblindhole'+DIAM+X+DEPTH+X,feature)
    if m:
        need(side,'BLIND_SIDE_REQUIRED')
        return shapes('blind',m[1],depth=m[2])
    m=re.fullmatch(DIAM+X+THRU+r'(?:加|带|并开)(?:直径|φ|ø)'+X+DEPTH+X+r'(?:的)?(?:柱形沉孔|平底沉孔)',feature)
    if not m:m=re.fullmatch(THRU+DIAM+X+r'withcounterbore'+DIAM+X+DEPTH+X,feature)
    if m:
        need(side,'COUNTERBORE_SIDE_REQUIRED')
        return shapes('counterbore',*m.groups())
    m=re.fullmatch(r'总长'+X+NW+X+r'(?:的)?(水平|竖直|垂直)(?:腰形|圆端)(?:通槽|贯穿槽)',feature)
    if m:return shapes('slot_x' if m[3]=='水平' else 'slot_y',m[1],m[2])
    m=re.fullmatch(r'(horizontal|vertical)(?:obround|roundended)throughslot(?:overalllength|totallength)'+X+NW+X,feature)
    if m:return shapes('slot_x' if m[1]=='horizontal' else 'slot_y',m[2],m[3])
    raise ValueError('BRIEF161_UNKNOWN_OR_INCOMPLETE_FEATURE_'+str(clause))


def footprint(f):
    k=f['kind'];x,y,a,b=[f[p] for p in ('x','y','a','b')]
    if k in ('corner','notch'):return sh.box(x,y,x+a,y+b)
    if k.startswith('slot'):
        dx=(a-b)/2 if k=='slot_x' else 0
        dy=(a-b)/2 if k=='slot_y' else 0
        return sh.LineString([(x-dx,y-dy),(x+dx,y+dy)]).buffer(b/2,quad_segs=128)
    return sh.Point(x,y).buffer((b if k=='counterbore' else a)/2,quad_segs=128)


def parse(text,profile,projection):
    need(profile in PROFILES and projection in ('first','third'),'PROFILE_OR_PROJECTION')
    stock,unit,entries,evidence,stock_origin=_header(clauses(text))
    L,W,T=stock
    need(min(stock)>.1 and max(stock)<100000 and T<min(L,W),'STOCK_RANGE')
    features=[]
    for j,q,raw in entries:
        for f in _features(q,stock,unit,j):
            need(f.get('tag')!='BL' or stock_origin,'AMBIGUOUS_ORIGIN_AFTER_STEP')
            f.update(clause=j,id='F'+str(len(features)+1),rule='plate.'+f['kind'])
            features.append(f)
    need(features,'FEATURE_REQUIRED')
    need(len(features)<=10,'FEATURE_CAPACITY')
    ext=sh.box(0,0,L,W)
    previous=[]
    for f in features:
        k,x,y,a,b,depth=[f[v] for v in ('kind','x','y','a','b','depth')]
        need(a>0 and (b is None or b>0),'POSITIVE_SIZE')
        if k in ('blind','counterbore'):need(0<depth<T,'CUT_DEPTH')
        if k=='counterbore':need(b>a,'COUNTERBORE_DIAMETER')
        if k.startswith('slot'):need(a>b,'SLOT_LENGTH_INCLUDES_ENDS')
        if k in ('corner','notch'):need(a<L and b<W,'EDGE_SIZE')
        mask=footprint(f)
        if k not in ('corner','notch'):
            need(ext.contains(mask) and ext.boundary.distance(mask)>.02,'FEATURE_OUTSIDE_STOCK')
        for other in previous:need(mask.distance(other)>.02,'DUPLICATE_OR_INTERSECTING_FEATURES')
        previous.append(mask)
    return dict(revision='1.6.1',origin='front stock lower left',unit=unit,stock_mm=list(stock),
        profile=profile,projection=projection,features=features,evidence=evidence,
        request_sha256=hashlib.sha256(text.encode('utf8')).hexdigest(),approved=False)
