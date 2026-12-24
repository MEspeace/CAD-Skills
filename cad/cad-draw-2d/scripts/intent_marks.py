"""Read visible evidence on an aligned projection/section/detail study sheet.
No XData, file names, job sidecars or object identifiers are used to find a view.
"""
import itertools,re,math
from collections import defaultdict
import ezdxf,numpy as np,shapely as sh
from display import block_texts
from unlinked import physical
class Hold(ValueError):pass
def need(value,reason):
    if not value:raise Hold(reason)
def vec(p):return np.asarray(list(p)[:2],float)
def single(values,reason):
    need(len(values)==1,reason);return values[0]
def close(a,b,tol=.00001):return float(np.linalg.norm(np.subtract(a,b)))<tol
def dims(doc,scale,allow_diameter=False):
    result=[]
    for e in doc.modelspace().query('DIMENSION'):
        d=e.dxf
        dia=allow_diameter and d.text in ('%%c<>','%%C<>','∅<>','⌀<>','Ø<>')
        need((d.dimtype&7)==0 and (dia or d.text in ('','<>',None)),'OVERRIDE_OR_NONLINEAR_DIMENSION')
        value=float(e.get_measurement());style=e.override()
        need(abs(style.get('dimlfac',1)-1.)<1.e-9,'DIMENSION_UNIT_FACTOR')
        digits=style.get('dimdec',2);values=block_texts(e)
        need(len(values)==1 and 0<=digits<=8,'DIMENSION_DISPLAY_UNVERIFIED')
        text=values[0].strip()
        if dia:
            token=re.match(r'(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8)|[⌀Ø∅]',text)
            need(token,'MISSING_DIAMETER_SYMBOL')
            text=text[token.end():]
        need(re.fullmatch(r'(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)',text),'DIMENSION_TEXT')
        mark=chr(style.get('dimdsep',46))
        need(not any(s in text and s!=mark for s in '.,'),'DECIMAL_SEPARATOR')
        shown=float(text.replace(',','.'))
        need(abs(shown-value)<=.5*10**(-digits)+1.e-7,'STALE_DIMENSION_TEXT')
        axis=round(d.angle/90)%2
        need(abs(math.sin(math.radians(d.angle*2)))<1.e-7,'OBLIQUE_DIMENSIONS')
        a,b=sorted([vec(d.defpoint2)*scale,vec(d.defpoint3)*scale],key=lambda v:v[axis])
        need(abs((b-a)[axis]-value*scale)<.00001,'DIMENSION_CHAIN_UNITS')
        result.append(dict(a=a,b=b,axis=axis,amount=value*scale,handle=d.handle,shown=values[0].strip(),diameter=bool(dia),
                          base=vec(d.defpoint)*scale))
    return result
def dimensions(doc):
    for e in doc.modelspace().query('DIMENSION'):
        layer=doc.layers.get(e.dxf.layer)
        need(not e.dxf.invisible and not layer.is_off() and not layer.is_frozen() and layer.dxf.plot!=0,'HIDDEN_DIMENSION')
    ds=dims(doc,physical(doc))
    pairs=[(a,b,t) for a,b,t in itertools.permutations([x for x in ds if x['axis']==0],3)
           if close(a['b'],b['a']) and close(a['a'],t['a']) and close(b['b'],t['b'])
           and close(a['base'][1],b['base'][1])]
    a,b,total=single(pairs,'NO_UNIQUE_CLOSED_DIMENSION_CHAIN')
    need(close(a['amount']+b['amount'],total['amount']),'CHAIN_SUM_MISMATCH')
    main=[d for d in ds if d is not a and d is not b]
    h=[x for x in main if x['axis']==0];v=[x for x in main if x['axis']==1]
    need(len(h)==len(v)==3,'INCOMPLETE_VIEW_DATUMS')
    regions=[]
    for w in h:
        verified=[]
        for u in v:
            bounds=np.array([[w['a'][0],u['a'][1]],[w['b'][0],u['b'][1]]])
            p=np.array([w['a'],w['b'],u['a'],u['b']])
            if np.all((p>=bounds[0]-1.e-5)&(p<=bounds[1]+1.e-5)):
                verified.append(dict(bounds=bounds,centre=bounds.mean(0),extent=bounds[1]-bounds[0],witness=p,
                                     original=w is total,handles=[w['handle'],u['handle']]))
        regions.append(single(verified,'NONUNIQUE_DIMENSION_ENVELOPE'))
    need(len({r['handles'][1] for r in regions})==3,'SHARED_DIMENSION_ENVELOPE')
    parent=next(x for x in regions if x['original'])
    others=[x for x in regions if not x['original']]
    return parent,others,a['b'],dict(parts_mm=[a['amount'],b['amount']],overall_mm=total['amount'],
        native_readings=[d['shown'] for d in ds],chain_handles=[a['handle'],b['handle'],total['handle']])
