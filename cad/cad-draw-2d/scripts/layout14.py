"""Paper-space packing, typed single-segment feature control frames and ordered BOM."""
import math,re,itertools
import numpy as np
import shapely as sh
from shapely.ops import nearest_points
from decimal import Decimal
from cad import need

CODES={'position':'j','perpendicularity':'b','parallelism':'f','flatness':'c','straightness':'u',
       'angularity':'a','cylindricity':'g','roundness':'e','line_profile':'k','surface_profile':'d',
       'runout':'h','total_runout':'t','coaxiality':'r','symmetry':'i'}
def symbol(c):return '{\\Fgdt;'+c+'}'
def encode(x,datums):
    k=x['kind'];a=x.get('datums',[]);m=x.get('modifier','');dia=x.get('diameter',False)
    need(set(x)<={'kind','target','point_mm','value_mm','datums','basis','diameter','modifier'},'unsupported frame field')
    need(k in CODES and type(dia)==bool and m in ('','M','L'),'frame syntax')
    need(type(x['value_mm']) in (int,float) and 0<x['value_mm']<1e5,'frame value')
    need(isinstance(a,list) and len(a)<=3 and len(set(a))==len(a) and all(q in datums and re.fullmatch('[A-Z]',q) for q in a),'datum reference')
    need(k not in ('flatness','straightness','roundness','cylindricity') or not a,'form with datum')
    need(a or k in ('flatness','straightness','roundness','cylindricity','position','line_profile','surface_profile'),'datum required')
    need(not (dia or m) or k in ('position','perpendicularity','parallelism','straightness','angularity','coaxiality'),'unsupported zone or modifier')
    need(all(isinstance(x.get(f),str) and x[f].strip() for f in ('target','basis')),'missing GDT basis/target')
    value=format(Decimal(str(x['value_mm'])),'f')
    need(len(value)<=9,'frame precision')
    field=(symbol('n') if dia else '')+value+(symbol(m.lower()) if m else '')
    return '%%v'.join([symbol(CODES[k]),field]+a),22+len(value)*3.6+6*bool(dia)+6*bool(m)+7*len(a)
def literal(s):
    need(isinstance(s,str) and (not s or s.isprintable()) and not any(q in s for q in ('\\','{','}','%<','%%','<>')),'unsafe literal')
    return s
def table(spec,review):
    if 'bom' not in spec:return [],[]
    rows=spec['bom'];seen=set()
    need(spec.get('bom_basis') and 0<len(rows)<=20,'one page requires 1..20 rows and a source')
    hierarchical=spec.get('_levels',any('level' in r or 'description' in r for r in rows))
    configured=spec.get('_configs',any('configuration' in r for r in rows))
    columns=['NO','LV','PART'] if hierarchical else ['ITEM','PART']
    if configured:columns.append('CONFIG')
    if hierarchical:columns.append('DESCRIPTION')
    columns.append('QTY')
    widths=([15,13,116,94,15] if hierarchical else [19,115,21])
    if configured:widths=[15,13,86,43,81,15] if hierarchical else [19,82,53,21]
    out=[[literal(spec.get('caption','PARTS LIST'))],columns]
    for r in rows:
        item=literal(r['item']);part=literal(r['part']);q=r['qty']
        need(item and item==item.strip() and item not in seen and type(q)==int and q>=1,'duplicate item / invalid quantity')
        seen.add(item)
        if not part.strip():review.append('NO_PART_CODE:'+item)
        if hierarchical:
            need(type(r.get('level'))==int and r['level']>=1,'missing level')
        line=[item,str(r['level']),part] if hierarchical else [item,part]
        if configured:line.append(literal(r.get('configuration','')))
        if hierarchical:line.append(literal(r.get('description','')))
        out.append(line+[str(q)])
    # Borrow unused width, never truncate a configuration or lose the part/config boundary.
    mins=[max(sum(3.6 if ord(c)>255 else 2.5 for c in value)+2 for value in col)
          for col in zip(*out[1:])]
    need(sum(mins)<=sum(widths),'cell overflow, split template')
    spare=sum(widths)-sum(mins)
    flex=[max(0,w-m) for w,m in zip(widths,mins)]
    if any(m>w for m,w in zip(mins,widths)):
        widths=[m+spare*f/sum(flex) for m,f in zip(mins,flex)]
    links=spec.get('balloons',{})
    need(set(links)<=seen,'unknown balloon')
    if seen-set(links):review.append('UNLINKED_ITEMS:'+','.join(sorted(seen-set(links))))
    if hierarchical:review.append('HIERARCHY_PER_PARENT_DO_NOT_SUM')
    return out,widths
