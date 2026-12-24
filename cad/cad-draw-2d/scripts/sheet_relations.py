"""Single-sheet evidence: congruent handed items and dimensioned mating patterns.
No file lookup, model, peer or reference key is accepted by this module.
"""
import math,re
from collections import defaultdict,Counter
import numpy as np
import shapely as sh
from intent_marks import need,single,vec,dims
from unlinked import physical,plain
from repair_views import lines

def xy(v):
    return np.asarray(v,dtype=float)
def canonical(points):
    a=tuple(map(tuple,np.round(points,5)))
    return min(a,a[::-1])
def path(p):
    return dict(kind='path',p=np.round(p,9).tolist())
def hole(p,r):
    return dict(kind='hole',p=np.round(p,9).tolist(),r=float(r))
def token(g):
    if g['kind']=='hole':
        return ('hole',*np.round([*g['p'],g['r']],5))
    return ('path',canonical(xy(g['p'])))
def geometric(e,factor):
    d=e.dxf;t=e.dxftype()
    need(plain(e) and (not d.hasattr('extrusion') or d.extrusion.isclose((0,0,1))),'OBJECT_PROPERTIES')
    if t=='CIRCLE':
        need(abs(d.center.z)<1e-8 and d.radius>0,'BAD_CIRCLE')
        return hole(vec(d.center)*factor,d.radius*factor)
    if t=='LINE':
        need(abs(d.start.z)+abs(d.end.z)<1e-8,'NONPLANAR')
        p=np.array([vec(d.start),vec(d.end)])*factor
    else:
        need(t=='LWPOLYLINE' and not e.closed and not e.has_arc and not e.has_width and
             abs(d.elevation)<1e-8,'UNSUPPORTED_PATH')
        p=np.array(e.get_points('xy'))*factor
    need(len(p)>=2 and np.isfinite(p).all() and sh.LineString(p).length>1e-6,'BAD_PATH')
    return path(p)
def visible(doc,e):
    d=e.dxf;l=doc.layers.get(d.layer)
    return not (d.invisible or l.is_off() or l.is_frozen() or l.dxf.plot==0)
def labels(doc):
    # Only the documented English symbols are interpreted. No code or commands.
    marked=[]
    for e in doc.modelspace():
        need(e.dxftype() not in ('INSERT','MTEXT','MULTILEADER','LEADER','VIEWPORT'),'UNRESOLVED_INSTANCE_OR_ANNOTATION')
        if e.dxftype() in ('TEXT','DIMENSION') or e.dxf.layer in ('SEAT','INDEX'):
            need(visible(doc,e),'HIDDEN_EVIDENCE')
        if e.dxftype()=='TEXT':
            need(abs(e.dxf.rotation)<1e-6 and e.dxf.halign==e.dxf.valign==0,'TEXT_ANCHOR')
            marked.append((' '.join(e.dxf.text.upper().split()),e))
    def match(expr):
        return single([(r,e) for s,e in marked if (r:=re.fullmatch(expr,s))],'MISSING_OR_CONFLICTING_NOTE '+expr[:30])
    return match,marked

