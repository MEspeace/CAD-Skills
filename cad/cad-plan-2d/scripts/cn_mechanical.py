"""CN-M drafting decisions. No network or external library required."""
import json,math,re
from datetime import date
from fractions import Fraction
from pathlib import Path

REF = Path(__file__).resolve().parents[1] / 'references'
EXTRA = json.loads((REF/'cn-catalog.json').read_text('utf8'))
LINE_GROUPS = [(2,1),(1.4,.7),(1,.5),(.7,.35),(.5,.25)]
SIZES = {'A0':[1189,841],'A1':[841,594],'A2':[594,420],'A3':[420,297],'A4':[297,210]}
OPTIONS = {'kind','positions','sections','details','breaks','fits','datums','gdt','bom','balloons','revision',
           'drawing_number','name','sheets','sheet_index','frame','role_map','dimension_refs','adjacent',
           'parts','basis_date','threads','gears','patterns','features','confirmed_projection','chain','leaders_mm'}
def valid_text(x):
    return isinstance(x,str) and x.strip().casefold() not in ('','?','待核','待定','unknown','tbd')
def number(x):
    return type(x) in (int,float) and abs(x)<1.e10 and math.isfinite(x)
def point(x):
    return isinstance(x,list) and len(x)==2 and all(number(i) for i in x)
def ratio(value):
    if not isinstance(value,str) or not re.fullmatch(r'[1-9]\d{0,5}(?:\.\d{1,4})?:[1-9]\d{0,5}(?:\.\d{1,4})?',value):
        return None
    a,b=map(Fraction,value.split(':'))
    return a/b
def series(value):
    factor=ratio(value)
    if not factor:return 'invalid'
    if factor==1:return 'full'
    mag=factor if factor>1 else 1/factor
    while mag>=10:mag/=10
    if mag in (1,2,5):return 'preferred'
    if mag in ([Fraction('2.5'),4] if factor>1 else [Fraction('1.5'),Fraction('2.5'),3,4,6]):return 'alternative'
    return 'special'
def drafting(p):
    sheet=p.get('sheet');sheet=sheet if isinstance(sheet,str) else ''
    wide=sheet in ('A0','A1')
    side=5 if sheet in ('A3','A4') else 10
    margin=[25,side,side,side] if p.get('binding')=='left' else [20 if wide else 10]*4
    g=p.get('weights_mm')
    group=next((v for v in LINE_GROUPS if list(v)==g),None)
    if group is None:
        if g is not None:raise ValueError('CN_LINE_GROUP')
        group=(.5,.25)
    big,d=group
    return dict(line_mm=[big,d],sheet_mm=SIZES.get(sheet),margins_mm=margin,latin_mm=5 if wide else 3.5,
        han_mm=7 if wide else 5,short_axis_below_mm=round(54.5*d,6),
        paper_series=series(p.get('scale')),styles={
        'outline':[7,big,'Continuous'],'fine':[3,d,'Continuous'],'hidden':[2,d,'CN_HIDDEN'],
        'center':[1,d,'CN_CENTER'],'short_axis':[3,d,'Continuous'],'phantom':[6,d,'CN_PHANTOM'],
        'dim':[3,d,'Continuous'],'text':[7,d,'Continuous'],'hatch':[3,d,'Continuous'],
        'frame':[7,big,'Continuous'],'cut':[1,d,'CN_CENTER']})
def patterns(d):
    return {key:[x*d for x in seq] for key,seq in {
        'CN_CENTER':[30.5,24,-3,.5,-3], 'CN_HIDDEN':[15,12,-3],
        'CN_PHANTOM':[34,24,-3,.5,-3,.5,-3]}.items()}
def profile_options(p):
    c=p.get('cn',{})
    if not isinstance(c,dict):raise ValueError('CN_OPTIONS_OBJECT')
    return c
def objects(c,k):
    rows=c.get(k,[])
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
        raise ValueError('CN_LIST:'+k)
    return rows
def identifiers(seq):
    return isinstance(seq,list) and all(valid_text(x) for x in seq)