def circles_and_cut(doc):
    unit=physical(doc);m=doc.modelspace()
    parent,others,spot,report=dimensions(doc)
    boxes=[parent]+others
    def visible(e):
        l=doc.layers.get(e.dxf.layer)
        return not e.dxf.invisible and not l.is_off() and not l.is_frozen() and l.dxf.plot!=0
    # Blocked titles and rich-text fields require a separate semantic parser.
    for entity in m.query('MTEXT INSERT'):
        if visible(entity) and (entity.dxftype()=='INSERT' or
             re.search(r'DETAIL|SECTION|PLAN|详图|剖面|剖视图|平面图',entity.plain_text(),re.I)):
            raise Hold('UNPARSED_TITLE_OR_BLOCK')
    texts=[(' '.join(e.dxf.text.upper().split()),vec(e.dxf.insert)*unit,e.dxf.height*unit,e.dxf.handle)
           for e in m.query('TEXT') if visible(e)]
    captions=[];cuts=[];levels=[]
    for t,p,h,ident in texts:
        if re.match(r'(?:PLAN|平面图)\s+(?:CUT|剖切)',t):
            height=re.fullmatch(r'(?:PLAN|平面图)\s+(?:CUT|剖切)\s*Z\s*=\s*([+-]?[0-9]+(?:[.,][0-9]+)?)\s*(MM|M|IN)',t)
            need(height,'UNREADABLE_SECTION_ELEVATION')
            levels.append(float(height[1].replace(',','.'))*{'MM':1.,'M':1000.,'IN':25.4}[height[2]])
        a=re.fullmatch(r'(?:DETAIL|详图|局部放大图)\s*([A-Z0-9]+)\s+([0-9]+(?:[.][0-9]+)?)[X×]',t)
        if a:captions.append((a[1],float(a[2]),p,h,ident))
        z=re.fullmatch(r'(?:SECTION|剖面|剖视图)\s*([A-Z0-9]+)\s*[-–]\s*\1',t)
        if z:cuts.append((z[1],p,h,ident))
    name,mag,title,h,caption=single(captions,'DETAIL_TITLE_OR_SCALE_MISSING')
    code,btitle,bh,section_label=single(cuts,'SECTION_CALL_MISSING')
    need(1<mag<=50 and code!=name and min(h,bh)>0,'INDEX_OR_ZOOM')
    def box(r):return sh.box(*r['bounds'][0],*r['bounds'][1])
    rings=[(vec(e.dxf.center)*unit,e.dxf.radius*unit,e.dxf.handle) for e in m.query('CIRCLE') if visible(e)]
    dest,radius,handle=single([r for r in rings if not any(box(a).covers(sh.Point(r[0])) for a in boxes)
                                and np.linalg.norm(title-r[0])<3.3*r[1]],'NO_UNIQUE_DETAIL_BOUNDARY')
    need(all(box(a).distance(sh.Point(dest))>radius for a in boxes),'INTERSECTING_DETAIL_BOUNDARY')
    sources=[r for r in rings if r[2]!=handle]
    need(len(sources)<=1,'AMBIGUOUS_DETAIL_CIRCLES')
    need(box(parent).buffer(.00001).covers(sh.Point(spot)),'INVALID_CHAIN_ANCHOR')
    if sources:
        need(close(sources[0][0],spot) and close(sources[0][1]*mag,radius),'RIM_AND_DIMENSION_CONFLICT')
    source_radius=radius/mag
    a_label=single([(p,hh,ident) for t,p,hh,ident in texts if t==name],'MISSING_OR_REPEATED_INDEX')
    segments=[(vec(e.dxf.start)*unit,vec(e.dxf.end)*unit,e.dxf.handle) for e in m.query('LINE') if visible(e)]
    leaders=[]
    for p,q,ident in segments:
        for point,tip in [(p,q),(q,p)]:
            if np.linalg.norm(a_label[0]-tip)<1.1*a_label[1] and close(np.linalg.norm(point-spot),source_radius):
                if np.linalg.norm(tip-spot)>source_radius and abs(np.linalg.det(np.array([point-spot,tip-spot])))<.00001*max(1.,source_radius):
                    leaders.append(ident)
    line=single(leaders,'INDEX_LEADER_OR_SCALE_CONFLICT')
    # Closed triangular arrows are read geometrically. Two labels must agree.
    tags=[p for t,p,_,_ in texts if t==code];need(len(tags)==2,'SECTION_LETTERS')
    tips=[]
    for e in m.query('LWPOLYLINE'):
        if not (visible(e) and e.closed and len(e)==3 and not e.has_arc):continue
        tri=np.array(e.get_points('xy'))*unit
        for j,tip in enumerate(tri):
            u,v=np.delete(tri,j,axis=0)
            if not close(u[1],v[1]) or not close((u[0]+v[0])/2,tip[0]):continue
            height=abs(tip[1]-u[1])
            if height>0 and .08<abs(u[0]-v[0])/height<1.2 and min(np.linalg.norm(t-tip) for t in tags)<4.2*height:
                tips.append((tip,int(np.sign(tip[1]-u[1])),e.dxf.handle))
    need(len(tips)==2,'INCOMPLETE_SECTION_ARROWS')
    left,right=sorted(tips,key=lambda t:t[0][0]);a,b=left[0],right[0]
    need(left[1]==right[1] and close(a[1],b[1]),'SECTION_DIRECTION_CONFLICT')
    bounds=parent['bounds']
    need(a[0]<bounds[0,0] and b[0]>bounds[1,0] and bounds[0,1]<a[1]<bounds[1,1],'CUT_OUTSIDE_PARENT')
    need(any((close(p,a) and close(q,b)) or (close(p,b) and close(q,a)) for p,q,_ in segments),'MISSING_CUT_LINE')
    other,sec=sorted(others,key=lambda r:-np.linalg.norm(btitle-r['centre']))
    need(np.linalg.norm(btitle-sec['centre'])<np.linalg.norm(btitle-other['centre'])*.8,'SECTION_CAPTION_AMBIGUOUS')
    need(len(levels)<=1,'CONFLICTING_PLAN_LEVELS')
    report['level_mm']=levels[0] if levels else None
    report.update(index=name,caption_handle=caption,source_ring=bool(sources),leader=line,
        centre_mm=spot.tolist(),target_mm=dest.tolist(),radius_mm=radius,zoom=mag,cut=code,
        cut_ends_mm=[a.tolist(),b.tolist()],direction=left[1],arrows=[left[2],right[2]],section_label=section_label)
    return [parent,other,sec],report