def family(doc):
    f=physical(doc);match,marked=labels(doc)
    unit=match(r'A[0-4] [1-9]\d*:[1-9]\d* (MM|IN)')[0][1]
    need((unit=='IN')==(f==25.4),'UNIT_NOTE_CONFLICT')
    header=match(r'(?:\d+ / )?3X (PART|UNIT) ([A-Z]\d+) / IDENTICAL EXCEPT HAND')[0]
    mech=header[1]=='PART';name=header[2]
    ds=dims(doc,f)
    need(len(ds)==7,'DIMENSION_SCOPE')
    occupied=set();views=[]
    for v in [t for t in ds if t['axis']==1]:
        w=single([t for t in ds if t['axis']==0 and np.linalg.norm(t['a']-v['a'])<1e-5],'MISSING_COMMON_DATUM')
        need(w['handle'] not in occupied and abs(w['b'][1]-w['a'][1])+abs(v['b'][0]-v['a'][0])<1e-5,'DATUM_OFF_AXIS')
        occupied.update([v['handle'],w['handle']])
        size=np.array([w['amount'],v['amount']])
        need(size.min()>.1,'BAD_DATUM_SIZE')
        centre=w['a']+size*.5
        views.append((centre,size))
    views.sort(key=lambda a:a[0][0])
    need(len(views)==3,'EXPECTED_THREE_INSTANCES')
    for j,(c,s) in enumerate(views):
        need(np.max(abs(s-views[0][1]))<1.e-5,'UNEQUAL_EXTENTS')
        if j:need(c[0]-views[j-1][0][0]>s[0],'OVERLAPPING_EXTENTS')
    refs=[t for t in ds if t['handle'] not in occupied]
    d=single(refs,'INTERFACE_DIMENSION_REQUIRED')
    hands=[]
    for i,(c,s) in enumerate(views):
        tag,e=match(name+'-'+str(i+1)+r' (LH|RH|180)')
        x,y=vec(e.dxf.insert)*f
        need(min(range(3),key=lambda j:abs(x-views[j][0][0]))==i and y>c[1]+s[1]/2,'HAND_LABEL_LOCATION')
        hands.append(tag[1])
    need(hands[0]=='LH' and len([1 for t,_ in marked if t.startswith(name+'-')])==3,'INVALID_HANDS')
    for t,_ in marked:
        need(not re.search(r'\b(?:NTS|NOT TO SCALE|UNLESS|OMIT|AS\s+SHOWN|NOT\s+TYP|EXCLUDE|REVERSE|MODIFIED|OVERRIDE|EXCEPTION)\b',t),'LOCAL_EXCEPTION')
    return views,hands,d,mech,match

def interfaces(doc,mech,match,dim):
    f=physical(doc)
    n=r'([0-9]+(?:[.,][0-9]+)?)'
    a,b=('F1','G1') if mech else ('W1','S1')
    first,t1=match(a+r' (\d+)X D'+n+(r' THRU EQ SP PCD ' if mech else r' SLEEVES PITCH ')+n)
    second,t2=match(b+r' (\d+)X D'+n+' MATCH '+a+' CENTRES')
    match(r'HORIZONTAL DATUM / '+('START AT 0 DEG' if mech else 'CENTRED ROW'))
    def value(v):return float(v.replace(',','.'))*f
    count=int(first[1]);pitch=value(first[3])
    radii=[value(x[2])/2 for x in (first,second)]
    need(3<=count<=128 and count==int(second[1]) and min(radii)>0 and pitch>0,'PATTERN_QUANTITY')
    need(not mech or count%2==0,'ODD_DIAMETRAL_PATTERN')
    items=[e for e in doc.modelspace() if e.dxf.layer=='SEAT']
    need(len(items)==2,'INTERFACE_BOUNDS')
    seats=[]
    for e in items:
        need(plain(e) and (not e.dxf.hasattr('extrusion') or e.dxf.extrusion.isclose((0,0,1))),'INTERFACE_PLANE')
        if mech:
            need(e.dxftype()=='CIRCLE' and abs(e.dxf.center.z)<1.e-8,'FLANGE_REQUIRED')
            c=vec(e.dxf.center)*f;half=np.ones(2)*e.dxf.radius*f
        else:
            need(e.dxftype()=='LWPOLYLINE' and e.closed and not e.has_arc and not e.has_width and abs(e.dxf.elevation)<1.e-8,'RECTANGULAR_PANEL_REQUIRED')
            p=xy(e.get_points('xy'))*f
            need(len(p)==4 and sh.Polygon(p).is_valid and sh.Polygon(p).equals(sh.box(*p.min(0),*p.max(0))),'INVALID_PANEL')
            c=(p.min(0)+p.max(0))/2;half=np.ptp(p,axis=0)/2
        seats.append((c,half))
    seats.sort(key=lambda t:t[0][0])
    (c,h),(other,q)=seats
    need(abs(c[1]-other[1])<1e-5 and other[0]-c[0]>h[0]+q[0],'AMBIGUOUS_SEATS')
    for i,t in enumerate((t1,t2)):
        p=vec(t.dxf.insert)*f
        need(p[1]>seats[i][0][1]+seats[i][1][1] and
             abs(p[0]-seats[i][0][0])<abs(p[0]-seats[1-i][0][0]),'MATING_NOTE_POSITION')
    span=pitch if mech else (count-1)*pitch
    need(dim['axis']==0 and abs(dim['amount']-span)<1.e-5 and
         np.linalg.norm(dim['a']-c+[span/2,0])<1e-5 and np.linalg.norm(dim['b']-c-[span/2,0])<1e-5,'PATTERN_DIMENSION_CONFLICT')
    # Use the full precision of the verified native dimension, once.
    pitch=dim['amount'] if mech else dim['amount']/(count-1)
    need((pitch*math.sin(math.pi/count) if mech else pitch)>max(radii)*2,'PATTERN_OVERLAP')
    groups=[]
    for j,(origin,size) in enumerate(seats):
        row=[]
        for i in range(count):
            a0=math.tau*i/count
            delta=xy([math.cos(a0),math.sin(a0)])*(pitch/2) if mech else xy([(i-(count-1)/2)*pitch,0])
            need(np.all(abs(delta)+radii[j]<size),'PATTERN_OUTSIDE_SEAT')
            row.append(hole(origin+delta,radii[j]))
        groups.append(row)
    return seats,groups,dict(kind='bolt-circle' if mech else 'coordinated sleeves',qty=count,
                            diameter_mm=[v*2 for v in radii],spacing_mm=pitch,datum=dim['handle'])

