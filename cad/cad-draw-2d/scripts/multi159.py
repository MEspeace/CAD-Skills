"""Joint B/C/D selection in a common projected frame. Model coordinates are never scaled."""
import itertools,math
from pathlib import Path
import numpy as np
import shapely as sh
from focus158 import search,views,clip
from layout158 import choose,axes,add_axes,page,dimensions
from draft_sheet import ratio
from draft_sources import require
from repair_views import lines
from native14 import read,digest
from reading157 import validated_master
from draft154 import save
from detail158 import export


def paper_slots():
    # x,y,width,height in A3 paper millimetres. Each allocation includes its title.
    return [
      [(25,48,193,221),(218,158.5,197,110.5),(218,48,197,110.5)],
      [(25,48,130,221),(155,48,130,221),(285,48,130,221)],
      [(25,48,195,110.5),(220,48,195,110.5),(25,158.5,390,110.5)],
      [(25,48,195,221),(220,48,195,221)],
      [(25,158.5,390,110.5),(25,48,390,110.5)]]


def exterior(master):
    top=master['views'][1]
    lo,hi=np.array(top['exact_box']);W,H=hi-lo
    # Ink length and the number of distinct chains. Vertices of a tessellated
    # circle must not masquerade as separate machining features.
    geom=np.array([sh.LineString(x) for x in top['paths']+top['hidden']],dtype=object)
    tree=sh.STRtree(geom);visible=len(top['paths']);arr=[]
    for factor,aspect in [(.245,1.),(.32,1.75),(.265,.69),(.19,1.5),(.34,2.7)]:
        w=min(W*factor,H*aspect*.86);h=min(H*.86,w/aspect)
        if W<H:w=min(W*.86,H*factor*aspect);h=w/aspect
        if min(w,h)<.03:continue
        for x in np.linspace(lo[0]+w*.506,hi[0]-w*.506,9):
            for y in np.linspace(lo[1]+h*.506,hi[1]-h*.506,8):
                box=sh.box(x-w/2,y-h/2,x+w/2,y+h/2)
                idx=tree.query(box,predicate='intersects')
                if not len(idx):continue
                hits=sh.intersection(geom[idx],box);lengths=sh.length(hits)
                vis=lengths[idx<visible].sum()
                if vis<min(w,h)*.66:continue
                complexity=(vis+.34*lengths[idx>=visible].sum())/math.sqrt(w*h)
                demand=complexity+.63*math.log1p((lengths>min(w,h)*.09).sum())
                if demand<2.25:continue
                arr.append(dict(model_center=[x,y],window=list(box.bounds),width=w,height=h,density=demand,mode='EXTERIOR'))
    # Suppress near-identical demands, retaining alternatives for the sheet solver.
    out=[]
    for d in sorted(arr,key=lambda r:-r['density']):
        x,y=d['model_center']
        if any(abs(x-r['model_center'][0])<.40*min(r['width'],d['width']) and
               abs(y-r['model_center'][1])<.4*min(r['height'],d['height']) for r in out):continue
        out.append(d)
        if len(out)==42:break
    return out,len(arr)


def separate(a,b):
    l,t,r,u=a['window'];L,T,R,U=b['window']
    return max(l-R,L-r,t-U,T-u)>.024*min(r-l,u-t,R-L,U-T)


def solve(master,step):
    misses=[]
    for source in (1,0,2):
        projected=dict(master,views=list(master['views']))
        projected['views'][1]=master['views'][source]
        layout=trial(projected,step,source)
        if layout['status']=='LAYOUT':
            layout.update(parent=source,alternatives=misses)
            return layout
        misses.append(layout['status'])
    return dict(status='NO_LAYOUT',reasons=misses,zones=[])


