"""Model-space part layouts. Declared view basis + section arrows are read independently by audit156."""
from collections import defaultdict
import math,numpy as np
from draft_sources import require
from draft_sheet import Page,centre,size,scale_for
from derive14 import load,g
from section156 import make

def cylinders(file,frame):
    """Group complete analytic cylindrical faces, including split semicircles."""
    body,_=load(file);u,v,n=frame; k=np.argmax(abs(n))
    clusters=defaultdict(float)
    for face in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face):
        s=g.BRepAdaptor_Surface(face)
        if s.GetType()!=g.GeomAbs_Cylinder:continue
        cy=s.Cylinder()
        if abs(np.dot(cy.Axis().Direction().Coord(),n))<1-1.e-9:continue
        origin=np.array(cy.Location().Coord())
        a,b=np.array(g.bbox(face)).reshape((2,3))[:,k]
        key=('ID' if face.Orientation()==g.TopAbs_REVERSED else 'OD',*np.round([u@origin,v@origin,cy.Radius()*2,a,b],5))
        clusters[key]+=abs(s.LastUParameter()-s.FirstUParameter())
    return [q for q,s in sorted(clusters.items()) if abs(s-math.tau)<1.e-4 and q[-1]-q[-2]>.0001]

def dimension(page,name,p,q,base,k,role,dia=False):
    p,q=np.array(p),np.array(q)
    page.add('linear',p=p.tolist(),q=q.tolist(),base=np.array(base).tolist(),angle=90*k,diameter_symbol=dia)
    page.expected_dims.append(dict(view=name,mm=abs(p[k]-q[k]),axis=k,points=[p,q],base=base,role=role,diameter=dia))

def stamp(p):
    for row in p.entities:
        if row.get('value')=='REV   1.5.4':row['value']='REV   1.5.6'
    p.notes=['REV   1.5.6' if x=='REV   1.5.4' else x for x in p.notes]

def axis(page,a,b):
    if np.linalg.norm(np.subtract(a,b))>1.e-4:page.line(*(np.asarray(a)/page.s),*(np.asarray(b)/page.s),'center')

def front_page(file,key,title,views,meta,third):
    import section156
    section156.make(file,views,meta)
    third=key.startswith(('US-','JP-')) if third is None else third
    u,v,n=views[0]['frame']
    cylinders_here=cylinders(file,views[0]['frame'])
    meta['turned']=cylinders_here;meta['frame156']=views[0]['frame']
    lo,hi=np.array(meta['box']).reshape(2,3)
    mid=(hi+lo)*.5
    s=scale_for(max(.25,max(max(size(x)/[94,56]) for x in views)),key)
    p=Page(key,title,s,meta,'PROJECTIONS',1);stamp(p)
    x,X=(99,237) if third else (237,99)
    y,Y=(97,210) if third else (210,97)
    p.line(165,36,165,269);p.line(25,152,306,152)
    for i,(w,c) in enumerate(zip(views,[(x,y),(x,Y),(X,y),(X,Y)])):
        if i==3:
            # Use a known projection datum even on asymmetric sections.
            c=np.array(c)+(centre(w)-np.array([u@mid,-n@mid]))/s
        q=p.locate(w,c)
        label=[(x,y),(x,Y),(X,y),(X,Y)][i]
        p.text(label[0]-60,label[1]+47,'0'+str(i+1)+'    '+w['name'])
    front,top,right,cut=p.views
    p.dimension(front,0,-15);p.dimension(front,1,-15);p.dimension(right,0,-10)
    # A section span is an additional size if the cut misses a boss or recess.
    ends=np.vstack([r['outer'] for r in cut['rings']])+cut['origin']
    low,high=ends[:,1].min(),ends[:,1].max()
    depth=high-low
    if depth/s>=7 and abs(depth-np.ptp(right['bounds'][:,0]))>.01:
        a,b=[max(ends[abs(ends[:,1]-w)<1.e-6],key=lambda z:z[0]) for w in [low,high]]
        dimension(p,cut['layer'],a,b,[cut['bounds'][1,0]+11*s,(low+high)/2],1,'cut material')
    p.routes.append(dict(projection='third' if third else 'first',frame=views[0]['frame'],version='1.5.6'))
    # Merge coaxial and overlapping marks before plotting.
    centres={};tracks={};intersection=meta['section_y']
    def track(view,uv,start,end):
        q=tracks.setdefault((view,uv),[])
        q.append((-end-2*s,-start+2*s))
    for role,a,b,d,start,end in cylinders_here:
        centres[a,b]=max(centres.get((a,b),0.),d/2+2*s)
        track(1,a,start,end);track(2,b,start,end)
        if abs(b-intersection)<.0001:track(3,a,start,end)
    for (a,b),r in centres.items():
        h=front['origin']+[a,b]
        for k in (0,1):
            t=np.eye(2)[k]*r
            axis(p,h-t,h+t)
    for (index,uv),runs in tracks.items():
        merged=[]
        for a,b in sorted(runs):
            if not merged or a>merged[-1][1]:merged.append([a,b])
            else:merged[-1][1]=max(b,merged[-1][1])
        for low,high in merged:
            o=p.views[index]['origin']
            axis(p,o+([low,uv] if index==2 else [uv,low]),o+([high,uv] if index==2 else [uv,high]))
    # Real extension points at the bore centres, outside text lanes.
    ids=sorted({(a,b) for t,a,b,*_ in cylinders_here if t=='ID'})
    for k in [0,1]:
        groups=defaultdict(list)
        for xy in ids:groups[xy[1-k]].append(xy)
        pairs=[(max(g)[k]-min(g)[k],max(g)[1-k],min(g),max(g)) for g in groups.values() if len(g)>1]
        if not pairs:continue
        length,_,a,b=max(pairs)
        if length<22*s:continue
        c=front['origin']+a;d=front['origin']+b
        # Vertical pitch labels share the right margin with the A-A marker.
        # Reserve the first 10 paper mm for the arrow and its lettering.
        base=(c+d)/2;base[1-k]=front['bounds'][1,1-k]+(16 if k else 10)*s
        dimension(p,front['layer'],c,d,base,k,'pitch')
    h=(intersection+front['origin'][1])/s
    for side in (0,1):
        end=front['bounds'][side,0]/s
        tail=end+(6 if side else -6)
        p.line(tail,h-2,tail,h+3);p.line(tail,h,end,h)
        for sign in (-1,1):p.line(tail,h-2,tail+sign*.8,h)
        p.text(tail-1.4,h+4.5,'A',2.5)
    lower=front['bounds'][0]-front['origin']
    rows=[]
    for i,(t,a,b,d,l,r) in enumerate(cylinders_here):
        label=t+str(i+1).zfill(2)
        p.items.append(dict(no=i+1,x_mm=a-lower[0],y_mm=b-lower[1],d_mm=d,span_mm=r-l))
        rows.append([label,*[p.number(t) for t in (a-lower[0],b-lower[1],d,r-l)]])
    if 0<len(rows)<=11:
        p.schedule('CYLINDER INDEX',['REF','X','Y','DIA','SPAN'],rows,[18,20,20,20,20])
    def code(axis):return ('+' if max(axis)>.5 else '-')+'XYZ'[np.argmax(abs(axis))]
    if not rows or len(rows)>11:
        p.legend('CYLINDERS / AXIAL SIZE',[
            'THIRD ANGLE' if third else 'FIRST ANGLE','FRONT '+code(n)+'   RIGHT '+code(u),
            'A-A   /   FULL SECTION','XY FROM FRONT MINIMA','SEE INDEX SHEETS' if rows else 'NO FULL CYLINDERS','FITS NOT SPECIFIED'])
        return p
    p.legend('CYLINDERS / AXIAL SIZE',[
        'THIRD ANGLE' if third else 'FIRST ANGLE','FRONT '+code(n)+'   RIGHT '+code(u),
        'A-A   /   FULL SECTION','XY FROM FRONT MINIMA','SEE AXIAL DETAILS' if rows else 'NO FULL CYLINDERS','FITS NOT SPECIFIED'])
    return p