def rule_check(p,declared,core,errors,todo):
    c=profile_options(p)
    def err(message):errors.append(message)
    def ask(message):todo.append(message)
    def require(obj,k,where):
        if not valid_text(obj.get(k)):ask(where+':'+k)
    if set(c)-OPTIONS:err('CN_UNKNOWN_FIELD:'+','.join(sorted(set(c)-OPTIONS)))
    name=c.get('kind','study')
    if name not in ('part','assembly','study'):err('CN_KIND')
    if not isinstance(p.get('sheet'),str) or p.get('sheet') not in SIZES:ask('SHEET')
    if p.get('binding') not in ['left','none']:ask('BINDING')
    if 'weights_mm' not in p:ask('CN_LINE_GROUP_DEFAULT')
    scheme=drafting(p)
    if 'margins_mm' not in p:ask('CHECK_FRAME')
    elif scheme['sheet_mm'] and p.get('binding') in ['left','none'] and p['margins_mm']!=scheme['margins_mm']:err('FRAME')
    if scheme['paper_series']=='special':ask('CN_SCALE_BASIS')
    if p.get('output_unit',p.get('unit'))!='mm':ask('CN_UNIT_NOTE')
    if p.get('decimal_mark','.')!='.':ask('CN_DECIMAL')
    if p.get('projection')=='third' and not c.get('confirmed_projection') is True:ask('CN_VERIFY_THIRD_ANGLE')
    if name!='study' and not c.get('frame'):ask('CN_CONFIRM_TITLE_IN_TEMPLATE')
    if name!='study' or c.get('frame'):
        for k in ('drawing_number','name','revision'):require(c,k,'CN_TITLE')
    if 'sheets' in c or 'sheet_index' in c:
        n,i=c.get('sheets'),c.get('sheet_index')
        if type(n)!=int or type(i)!=int or not 1<=i<=n:err('CN_SHEET_INDEX')
    for key in ('name','revision','drawing_number'):
        if key in c and not isinstance(c[key],str):err('CN_TITLE_FIELD:'+key)
    if 'frame' in c:
        f=c['frame']
        if not isinstance(f,dict) or set(f)-{'origin','orientation'} or not point(f.get('origin')) or f.get('orientation') not in ('portrait','landscape'):err('CN_FRAME_LAYOUT')
        if not scheme['sheet_mm'] or p.get('binding') not in ('left','none'):err('CN_FRAME_BASIS')
    requested={'14665','4457.4','4458.4','14689','14690','14691'}
    if name!='study' or c.get('frame'):requested.add('10609.1')
    if p.get('view_scope','multi')!='single' or c.get('details'):requested.add('4458.1')
    if c.get('sections'):requested.update(['4458.6','4457.5'])
    if c.get('fits'):requested.add('4458.5')
    if c.get('threads'):requested.add('4459.1')
    if c.get('gears'):requested.add('4459.2')
    if c.get('gdt'):requested.add('1182')
    if name=='assembly' or c.get('bom'):requested.update(['4458.2','10609.2'])
    features=c.get('features',[])
    if not identifiers(features):raise ValueError('CN_FEATURES')
    for feat in features:
        val={'bearing':'4459.7','weld':'324','spline':'4459.3','spring':'4459.4','seal':'4459.8','profile':'17852','isometric':'4458.3','center_hole':'4459.5'}.get(feat)
        if val:requested.add(val)
        else:ask('CN_SPECIAL_BASIS:'+feat)
    active=[ref for ref in core+list(EXTRA) if ref.startswith('GB/T ') and ref.split()[1].split('-')[0] in requested and EXTRA.get(ref,{}).get('registry_status')!='废止']
    for k in active:
        if k not in declared:ask('CHECK_SOURCE:'+k)
    frozen=c.get('basis_date')
    if frozen is not None:date.fromisoformat(str(frozen))
    asof=date.today().isoformat()
    for s in declared:
        if s not in core and s not in EXTRA:ask('VERIFY_EDITION:'+s)
        a=EXTRA.get(s,{})
        if a.get('registry_status')=='废止':
            msg='CN_WITHDRAWN:'+s+' -> '+a['replaced_by']
            (ask if frozen else err)(msg)
        if s=='GB/T 5185-2026' and asof<'2027-04-01':ask('CN_FUTURE_EDITION:'+s)
        if a.get('transition'):
            msg='CN_CHANGE:'+s+' -> '+a['successor']+' @'+a['transition']
            (err if asof>=a['transition'] and not frozen else ask)(msg)
    if frozen:ask('CN_FROZEN_BASIS:'+str(frozen))
    coords=c.get('positions',{})
    if coords and p.get('view_scope')=='single':err('CN_SINGLE_VIEW_CONFLICT')
    if not isinstance(coords,dict):raise ValueError('CN_VIEW_POSITIONS')
    for which,place in coords.items():
        expected={'left':'right','right':'left','top':'below','bottom':'above'}
        if which not in expected or place not in expected.values():err('CN_VIEW_KEY:'+which);continue
        if p.get('projection') not in ('first','third'):ask('CONFIRM_PROJECTION');continue
        pos=expected[which]
        if p['projection']=='third':pos={'right':'left','left':'right','below':'above','above':'below'}[pos]
        if place!=pos:err('CN_VIEW_POSITION:'+which)
    ids=set()
    for key in ('sections','details','breaks'):
        for i,v in enumerate(objects(c,key)):
            label=v.get('id');w=key+'['+str(i)+']'
            if not valid_text(label):ask('CN_VIEW_ID:'+w)
            elif label in ids:err('CN_VIEW_DUP:'+label)
            else:ids.add(label)
            require(v,'parent','CN_PARENT:'+w)
            if valid_text(label) and label==v.get('parent'):err('CN_SELF_VIEW:'+w)
            if key=='details':
                if ratio(v.get('scale')) is None:err('CN_DETAIL_SCALE:'+w)
                if not point(v.get('center')) or not number(v.get('radius')) or v['radius']<=0:ask('CN_DETAIL_CROP:'+w)
                continue
            if key=='breaks':
                d=v.get('full_mm')
                if d is None:ask('CN_BREAK_TRUE_LENGTH:'+w)
                elif not number(d) or d<=0:err('CN_BREAK_LENGTH:'+w)
                if 'dimension_mm' in v:
                    if not number(v['dimension_mm']) or (number(d) and abs(d-v['dimension_mm'])>1e-7):err('CN_BREAK_DIMENSION:'+w)
                else:ask('CN_BREAK_DIMENSION_MISSING:'+w)
                continue
            kind=v.get('kind')
            if kind not in ('full','half','local','offset','aligned','removed','revolved'):err('CN_SECTION_KIND:'+w)
            if v.get('hatch_void') is True:err('CN_HATCH_VOID:'+w)
            if kind=='offset' and v.get('show_transition') is True:err('CN_FALSE_FOLD:'+w)
            if kind=='half' and v.get('separator')!='center':ask('CN_HALF_SEPARATOR:'+w)
            if kind=='local' and v.get('separator') not in ('wave','zigzag','axis'):ask('CN_LOCAL_EDGE:'+w)
            if kind in ('aligned','offset'):
                require(v,'direction','CN_ARROW:'+w)
                path=v.get('path')
                if not path:ask('CN_CUT_PATH:'+w);continue
                if not isinstance(path,list) or not all(point(q) for q in path) or len(path)<3:
                    err('CN_CUT_PATH:'+w);continue
                vec=[(y[0]-x[0],y[1]-x[1]) for x,y in zip(path,path[1:])]
                if any(math.hypot(*u)<1e-8 for u in vec):err('CN_ZERO_CUT:'+w);continue
                def parallel(a,b):return abs(a[0]*b[1]-a[1]*b[0])<=1e-7*math.hypot(*a)*math.hypot(*b)
                if kind=='offset':
                    if len(vec)<3 or len(vec)%2==0 or any(parallel(vec[0],q)!=(j%2==0) for j,q in enumerate(vec)):err('CN_OFFSET_PATH:'+w)
                elif any(parallel(x,y) for x,y in zip(vec,vec[1:])):err('CN_ALIGNED_PATH:'+w)
                if kind=='aligned' and v.get('method') not in ('rotate','unfold'):ask('CN_ALIGNED_METHOD:'+w)
    for i,x in enumerate(objects(c,'fits')):
        tag='fits['+str(i)+']'
        if not number(x.get('nominal_mm')) or x['nominal_mm']<=0:err('CN_FIT_SIZE:'+tag)
        for field in ('upper_mm','lower_mm'):
            if field in x and not number(x[field]):err('CN_LIMIT:'+tag)
        if ('upper_mm' in x)!=('lower_mm' in x):ask('CN_LIMIT_PAIR:'+tag)
        if number(x.get('upper_mm')) and number(x.get('lower_mm')) and x['upper_mm']<x['lower_mm']:err('CN_LIMIT_ORDER:'+tag)
        if 'hole' in x and not re.fullmatch('[A-Z]{1,2}[0-9]{1,2}',str(x['hole'])):err('CN_HOLE_CODE:'+tag)
        if 'shaft' in x and not re.fullmatch('[a-z]{1,2}[0-9]{1,2}',str(x['shaft'])):err('CN_SHAFT_CODE:'+tag)
        if x.get('pair') and not ('shaft' in x and 'hole' in x):ask('CN_FIT_PAIR:'+tag)
        require(x,'basis','CN_FIT_BASIS:'+tag)
        if not any(a in x for a in ['hole','shaft','upper_mm','lower_mm']):ask('CN_FIT_EMPTY:'+tag)
    datums=c.get('datums',[])
    if not identifiers(datums) or len(set(datums))!=len(datums):raise ValueError('CN_DATUM_IDS')
    for i,x in enumerate(objects(c,'gdt')):
        kind=x.get('kind');refs=x.get('datums',[]);tag='gdt['+str(i)+']'
        require(x,'target','CN_CONTROLLED_FEATURE:'+tag)
        require(x,'basis','CN_GDT_BASIS:'+tag)
        if not number(x.get('value_mm')) or x['value_mm']<0:err('CN_GDT_VALUE:'+tag)
        if not identifiers(refs) or any(t not in datums for t in refs):err('CN_DATUM_REF:'+tag);continue
        if kind in ('flatness','straightness','roundness','cylindricity'):
            if refs:err('CN_FORM_DATUM:'+tag)
        elif kind in ('parallelism','perpendicularity','angularity','runout','total_runout','coaxiality','symmetry'):
            if not refs:ask('CN_DATUM_REQUIRED:'+tag)
        elif kind not in ('position','line_profile','surface_profile'):ask('CN_GDT_KIND:'+tag)
        if x.get('value_mm')==0:ask('CN_ZERO_TOLERANCE:'+tag)
    for i,t in enumerate(objects(c,'threads')):
        w='threads['+str(i)+']'
        require(t,'designation','CN_THREAD:'+w)
        if t.get('blind'):
            a,b=t.get('thread_mm'),t.get('drill_mm')
            if not all(number(v) and v>0 for v in (a,b)):ask('CN_BLIND_DEPTH:'+w)
            elif a>b:err('CN_THREAD_DEPTH:'+w)
    for i,g in enumerate(objects(c,'gears')):
        w='gears['+str(i)+']'
        z,m,ang=g.get('teeth'),g.get('module_mm'),g.get('pressure_deg')
        if type(z)!=int or z<=0 or not number(m) or m<=0:err('CN_GEAR_INPUT:'+w);continue
        if ang is None:ask('CN_PRESSURE_ANGLE:'+w)
        elif not number(ang) or not 0<ang<90:err('CN_PRESSURE_ANGLE:'+w)
        if g.get('type')=='spur' and 'pitch_diameter_mm' in g:
            if not number(g['pitch_diameter_mm']) or abs(g['pitch_diameter_mm']-m*z)>1.e-6:err('CN_SPUR_PITCH:'+w)
        elif g.get('type')!='spur':ask('CN_GEAR_SYSTEM:'+w)
    if name=='assembly' or 'bom' in c or 'balloons' in c:
        bom=objects(c,'bom');tags=c.get('balloons',[])
        if not identifiers(tags):raise ValueError('CN_BALLOONS')
        ids={};parts=set()
        for row in bom:
            no,part,qty=row.get('item'),row.get('part'),row.get('qty')
            if not valid_text(no) or not valid_text(part) or type(qty)!=int or qty<1:err('CN_BOM_ROW');continue
            if no in ids:err('CN_BOM_DUP:'+no)
            if part in parts:ask('CN_DUPLICATE_PART:'+part)
            ids[no]=part;parts.add(part)
        if not bom:ask('CN_MISSING_BOM')
        for k in sorted(set(tags)-set(ids)):err('CN_ORPHAN_BALLOON:'+k)
        for k in sorted(set(ids)-set(tags)):ask('CN_UNLABELLED_ITEM:'+k)
    return dict(profile='CN-M',active_sources=active,layout=scheme,
                scope='declared constraints and drafting defaults only')