def trial(master,step,source):
    key=master['profile'];top=master['views'][1]
    W,H=np.ptp(np.array(top['exact_box']),axis=0)
    loc=choose(max(W/289,H/135),key)
    pool,num=exterior(master)
    try:primary=[search(master,step)] if source==1 else []
    except ValueError as exc:
        if str(exc)!='NO_SUPPORTED_DETAIL':raise
        primary=[]
    if not pool:return dict(status='NO_DENSE_REGION',zones=[],candidates=num)
    if not primary:primary=[pool[0]]
    # Consider combinations and allocations jointly. A high scoring individual
    # candidate may leave no room for any independent second target.
    options=[];tested=0
    for sz in (3,2):
        for more in itertools.combinations(pool,sz-1):
            group=primary+list(more)
            if any(not separate(a,b) for a,b in itertools.combinations(group,2)):continue
            for i,slots in enumerate(paper_slots()):
                if len(slots)!=sz:continue
                for ids in ([list(range(sz)),[0,2,1],[2,0,1]] if sz==3 else [list(range(sz))]):
                    tested+=1
                    area=[slots[j] for j in ids]
                    need=max(max(d['width']/(s[2]-34),d['height']/(s[3]-43)) for d,s in zip(group,area))
                    s=choose(need,key)
                    side=min(min(d['width'],d['height']) for d in group)/s
                    long=min(max(d['width'],d['height']) for d in group)/s
                    if s>loc or side<17 or long<38:continue
                    paper=choose(max(loc,1.25*s),key)
                    if min(W,H)/paper<14 or paper>master['scale']*1.001:continue
                    if min(min(d['width'],d['height']) for d in group)/paper<4.0:continue
                    density=sum(math.log1p(d['density']) for d in group)
                    use=sum(d['width']*d['height']/s**2 for d in group)/(390*221)
                    size_score=sum(math.log1p(min(d['width'],d['height'])/s) for d in group)
                    benefit=density+.58*size_score+3*use+.45*math.log(loc/s)
                    options.append((benefit,group,area,s,paper,i))
    if not options:return dict(status='NO_FEASIBLE_PAIR',zones=[],candidates=num,tested=tested)
    for score,group,slots,s,sc,variant in sorted(options,key=lambda x:-x[0]):
        owners=[]
        for i,(z,slot) in enumerate(zip(group,slots)):
            owners.append(dict(z,letter=chr(66+i),slot=slot))
        choice=callouts(owners,top,sc)
        if choice:
            for z,t in zip(owners,choice):z.update(t)
            return dict(status='LAYOUT',zones=owners,scale=s,locator_scale=sc,template=variant,score=score,
                        candidates=num,tested=tested,feasible=len(options),source=master['source'])
    return dict(status='NO_CLEAR_INDEX',zones=[],candidates=num,tested=tested)


def callouts(owners,top,sc):
    # Assignment to distinct, ordered top/right rails with no clipped letters.
    pts=np.vstack(top['paths']);mid=(pts.min(0)+pts.max(0))/2
    org=np.array([218.,155.])-mid/sc
    outer=pts.max(0)/sc+org
    ext=[np.array(z['window']).reshape(2,2)/sc+org for z in owners]
    solutions=[]
    for modes in itertools.product([0,1],repeat=len(owners)):
        texts=[];connectors=[];items=[];ok=True;cost=0
        for i,(side,bounds) in enumerate(zip(modes,ext)):
            a=bounds.mean(0);a[side]=bounds[1,side]
            b=a.copy();b[side]=outer[side]+10
            if side==1 and b[1]>236:ok=False;break
            c=b.copy();c[side]+=4
            label=sh.box(*(c-4),*(c+4))
            seg=sh.LineString([a,b])
            if any(label.intersects(x) or seg.intersects(x) for x in texts+connectors):ok=False;break
            if any(seg.intersects(sh.box(*box.flatten()).buffer(.7)) for j,box in enumerate(ext) if j!=i):
                ok=False;break
            texts.append(label);connectors.append(seg.buffer(.55))
            items.append(dict(letter_xy=c.tolist(),leader=[a.tolist(),b.tolist()]))
            cost+=seg.length
        if ok:solutions.append((cost,items))
    return min(solutions,key=lambda x:x[0])[1] if solutions else None


def corner(p,o,box,L,offset=0.):
    lo,hi=(np.array(box).reshape(2,2)+o)/p.s;lo-=offset;hi+=offset
    for i,x in enumerate([lo[0],hi[0]]):
        for j,y in enumerate([lo[1],hi[1]]):
            p.line(x,y,x+(1-2*i)*L,y,'fine')
            p.line(x,y,x,y+(1-2*j)*L,'fine')