def lens(doc,views,match):
    f=physical(doc)
    labels=[e for e in doc.modelspace() if e.dxf.layer=='INDEX']
    need(len(labels)==3,'MISSING_DETAIL_INDEX')
    ident=single([e for e in labels if e.dxftype()=='TEXT'],'INDEX_LETTER')
    need(re.fullmatch('[A-Z]',ident.dxf.text),'INDEX_LETTER')
    text,t=match(r'(?:\d+ / )?DETAIL '+ident.dxf.text+r' (\d+)X')
    z=int(text[1]);need(1<z<=20,'DETAIL_SCALE')
    circles=sorted((e for e in labels if e.dxftype()=='CIRCLE'),key=lambda e:e.dxf.radius)
    need(len(circles)==2,'INDEX_CIRCLES')
    source,target=[geometric(e,f) for e in circles]
    a=xy(source['p']);b=xy(target['p']);r=source['r']
    need(abs(z*r-target['r'])<1e-5 and r>0,'DETAIL_SCALE_CONFLICT')
    need(np.linalg.norm(vec(ident.dxf.insert)*f-a)<=r+ident.dxf.height*f*2 and
         np.linalg.norm(vec(t.dxf.insert)*f-b)<3*z*r,'DETAIL_LABEL_POSITION')
    need(np.all(abs(a-views[0][0])<=views[0][1]*.5+1e-6),'INDEX_PARENT')
    need(all(np.linalg.norm(np.maximum(abs(b-c)-s*.5,0))>r*z for c,s in views),'DETAIL_OVERLAP')
    return a,b,r,z

class PathIndex:
    """Bucket for speed, then compare every vertex to avoid rounding-boundary votes."""
    def __init__(self):
        self.bins=defaultdict(list)
    def key(self,points):
        p=xy(points)
        cell=math.floor((p[0,0]+p[-1,0])*.5/.001)
        values=[]
        for n in (cell-1,cell,cell+1):
            for g,k in self.bins.get((len(p),n),()):
                if min(np.max(abs(p-g)),np.max(abs(p-g[::-1])))<1.e-6:values.append(k)
        if values:return single(values,'AMBIGUOUS_PATH')
        k=canonical(p)
        need(not any(v==k for g,v in self.bins[(len(p),cell)]),'NEAR_COINCIDENCE')
        self.bins[(len(p),cell)].append((p,k))
        return k

