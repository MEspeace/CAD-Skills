"""A3 index and registered B details. Never stretch cropped geometry or add crop walls."""
import numpy as np
import shapely as sh
from draft_sheet import Page,ratio,scale_for
from draft_sources import require
from focus158 import views
from repair_views import lines
from audit156 import poly,on


def choose(need,key):
    for n in (.01,.02,.05):
        if n>=need:return n
    return scale_for(need,key)


def page(master,title,scale,label,i):
    p=Page(master['profile'],title,scale,dict(sha256=master['source']),label,i)
    for t in p.entities:
        if t.get('value','').startswith('REV   '):t['value']='REV   1.5.8'
    p.notes=['REV   1.5.8' if t.startswith('REV   ') else t for t in p.notes]
    first=master['notes'][0]['projection']=='first'
    p.text(134,278,('FIRST' if first else 'THIRD')+' ANGLE   /   '+ratio(scale),3.5)
    return p


def axes(doc,master,idx):
    f=25.4 if master['unit']=='in' else 1.
    result=[]
    for e in doc.modelspace().query('LINE'):
        if e.dxf.layer not in ('center','short_axis') or not on(doc,e):continue
        span=poly(e)*f
        def distance(v):
            lo,hi=np.array(v['bounds'])
            return np.linalg.norm(np.maximum(lo-span.mean(0),np.maximum(span.mean(0)-hi,0)))
        if min(range(4),key=lambda i:distance(master['views'][i]))==idx:
            result.append(span-master['views'][idx]['origin'])
    return result


def mark(p,o,window,L):
    # Open brackets, deliberately distinct from part contours.
    lo,hi=(np.array(window).reshape(2,2)+o)/p.s
    # A detached corner cannot be read as a short piece of a cut edge.
    if p.kind=='DETAIL B':
        lo-=2.8;hi+=2.8
    for i,x in enumerate([lo[0],hi[0]]):
        for j,y in enumerate([lo[1],hi[1]]):
            sx=1-2*i;sy=1-2*j
            p.line(x,y,x+sx*L,y,'fine');p.line(x,y,x,y+sy*L,'fine')


def add_axes(p,entries,o,zone=None):
    for a in entries:
        if zone is None:
            vec=(a[1]-a[0]);vec/=np.linalg.norm(vec)
            paths=[a+np.array([-vec,vec])*2*(p.s-p.master_scale)]
        else:paths=[np.array(z.coords) for z in lines(sh.LineString(a).intersection(zone))]
        for z in paths:
            if np.linalg.norm(z[-1]-z[0])>.0001:p.add('line',p=(z[0]+o).tolist(),q=(z[-1]+o).tolist(),layer='center')