def draw(master,doc,layout,title,start,revision='1.5.9'):
    parent=layout['parent']
    key=master['profile'];top=master['views'][parent]
    sc,s=layout['locator_scale'],layout['scale']
    def make(label,k,scale,n):
        p=page(master,title+'   /   '+label,scale,k,n)
        for t in p.entities:
            if t.get('value')=='REV   1.5.8':t['value']='REV   '+revision
        p.notes=['REV   '+revision if x=='REV   1.5.8' else x for x in p.notes]
        p.master_scale=master['scale'];return p
    view=['FRONT','TOP','RIGHT'][parent]
    index=make('MAP',view+'   /   INDEX',sc,start)
    sheet=make('DETAIL','DETAILS',s,start+1)
    A=axes(doc,master,parent);C=axes(doc,master,3) if parent==1 else []
    ref=index.locate(top,[218,155]);o=ref['origin']
    add_axes(index,A,o)
    request='   '.join(z['letter'] for z in layout['zones'])
    index.text(33,255,'0'+str(parent+1)+'   '+view+'   /   '+request+'     SEE SHEET '+str(start+1),3.6)
    index.text(290,255,'DETAIL SCALE   '+ratio(s),3.5)
    index.line(25,248,415,248);index.line(25,49,415,49)
    index.text(33,41,'CORNER MARKS   /   DETAIL LIMITS       DIMENSIONS FROM ACTUAL PART',3.)
    index.dimension(ref,0,-14);index.dimension(ref,1,-14)
    sheet.line(25,48,415,48)
    sheet.text(33,40,'SEE '+view+' INDEX   '+str(start)+'    /    OPEN CORNERS ARE CROP MARKS',3.)
    sheet.text(295,40,'MODEL SIZE   /   '+sheet.unit.upper(),3.)
    for z in layout['zones']:
        letter=z['letter'];window=z['window']
        corner(index,o,window,min(4.,.27*min(z['width'],z['height'])/sc))
        a,b=z['leader'];index.line(*a,*b,'fine')
        x,y=z['letter_xy'];index.text(x-1.55,y-1.68,letter,4.)
        x,y,w,h=z['slot'];centre=np.array([x+w/2,y+(h-12)/2])
        if x>25:sheet.line(x,y,x,y+h)
        if y>48:sheet.line(x,y,x+w,y)
        sheet.text(x+6,y+h-10,letter+'   /   '+z['mode'],3.6)
        if z['mode']!='EXTERIOR':
            depth='L'+str(z['leg'])+'  V='+sheet.number(z['level'],5)
            tx=x+w-min(65,max(43,3.4*len(depth)+4))
            require(tx-x>63,'HEADER_WIDTH')
            sheet.text(tx,y+h-10,depth,3.1)
            before,v=views(master,z)
            mask=sh.Polygon(z['wave']) if 'wave' in z else sh.box(*window)
        else:
            v=clip(top,sh.box(*window),True);mask=sh.Polygon()
            sheet.text(x+w-45,y+h-10,ratio(s),3.3)
        pts=np.vstack(v['paths'])
        q=sheet.locate(v,centre+((pts.min(0)+pts.max(0))/2-z['model_center'])/s,name=letter)
        corner(sheet,q['origin'],window,4,2.8)
        add_axes(sheet,A,q['origin'],sh.box(*window).difference(mask))
        if not mask.is_empty:add_axes(sheet,C,q['origin'],mask)
        if 'wave' in z:sheet.add('polyline',points=(np.array(z['wave'][:-1])+q['origin']).tolist(),closed=True,layer='fine')
        obstacles=[sh.LineString(t/s) for t in A+C]
        if 'wave' in z:obstacles.append(sh.LineString(np.array(z['wave'])/s))
        stats=dimensions(sheet,q,window,obstacles,forbidden=mask.boundary if not mask.is_empty else None)
        sheet.routes.append(dict(label=letter,dimensions=stats))
    return index,sheet


def build(step,src,out,dll,first=None):
    master,doc=validated_master(src);st=read(src/'status.json')
    require(master['source']==digest(step)==st['source_sha256'],'SOURCE_MISMATCH')
    layout=solve(master,step)
    out.mkdir(parents=True,exist_ok=False)
    save(out/'layout.json',layout)
    require(layout['status']=='LAYOUT',layout['status'])
    for i,p in enumerate(draw(master,doc,layout,st['title'],first or len(st['pages'])+1,st['version'].split('-')[0]),1):
        export(p,out/str(i),dll)
    return layout