def displaced(groups,fixed,signs,extent):
    """Recognize a repeated translation of unrelated verified shapes.
    Require the signed sheet-space shift across multiple hands. A single
    unpaired line or a regular parallel array is never enough.
    """
    byshape=defaultdict(list);candidates=defaultdict(list)
    def form(q):
        return canonical(q-q.mean(0))
    for k in fixed:
        row=groups[k]
        for i,seq in row.items():
            h,_,q=seq[0]
            byshape[i,form(q)].append((h,k,q))
    for k,row in groups.items():
        if len(row)!=1:continue
        i,seq=next(iter(row.items()))
        if len(seq)!=1:continue
        h,g,q=seq[0]
        found=[]
        for mate,key,ref in byshape[i,form(q)]:
            vec=(q.mean(0)-ref.mean(0))*signs[i]
            if np.linalg.norm(vec)>.025*min(extent) or np.min(abs(vec))<1.e-4:continue
            if min(np.max(abs(q-ref-vec*signs[i])),np.max(abs(q-ref[::-1]-vec*signs[i])))>1.e-6:continue
            found.append((tuple(np.round(vec,5)),mate))
        if len(found)==1:
            v,mate=found[0]
            candidates[v].append((k,i,h,mate,form(q)))
    accepted={}
    for v,items in candidates.items():
        if len({x[4] for x in items})<4 or len({x[1] for x in items})<2:continue
        if tuple(-x for x in v) in candidates:continue
        for k,i,h,mate,_ in items:accepted[k]=(mate,v)
    return accepted

def bridge(groups,anchors=None):
    """Require an unbranched chain between two distinct multiview endpoints."""
    fixed=anchors if anchors is not None else {k for k,row in groups.items() if len(row)>=2}
    ends={p for k in fixed for p in (k[0],k[-1])}
    connections=defaultdict(set)
    for k,row in groups.items():
        if k not in fixed and len(next(iter(row.values())))==1 and k[0]!=k[-1]:
            for p in [k[0],k[-1]]:connections[p].add(k)
    result=set();seen=set()
    for pt,edges in connections.items():
        if pt not in ends or len(edges)!=1:continue
        start=pt;chain=[];support=set()
        while True:
            possible=connections[pt]-set(chain)
            if len(possible)!=1:break
            k=next(iter(possible))
            if k in seen:break
            seen.add(k);chain.append(k);support.update(groups[k])
            pt=k[-1] if k[0]==pt else k[0]
            if pt in ends:
                if pt!=start and len(connections[pt])==1 and len(support)==1:
                    result.update(chain)
                break
            if len(connections[pt])!=2 or len(chain)>64:break
    return fixed,result

def junctions(groups,fixed,chain):
    """Two exact T joints on separate agreed paths justify a connecting member."""
    paths=[sh.LineString(k) for k in fixed]
    tree=sh.STRtree(paths)
    result=set()
    for k,row in groups.items():
        if k in fixed or len(row)>1 or k in chain or len(next(iter(row.values())))!=1:continue
        # For open members require both ends. For closed paths require
        # at least three separate supported vertices on two different paths.
        closed=k[0]==k[-1]
        if closed and len(k)>18:continue
        pts=set(k[:-1] if closed else [k[0],k[-1]])
        hit=[tree.query(sh.Point(p),predicate='dwithin',distance=1.5e-5) for p in pts]
        if sum(bool(len(x)) for x in hit)>=(3 if closed else 2) and len({int(i) for x in hit for i in x})>=2:
            result.add(k)
    return result