def dimensions(p,v,zone,blocked,overall=False,forbidden=None):
    """Pack full native spans outside the ink. Do not dimension clipping edges.
    Pick real axial straight segments with short, unobstructed extensions.
    The exterior envelope is scheduled farther out than inner spans."""
    s=p.s;o=v['origin'];lo,hi=np.array(zone).reshape(2,2)
    occupied=[];picked=[];tried=0;rejected=0
    seen=set()
    all_lines=[sh.LineString(np.array(q)/s) for q in v['paths']+v['hidden']]
    if blocked:all_lines+=blocked
    tree=sh.STRtree(all_lines)
    queue=[]
    for q in v['paths']:
        if len(q)!=2:continue
        q=np.array(q);delta=abs(q[0]-q[-1]);k=int(np.argmax(delta));j=1-k
        if delta[j]>1.e-6:continue
        if min(delta[k],hi[k]-lo[k]-delta[k])<.0005:continue
        if np.any(q<lo+.0003) or np.any(q>hi-.0003):
            if not overall:continue
        z=q[np.argsort(q[:,k])];width=delta[k]/s
        if width<max(17,3*len(p.number(delta[k]))+7):continue
        if width>(hi[k]-lo[k])/s-6:continue
        for side in (-1,1):
            if overall and ((k==0 and side==1) or (k==1 and side==1)):continue
            end=(hi if side>0 else lo)[j]
            dist=abs(z[0,j]-end)/s
            if dist>35:continue
            queue.append((dist-.06*width,k,side,z))
    # Collect the outermost real endpoints of straight shoulders. Dimension
    # neighbouring shoulders only. A crop intersection, hatch or break is not a datum.
    for k in range(2):
        j=1-k
        for side in ([-1] if overall else [-1,1]):
            stations={}
            for path in v['paths']:
                if len(path)!=2:continue
                seg=np.array(path)
                if abs(seg[1,k]-seg[0,k])>1.e-6 or abs(seg[1,j]-seg[0,j])<1.6*s:continue
                pt=seg[np.argmax(side*seg[:,j])]
                if not overall and (np.any(pt<lo+.01*s) or np.any(pt>hi-.01*s)):continue
                if any(obj.distance(sh.Point(pt/s))<.05 for obj in blocked):continue
                key=round(float(pt[k]),5)
                if key not in stations or stations[key][j]*side<pt[j]*side:stations[key]=pt
            points=np.array([stations[n] for n in sorted(stations)])
            for a,b in zip(points,points[1:]):
                width=(b[k]-a[k])/s
                if width<max(18,3*len(p.number(b[k]-a[k]))+7) or width>(hi[k]-lo[k])/s-6:continue
                dist=max(abs((hi if side==1 else lo)[j]-pt[j]) for pt in (a,b))/s
                if dist<38:queue.append((dist+3-.055*width,k,side,np.array([a,b])))
    for _,k,side,z in sorted(queue,key=lambda t:t[0]):
        tried+=1;j=1-k
        if len(picked)>=3:break
        token=(k,round(z[0,k],6),round(z[1,k],6))
        if token in seen:continue
        # Clip-generated intersections are not design datums, even when
        # a cut leaves behind a perfectly straight piece of an edge.
        if forbidden is not None and any(forbidden.distance(sh.Point(pt))<.0001 for pt in z):
            rejected+=1;continue
        if not overall and min(z[0,k]-lo[k],hi[k]-z[1,k])<5*s:continue
        base=z.mean(0);base[j]=(hi if side==1 else lo)[j]+side*10*s
        span=np.array(z)/s
        offset=base[j]/s
        a,b=span[:,k]
        rect=sh.box(a-2,offset-4,b+2,offset+4) if not k else sh.box(offset-4,a-2,offset+4,b+2)
        leads=[]
        for pt in span:
            start=pt.copy();start[j]+=side*.85
            last=pt.copy();last[j]=offset+1.4*side
            leads.append(sh.LineString([start,last]))
        group=sh.union_all([rect]+[seg.buffer(.5) for seg in leads])
        if any(group.intersects(t) for t in occupied) or len(tree.query(group,predicate='intersects')):
            rejected+=1;continue
        if any(t[0]==k and t[1]==side and min(b,t[3])-max(a,t[2])>-6 for t in picked):
            rejected+=1;continue
        p.add('linear',p=(z[0]+o).tolist(),q=(z[1]+o).tolist(),base=(base+o).tolist(),angle=90*k)
        p.expected_dims.append(dict(view=v['layer'],mm=float(z[1,k]-z[0,k]),axis=k,points=z+o,base=base+o,role='projected_span'))
        picked.append((k,side,a,b));occupied.append(group);seen.add(token)
    if overall:
        for k in (0,1):
            p.dimension(v,k,-23 if any(q[0]==k for q in picked) else -13)
    return dict(candidates=len(queue),considered=tried,interferences=rejected,placed=len(picked))