def feature_pages(key,title,meta,first):
    # Extract actual cylinders as isolated axial details, one per unique stack level.
    groups=defaultdict(list)
    for i,(t,x,y,d,a,b) in enumerate(meta['turned']):
        groups[t,d,a,b].append((t+str(i+1).zfill(2),x,y))
    rows=list(groups.items())
    u,v,n=np.array(meta['frame156'])
    box=np.array(meta['box']).reshape((2,3))
    lower=np.min(box@np.array([u,v]).T,axis=0); z0=min(box@n)
    result=[]
    for j in range(0,len(rows),4):
        cells=rows[j:j+4]
        s=scale_for(max(max(d/80,(b-a)/47,.2) for (t,d,a,b),tags in cells),key)
        page=Page(key,title,s,meta,'AXIAL DETAILS',first+len(result));stamp(page)
        page.line(165,36,165,269);page.line(25,152,306,152)
        tab=[]
        for i,((t,d,a,b),tags) in enumerate(cells):
            first_id=tags[0][0]
            x,y=([93,231][i%2],[202,89][i//2])
            page.text(x-57,y+51,first_id+'   /   '+str(len(tags))+'X   '+('BORE' if t=='ID' else 'OUTER')+'   /   CYLINDER')
            L=b-a
            boxpath=np.array([[-d/2,L/2],[d/2,L/2],[d/2,-L/2],[-d/2,-L/2],[-d/2,L/2]])
            q=page.locate(dict(name=first_id,paths=[boxpath],proof=dict(ids=[r[0] for r in tags],datum=a-z0,span=L)),[x,y])
            base=q['origin']
            axis(page,base+[0,-L/2-2*s],base+[0,L/2+2*s])
            dimension(page,q['layer'],base+boxpath[0],base+boxpath[1],base+[0,L/2+10*s],0,'diameter',True)
            dimension(page,q['layer'],base+boxpath[2],base+boxpath[1],base+[d/2+10*s,0],1,'span')
            page.text(x-57,y-40,'FROM N MIN   '+page.number(a-z0)+'    TO   '+page.number(b-z0))
            tab.append([first_id,str(len(tags)),page.number(d),page.number(L),page.number(a-z0)])
        page.schedule('CYLINDRICAL SURFACES',['REF','QTY','DIA','SPAN','FROM'],tab,[18,14,22,22,22])
        page.legend('AXIAL DETAILS',['ISOLATED SURFACES','ID BORE   /   OD OUTER','FROM = N MIN OFFSET','MODEL LENGTHS','VERIFY ENTRY AND FITS'])
        result.append(page)
    return result