def evaluate(doc,layer):
    f=physical(doc);m=doc.modelspace()
    el=doc.layers.get(layer)
    need(layer.upper() not in ('0','DEFPOINTS','INDEX','SEAT') and not el.is_locked(),'LAYER_NOT_EXCLUSIVE')
    views,hands,d,mech,match=family(doc)
    seats,patterns,summary=interfaces(doc,mech,match,d)
    a,b,r,z=lens(doc,views,match)
    signs=[xy({'LH':[1,1],'RH':[-1,1],'180':[-1,-1]}[h]) for h in hands]
    groups=defaultdict(lambda:defaultdict(list));holes=[[],[]];inside=[];local=PathIndex()
    for e in m:
        if e.dxf.layer!=layer:continue
        need(visible(doc,e),'HIDDEN_GENERATED_OBJECT')
        g=geometric(e,f);p=xy(g['p'])
        if g['kind']=='hole':
            j=single([j for j,(c,s) in enumerate(seats) if np.all(abs(p-c)+g['r']<s+1.e-5)],'UNALLOCATED_HOLE')
            if mech:need(np.linalg.norm(p-seats[j][0])+g['r']<seats[j][1][0]+1e-5,'OUTSIDE_FLANGE')
            holes[j].append((e.dxf.handle,g));continue
        if np.max(np.linalg.norm(p-b,axis=1))<=z*r+1e-5:
            inside.append((e.dxf.handle,g));continue
        j=single([j for j,(c,s) in enumerate(views) if np.all(abs(p-c)<=s*.515+1e-5)],'UNALLOCATED_PATH')
        q=(p-views[j][0])*signs[j]
        groups[local.key(q)][j].append((e.dxf.handle,g,q))
    # Test the annotated orientation against the best other orthogonal hand.
    # One physical instance contributes at most one vote per path.
    sets=[set(k for k,v in groups.items() if j in v) for j in range(3)]
    links=[]
    for i in range(3):
        matches=sets[i] & (sets[(i+1)%3]|sets[(i+2)%3])
        need(len(matches)>=4 and len(matches)>=.1*len(sets[i]),'INSUFFICIENT_CORRESPONDENCE')
        points=np.array([p for k in matches for p in (k[0],k[-1])])
        need(np.linalg.matrix_rank(points-points.mean(0),tol=.0001)==2,'COLLINEAR_SUPPORT')
        others=sets[(i+1)%3]|sets[(i+2)%3]
        alt=max(len(others & {canonical(xy(k)*s) for k in sets[i]}) for s in [[-1,1],[1,-1],[-1,-1]])
        need(alt<len(matches),'HAND_CONFLICT')
        links.append([len(matches),alt])
    proposed=[];pending=[]
    def change(zone,op,shape,reason,support,handle=None):
        t=dict(zone=zone,op=op,shape=shape,reason=reason,support=support)
        if handle is not None:t['handle']=handle
        proposed.append(t)
    for j,row in enumerate(holes):
        found=set()
        for handle,g in row:
            matches=[i for i,t in enumerate(patterns[j]) if np.linalg.norm(xy(t['p'])-g['p'])<1e-5]
            if matches:
                i=single(matches,'MATING_COLLISION')
                need(abs(g['r']-patterns[j][i]['r'])<1.e-5,'EXISTING_DIAMETER_CONFLICT')
                if i not in found:found.add(i);continue
            change('interface','remove',g,'off-pattern or duplicate',[d['handle']],handle)
        if j==0:
            need(len(found)>=3 and {0,(len(patterns[0])//2 if mech else len(patterns[0])-1)}<=found,'MISSING_INTERFACE_WITNESSES')
        for i,t in enumerate(patterns[j]):
            if i not in found:change('interface','add',t,summary['kind'],[d['handle']])
    fixed={k for k,row in groups.items() if len(row)>=2}
    # An identical open mark pasted twice has no independent support.
    # Keep disconnected pairs visible as conflicts instead of seeding a third copy.
    shape_keys=list(groups)
    tree=sh.STRtree([sh.LineString(k) for k in shape_keys])
    unsupported=set()
    for j,k in enumerate(shape_keys):
        if len(groups[k])!=2 or k[0]==k[-1]:continue
        if not any(int(n)!=j for p in (k[0],k[-1])
                   for n in tree.query(sh.Point(p),predicate='dwithin',distance=1.5e-5)):
            unsupported.add(k)
    fixed-=unsupported
    shifted=displaced(groups,fixed,signs,views[0][1])
    for k,(mate,v) in shifted.items():
        i,entries=next(iter(groups.pop(k).items()))
        h,g,_=entries[0]
        change('view'+str(i+1),'remove',g,'corroborated translation',[mate],h)
        proposed[-1]['shift_mm']=[float(x) for x in v]
    eligible={k:row for k,row in groups.items() if k not in unsupported}
    _,chains=bridge(eligible,fixed)
    joints=set()
    # Traverse only native paths, never newly drawn entities. A connected
    # chain can supply endpoints but cannot increase an instance vote.
    for depth in range(6):
        prior=fixed|chains|joints
        _,more=bridge(eligible,prior)
        joints.update(junctions(eligible,prior,more))
        chains.update(more)
        if prior==fixed|chains|joints:break
    else:need(False,'EXCESSIVE_CHAIN_DEPTH')
    lens_rows=[];lost_in_lens=0
    clip=sh.Point(*a).buffer(r,quad_segs=256)
    for k,row in groups.items():
        handles=[entry[0][0] for entry in row.values()]
        q=next(iter(row.values()))[0][2]
        fragments=[p for p in lines(sh.LineString(q+views[0][0]).intersection(clip)) if p.length>1.e-5]
        if (k not in fixed and k not in chains and k not in joints) or sum(len(entries)>1 for entries in row.values())>1:
            lost_in_lens+=len(fragments)
            pending.append(dict(handle=handles[0],instances=[j+1 for j in row],
                    issue='ISOLATED_PAIR' if k in unsupported else ('EXTRA_OR_TWO_MISSING' if len(row)==1 else 'UNRESOLVED_MULTIPLICITY'),copies=sum(map(len,row.values())),detail_fragments=len(fragments)))
            continue
        need(np.all(abs(q)<=views[0][1]/2+1e-5),'CONSENSUS_OUTSIDE_DIMENSIONS')
        why='two instances' if k in fixed else ('supported junctions' if k in joints else 'two anchored endpoints')
        # Exact duplicate deletion needs corroboration from two distinct instances.
        for i,(c,s) in enumerate(views):
            seq=row.get(i,[])
            if not seq:
                change('view'+str(i+1),'add',path(q*signs[i]+c),why,handles)
            if len(seq)>1:
                if len(row)>=2 and sum(len(t)==1 for t in row.values())>=1:
                    for h,g,_ in seq[1:]:change('view'+str(i+1),'remove',g,'duplicate path',handles,h)
                else:pending.append(dict(handle=seq[0][0],issue='UNRESOLVED_MULTIPLICITY'))
        for piece in fragments:
            lens_rows.append((path((np.array(piece.coords)-a)*z+b),handles))
    need(lens_rows,'NO_SUPPORTED_DETAIL')
    remaining=defaultdict(list);index=PathIndex()
    for handle,g in inside:remaining[index.key(g['p'])].append(handle)
    for g,handles in lens_rows:
        k=index.key(g['p'])
        if remaining[k]:remaining[k].pop()
        else:change('detail','add',g,'indexed crop',handles)
    need(not any(remaining.values()),'EXISTING_DETAIL_CONFLICT')
    return dict(hands=hands,alignment=links,corroborated=len(fixed),bridged=len(chains),junctions=len(joints),interface=summary,
                detail=dict(zoom=z,source_mm=a.tolist(),target_mm=b.tolist(),radius_mm=r*z,
                            confirmed=len(lens_rows),unresolved_candidates=lost_in_lens),
                proposed=proposed,pending=pending,layer=layer,certified=False,
                limits=['Common omissions are unobservable','Only the declared generated geometry is covered'])

def draw(doc,r):
    factor=physical(doc);layer=r['layer'];m=doc.modelspace()
    attr={'layer':layer}
    for action in r['proposed']:
        g=action['shape'];p=xy(g['p'])/factor
        if action['op']=='remove':
            e=doc.entitydb[action['handle']]
            need(e.dxf.layer==layer and token(geometric(e,factor))==token(g),'UNSAFE_REMOVE')
            m.delete_entity(e)
        elif g['kind']=='hole':m.add_circle(p,g['r']/factor,dxfattribs=attr)
        elif len(p)==2:m.add_line(*p,dxfattribs=attr)
        else:m.add_lwpolyline(p,dxfattribs=attr)