def make(master,doc,d,title,start,features=True):
    key=master['profile'];top=master['views'][1]
    w,h=np.ptp(np.array(top['exact_box']),axis=0)
    sc=choose(max(w/308,h/142),key)
    dw,dh=d['width'],d['height']
    limit=min(choose(max(dw/145,dh/140),key),choose(max(dw/319,dh/54),key))
    if sc<=limit:sc=choose(limit*1.4,key)
    loc=page(master,title+'   /   B',sc,'TOP   /   INDEX',start)
    loc.master_scale=master['scale']
    loc.text(33,255,'02   TOP     /     DETAIL B ON SHEET '+str(start+1),3.5)
    loc.text(292,255,'A-A   /   LEG '+str(d['leg']),3.5)
    loc.line(25,248,415,248)
    loc.line(25,51,415,51)
    q=loc.locate(top,[226,157])
    o=q['origin'];window=d['window']
    ix=(np.array(d['model_center'])+o)/sc
    mark(loc,o,window,min(4,min(d['width'],d['height'])/sc*.26))
    # Projected index ticks in free space on two axes. No line through the part.
    x,y=ix
    ymax=(np.array(top['exact_box'])[1,1]+o[1])/sc
    xmax=(np.array(top['exact_box'])[1,0]+o[0])/sc
    loc.text(x-1.7,ymax+10,'B',4)
    loc.text(xmax+10,y-1.6,'B',4)
    loc.line(x,ymax+3,x,ymax+8,'outline');loc.line(xmax+3,y,xmax+8,y,'outline')
    A=axes(doc,master,1);C=axes(doc,master,3)
    add_axes(loc,A,o)
    blocked=[sh.LineString(z/sc) for z in A]
    if features:stats=dimensions(loc,q,top['exact_box'],blocked,True)
    else:
        loc.dimension(q,0,-14);loc.dimension(q,1,-14);stats={'placed':0}
    delta=np.array(d['model_center'])-np.array(top['exact_box'])[0]
    loc.text(33,41,'B CENTRE FROM TOP MIN   /   X '+loc.number(delta[0],5)+'    Y '+loc.number(delta[1],5)+'    '+loc.unit.upper(),3)
    loc.text(270,41,'OPEN CORNERS   /   WINDOW B',3)
    loc.routes=[dict(type='locator',dimensions=stats)]
    # Test both side-by-side and vertically stacked panels in paper millimetres.
    w,h=d['width'],d['height']
    side=choose(max(w/145,h/140),key);stack=choose(max(w/319,h/54),key)
    horiz=side<=stack;sc2=min(side,stack)
    require(sc2<sc,'NO_DETAIL_GAIN')
    p=page(master,title+'   /   B',sc2,'DETAIL B',start+1)
    p.master_scale=master['scale']
    left,right=views(master,d)
    if horiz:
        panel=[(122.5,149),(317.5,149)];labels=[(33,255),(228,255)]
        p.line(220,51,220,269)
    else:
        panel=[(220,204),(220,95)];labels=[(33,255),(33,146)]
        p.line(25,160,415,160)
    p.line(25,51,415,51)
    p.text(*labels[0],'B1   /   TOP   -   EXTERIOR',3.5)
    p.text(*labels[1],'B2   /   '+d['mode']+'   A-A   L'+str(d['leg']),3.5)
    mask=sh.Polygon(d['wave']) if 'wave' in d else sh.box(*window)
    frame=sh.box(*window)
    for i,v in enumerate([left,right]):
        a=np.vstack(v['paths'])
        anchor=np.array(panel[i])+((a.min(0)+a.max(0))/2-d['model_center'])/sc2
        record=p.locate(v,anchor,name='B'+str(i+1));o=record['origin']
        mark(p,o,window,4.)
        exterior=frame if not i else frame.difference(mask)
        add_axes(p,A,o,exterior)
        if i:
            add_axes(p,C,o,mask)
            if 'wave' in d:p.add('polyline',points=(np.array(d['wave'][:-1])+o).tolist(),closed=True,layer='fine')
        barrier=[sh.LineString(z/sc2) for z in A+C]
        if i and 'wave' in d:barrier.append(sh.LineString(np.array(d['wave'])/sc2))
        st=dimensions(p,record,window,barrier) if features else dict(placed=0)
        p.routes.append(dict(type='focus',panel=panel[i],dimensions=st))
    p.text(33,41,'WINDOW B   '+p.number(w,5)+' x '+p.number(h,5)+'   '+p.unit.upper()+'    /    SAME LOCATION',3)
    p.text(266,41,'LEG '+str(d['leg'])+'   V = '+p.number(d['level'],5)+'    '+p.unit.upper(),3)
    return loc,p