def model_paper(p,mm_unit):
    return 1./float(ratio(p['scale']))/mm_unit
def han(txt):
    return bool(re.search(r'[\u3400-\u9fff]',str(txt)))
def plotted_height(style,txt):
    return style['han_mm'] if han(txt) else style['latin_mm']
def default_role(e):
    k=e['type']
    return 'dim' if k in ('linear','diameter') else k if k in ('hatch','text') else 'outline'
def layer(e,p,style,mm_in):
    role=e.get('layer',default_role(e))
    if role=='center' and e['type']=='line':
        span=math.dist(e['p'],e['q'])*mm_in*float(ratio(p['scale']))
        if span<style['short_axis_below_mm']-1.e-9:return 'short_axis'
    return role
def cross(a,b,p):return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
def touches(a,b,c,d):
    for k in (0,1):
        if max(a[k],b[k])<min(c[k],d[k])-1e-9 or max(c[k],d[k])<min(a[k],b[k])-1e-9:return False
    return cross(a,b,c)*cross(a,b,d)<=1e-10 and cross(c,d,a)*cross(c,d,b)<=1e-10
def edges(loop):return zip(loop,loop[1:]+loop[:1])
def inside(q,poly):
    x,y=q
    return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0] for a,b in edges(poly))%2==1
def check_islands(outer,islands):
    if not isinstance(islands,list) or len(islands)>100 or not all(isinstance(x,list) and 3<=len(x)<=1500 and all(point(y) for y in x) for x in islands):return False
    if sum(map(len,islands))+len(outer)>3000:return False
    for j,h in enumerate(islands):
        if not inside(h[0],outer):return False
        for s in [outer]+islands[:j]:
            if any(touches(a,b,c,d) for a,b in edges(h) for c,d in edges(s)):return False
        if any(inside(s[0],h) or inside(h[0],s) for s in islands[:j]):return False
    return True