def best(anchor,candidates,obstacles,clearance=2,area=None,ink=None,extensions=()):
    a=sh.Point(anchor);valid=[];tested=0
    for i,(x,y,w,h) in enumerate(candidates):
        tested+=1
        box=sh.box(x-w/2,y-h/2,x+w/2,y+h/2)
        if area is not None and not area.covers(box):continue
        edge=nearest_points(a,box)[1]
        if ink is not None:
            if w>h:
                if abs(a.x-x)<w/2+2:continue
                edge=sh.Point(x+math.copysign(w/2,a.x-x),y)
            else:
                vec=np.array(anchor)-[x,y]
                if np.linalg.norm(vec)<=w/2:continue
                edge=sh.Point([x,y]+vec*(w/2)/(np.linalg.norm(vec) if w>10 else max(abs(vec))))
        leader=sh.LineString([a,edge])
        if leader.length<2.5 or any(box.distance(o)<clearance or leader.distance(o)<clearance for o in obstacles):continue
        if any(o.distance(box)<clearance for o in extensions):continue
        if ink is not None:
            if sh.intersects(ink,box.buffer(clearance)):continue
            free=leader.difference(a.buffer(.6))
            if sh.intersects(ink,free):continue
        valid.append((leader.length+28*sum(leader.crosses(o) for o in extensions),i,box,leader))
    if not valid:return None
    _,i,box,line=min(valid,key=lambda t:t[:2])
    return box,line,dict(candidates=tested,feasible=len(valid),selected=i+1)
def arrange(labels,obstacles,ink,area,extensions=()):
    # Try radial lanes first, then reorder the most constrained label before giving up.
    solutions=[];orders=[list(range(len(labels)))]
    for run in range(min(len(labels)+1,5)):
        order=orders[-1];occupied=list(obstacles);picked={}
        for j in order:
            name,anchor,w,h=labels[j]
            x,y=anchor
            opts=[(x,y,w,h)]
            for r in (9,16,26,40,60,84,112,142):
                for sign in (1,-1):
                    for dy in (0,10,-10,20,-20,35,-35,54,-54,75,-75):
                        opts.append((x+sign*(w/2+r),y+dy,w,h))
                    for dx in (0,10,-10,25,-25,45,-45):
                        opts.append((x+dx,y+sign*(h/2+r),w,h))
            result=best(anchor,opts,occupied,2.,area,ink,extensions)
            if result is None:
                orders.append([j]+[k for k in order if j!=k]);break
            box,leader,stats=result
            occupied.extend((box,leader));picked[name]=result
        if len(picked)==len(labels):return picked
        if orders[-1]==order:break
    if labels:raise ValueError('REVIEW: no clear lane for '+name+'; no annotation silently dropped')
    return {}
def fit(paths):
    v=np.vstack(paths)
    return v.min(0),v.max(0)
def scale_for(pairs):
    minimum=max(float(np.max(np.ptp(np.vstack(P),axis=0)/np.array(box))) for P,box in pairs)
    for t in (.2,.4,.5,1,2,2.5,3,4,5,6,10,20,25,40,50,100):
        if t>=minimum:return t
    raise ValueError('view too large')