def job_check(data,res,mm_in):
    """Source-space semantic tests are separate from the CAD serialization check."""
    p=data['project'];c=profile_options(p);s=res['cn']['layout'];styles=s['styles']
    entities=data.get('entities',[]);custom=data.get('layers',{})
    if not isinstance(entities,list) or not isinstance(custom,dict):raise ValueError('CN_JOB')
    errors,review=res['errors'],res['review']
    def bad(msg):errors.append(msg)
    def ask(msg):review.append(msg)
    remap=c.get('role_map',{})
    if not isinstance(remap,dict) or not all(isinstance(v,str) and v in styles and k in custom and k not in styles for k,v in remap.items()):raise ValueError('CN_ROLE_MAP')
    for key,val in custom.items():
        expect=styles.get(remap.get(key,key))
        if expect is None:ask('CN_UNCLASSIFIED_LAYER:'+key);continue
        if not isinstance(val,list) or len(val)!=3 or val[1:]!=expect[1:]:bad('CN_LINE_STYLE:'+key)
        elif val[0]!=expect[0]:ask('CN_COLOR:'+key)
    seen={};dash=[];arcs={};hatches={};measures={};circle_index={};values={}
    scale=float(ratio(p['scale']))
    for e in entities:
        if not isinstance(e,dict) or not valid_text(e.get('id')) or not valid_text(e.get('type')):raise ValueError('CN_ENTITY')
        i=e['id'];k=e['type']
        if i in seen or i.startswith('cnm.'):bad('CN_ENTITY_ID:'+i);continue
        seen[i]=e
        layer_name=e.get('layer',default_role(e))
        if not valid_text(layer_name):raise ValueError('CN_LAYER')
        role=remap.get(layer_name,layer_name)
        if role not in styles and layer_name not in custom:bad('CN_LAYER:'+i)
        if (role in ('dim','text','hatch') or k in ('linear','diameter','hatch','text')) and role!=default_role(e):bad('CN_ENTITY_ROLE:'+i)
        if k=='text' and 'height' in e:
            h=e['height']
            if not number(h) or h<=0:bad('CN_HEIGHT:'+i)
            elif abs(h*mm_in*scale-plotted_height(s,e.get('value','')))>1e-6:ask('CN_TEXT_HEIGHT:'+i)
        if k=='line' and role in ('center','short_axis'):
            if not all(point(e.get(a)) for a in ('p','q')):raise ValueError('CN_AXIS:'+i)
            if layer(e,p,s,mm_in)!=layer_name:dash.append(i)
            if role=='short_axis' and math.dist(e['p'],e['q'])*mm_in*scale>=s['short_axis_below_mm']:ask('CN_LONG_SOLID_AXIS:'+i)
        if k=='hatch':
            if role!='hatch':bad('CN_HATCH_ROLE:'+i)
            if any(key not in e for key in ('points','pitch')) or not number(e['pitch']) or e['pitch']<=0 or not number(e.get('angle',45)):raise ValueError('CN_HATCH:'+i)
            poly=e['points']
            if not isinstance(poly,list) or len(poly)<3 or not all(point(z) for z in poly):raise ValueError('CN_BOUNDARY:'+i)
            holes=e.get('islands',[])
            if not check_islands(poly,holes):bad('CN_ISLAND:'+i)
            if e.get('hatch_void') is True:bad('CN_HATCH_VOID:'+i)
            hatches[i]=(e.get('angle',45)%180,e['pitch']*mm_in*scale)
        if k in ('circle','diameter'):
            if not point(e.get('center')) or not number(e.get('radius')) or e['radius']<=0:raise ValueError('CN_CIRCLE:'+i)
            sig=tuple(e['center'])+(e['radius'],)
            if k=='circle':circle_index.setdefault(sig,[]).append(i)
            else:arcs[i]=sig
        if k in ('linear','diameter'):
            if k=='linear':
                if not all(point(e.get(x)) for x in ('p','q','base')) or not number(e.get('angle',0)):raise ValueError('CN_DIM:'+i)
                ang=math.radians(e.get('angle',0));dx,dy=[u-v for u,v in zip(e['p'],e['q'])]
                val=abs(dx*math.cos(ang)+dy*math.sin(ang))
                sig=('L',tuple(sorted((tuple(e['p']),tuple(e['q'])))),e.get('angle',0)%180)
            else:val=e['radius']*2;sig=('D',arcs[i])
            if sig in measures:ask('CN_REPEAT_DIM:'+measures[sig][0]+'/'+i)
            measures[sig]=(i,val*mm_in);values[i]=val*mm_in
    for i,sig in arcs.items():
        candidates=circle_index.get(sig,[])
        if not candidates:ask('CN_DIAMETER_NO_CIRCLE:'+i)
        elif len(candidates)>1:ask('CN_DIAMETER_AMBIGUOUS:'+i)
    for g in objects(c,'gears'):
        ref=g.get('pitch_entity')
        if ref is None:continue
        ent=seen.get(ref)
        if not ent or ent['type']!='circle' or ent.get('layer')!='center':bad('CN_GEAR_PITCH_LINE')
        elif not number(g.get('pitch_diameter_mm')) or abs(2*ent['radius']*mm_in-g['pitch_diameter_mm'])>1.e-6:bad('CN_GEAR_PITCH_GEOMETRY')
    refs=c.get('dimension_refs',{})
    if not isinstance(refs,dict):raise ValueError('CN_DIMENSION_REFS')
    for i,j in refs.items():
        if i not in arcs or not isinstance(j,str) or j not in circle_index.get(arcs.get(i),[]):bad('CN_DIAMETER_LINK:'+i)
    for v in objects(c,'chain'):
        ids=v.get('segments');total=v.get('total')
        if not identifiers(ids) or len(ids)<2 or len(ids)!=len(set(ids)) or total in ids or not all(t in values for t in ids) or not valid_text(total) or total not in values:
            bad('CN_CHAIN_REF');continue
        if abs(sum(values[k] for k in ids)-values[total])>1e-6:bad('CN_CHAIN_SUM:'+total)
        elif v.get('reference') not in ids+[total]:ask('CN_CLOSED_CHAIN:'+total)
    parts=c.get('parts',{})
    if not isinstance(parts,dict) or any(not valid_text(v) or k not in hatches for k,v in parts.items()):raise ValueError('CN_HATCH_PARTS')
    patterns={}
    for k,v in parts.items():
        if v in patterns and hatches[k]!=patterns[v]:bad('CN_HATCH_PART:'+k)
        patterns[v]=hatches[k]
    adj=c.get('adjacent',[])
    if not isinstance(adj,list):raise ValueError('CN_ADJACENT')
    for pair in adj:
        if not identifiers(pair) or len(pair)!=2 or not all(k in parts for k in pair):raise ValueError('CN_HATCH_PAIR')
        x,y=pair
        if parts[x]==parts[y]:bad('CN_ADJACENT_SAME_PART:'+x)
        elif hatches[x]==hatches[y]:bad('CN_HATCH_ADJACENT:'+x+'/'+y)
    if hatches:
        if 'GB/T 4457.5-2013' not in res['cn']['active_sources']:res['cn']['active_sources'].append('GB/T 4457.5-2013')
        if 'GB/T 4457.5-2013' not in p.get('standards',[]) and 'CHECK_SOURCE:GB/T 4457.5-2013' not in review:ask('CHECK_SOURCE:GB/T 4457.5-2013')
        if len(hatches)>1 and len(parts)!=len(hatches):ask('CN_HATCH_OWNERS')
    prefixes={}
    leaders=c.get('leaders_mm',{})
    if not isinstance(leaders,dict) or any(k not in arcs or not number(v) or v<=0 for k,v in leaders.items()):bad('CN_LEADER')
    for spec in objects(c,'patterns'):
        ids=spec.get('ids');cnt=spec.get('count');ctr=spec.get('center');d=spec.get('diameter_mm');pcd=spec.get('pcd_mm')
        if 'uniform' in spec and type(spec['uniform'])!=bool:bad('CN_UNIFORM_FLAG')
        if not identifiers(ids) or len(set(ids))!=len(ids) or type(cnt)!=int or cnt<2 or not point(ctr) or not all(number(v) and v>0 for v in [pcd,d]):raise ValueError('CN_PATTERN_INPUT')
        if len(ids)!=cnt:bad('CN_HOLE_COUNT');continue
        dim=spec.get('dimension')
        if dim is not None:
            if not valid_text(dim) or dim not in refs or refs.get(dim) not in ids or dim in prefixes:bad('CN_PATTERN_DIMENSION')
            else:prefixes[dim]=str(cnt)+'×<>'
        angles=[]
        for i in ids:
            e=seen.get(i)
            if not e or e['type']!='circle':bad('CN_HOLE_MISSING:'+i);continue
            if abs(2*e['radius']*mm_in-d)>1e-6:bad('CN_HOLE_SIZE:'+i)
            if abs(math.dist(e['center'],ctr)*mm_in*2-pcd)>1e-6:bad('CN_HOLE_PCD:'+i)
            angles.append(math.atan2(e['center'][1]-ctr[1],e['center'][0]-ctr[0]))
        angles.sort()
        if len(angles)==cnt and spec.get('uniform') is True:
            if any(abs(b-a-math.tau/cnt)>1e-6 for a,b in zip(angles,angles[1:]+[angles[0]+math.tau])):bad('CN_HOLE_SPACING')
    for field in ('fits','gdt','threads','bom','balloons','details','breaks'):
        if c.get(field):ask('CN_VERIFY_REPRESENTATION:'+field)
    res['cn'].update(short_axis_ids=dash,dimension_prefixes=prefixes,dimension_count=len(values),hatch_count=len(hatches))
