"""Offset-section and assembly sheets. All view placements use the same STEP datum."""
import math
from collections import defaultdict
import numpy as np
from derive14 import g
from draft_sheet import Page,scale_for,centre
from draft_sources import require
from detail151 import table
from model157 import bounds,decode
from layout156 import cylinders,axis

def sheet(key,title,scale,meta,kind,i):
    p=Page(key,title,scale,meta,kind,i)
    for e in p.entities:
        if e.get('value','').startswith('REV   '):e['value']='REV   1.5.7'
    p.notes=['REV   1.5.7' if t.startswith('REV   ') else t for t in p.notes]
    return p

def crosses(p,step,frame,bands):
    # Group coaxial cylinders and overlapping interval marks.
    marks={};slots=defaultdict(list)
    for typ,x,y,d,l,h in cylinders(step,frame):
        marks[(x,y)]=max(marks.get((x,y),0.),d/2+2*p.s)
        for j,b in [(1,x),(2,y)]+([(3,x)] if any(a<x<b and abs(y-level)<.00002 for a,b,level in bands) else []):
            slots[j,b].append((-h-2*p.s,-l+2*p.s))
    for pos,r in marks.items():
        centre=p.views[0]['origin']+pos
        for vector in np.eye(2)*r:axis(p,centre-vector,centre+vector)
    for (j,b),spans in slots.items():
        occupied=[]
        for a,c in sorted(spans):
            if not occupied or occupied[-1][1]<a:occupied.append([a,c])
            else:occupied[-1][1]=max(occupied[-1][1],c)
        for l,h in occupied:
            a,b1=([l,b],[h,b]) if j==2 else ([b,l],[b,h])
            org=p.views[j]['origin']
            axis(p,org+a,org+b1)

def main_page(step,key,title,source,route,views,angle):
    frame,bands=decode(source,route)
    m=source[4];lo,hi=bounds(source[3],frame);w,h,d=hi-lo
    s=scale_for(max(.25,w/94,h/56,d/56),key)
    p=sheet(key,title,s,m,'OFFSET SECTION',1)
    (x,X),(y,Y)=((99,237),(97,210)) if angle=='third' else ((237,99),(210,97))
    p.line(165,36,165,269);p.line(25,152,306,152)
    a,b,c=(hi+lo)*.5
    for i,(v,anchor,o) in enumerate(zip(views,[(x,y),(x,Y),(X,y),(X,Y)],[(a,b),(a,-c),(-c,b),(a,-c)])):
        p.locate(v,np.array(anchor)+(centre(v)-o)/s)
        p.text(anchor[0]-60,anchor[1]+47,'0'+str(i+1)+'    '+v['name'])
    front,top,right,section=p.views
    p.dimension(front,0,-14);p.dimension(front,1,-15);p.dimension(right,0,-10)
    crosses(p,step,frame,bands)
    # One unbroken ordered stroke so the verifier can reconstruct all legs from actual DXF.
    start=front['origin']+lo[:2]
    path=[];rows=[]
    for i,(a,b,lev) in enumerate(bands):
        low=lo[0] if not i else a
        high=hi[0] if i+1==len(bands) else b
        path.extend([(front['origin']+[low,lev]).tolist(),(front['origin']+[high,lev]).tolist()])
        rows.append([str(i+1),p.number(low-lo[0],4),p.number(high-lo[0],4),p.number(lev-lo[1],4)])
    p.add('polyline',points=path,closed=False,layer='center')
    for pt,sign in ((path[0],-1),(path[-1],1)):
        edge,H=np.array(pt)/s;tx=edge+sign*7.
        p.line(tx,H,edge,H,'outline');p.line(tx,H-2.5,tx,H+3,'outline')
        p.line(tx,H-2.5,tx-.85,H-.15,'fine');p.line(tx,H-2.5,tx+.85,H-.15,'fine')
        p.text(tx-1.3,H+4.3,'A',2.5)
    p.schedule('CUT ROUTE FROM MIN',['LEG','FROM','TO','LEVEL'],rows,[14,28,28,28])
    p.legend('A-A   /   OFFSET',[
        'THIRD ANGLE' if angle=='third' else 'FIRST ANGLE','U +'+route['axes'][0]+'    N +'+route['axes'][1],
        'SIGHT  -V     UP  -N','U V FROM FRONT MIN',
        str(m['solids'])+' BODY / '+str(len(bands))+' CUT LEGS',
        'BODY INDEX ON SHEET 2' if m['solids']>1 else 'SEE SIZE SHEETS','REVIEW CUT SELECTION'])
    p.routes.append(dict(sha256=m['sha256'],projection=angle,axes=route['axes'],bands=bands))
    return p

def assembly_sheet(key,title,source,start=2):
    _,solids,boxes,box,meta=source
    values=[]
    for i,(solid,bb) in enumerate(zip(solids,boxes),1):
        props=g.GProp_GProps();g.BRepGProp.VolumeProperties_s(solid,props,1.e-8,True,False)
        values.append(dict(index=i,delta=bb[0]-box[0],span=bb[1]-bb[0],mm3=abs(props.Mass())))
    pages=[]
    for k in range(0,len(values),16):
        page=sheet(key,title,1,meta,'BODY REGISTER',start+len(pages))
        page.text(32,257,'STEP   /   GLOBAL COORDINATES FROM ASSEMBLY MINIMA')
        rows=[]
        for t in values[k:k+16]:
            number='B'+str(t['index']).zfill(2)
            vol=t['mm3']/page.factor**3
            rows.append([number,*[page.number(x,5) for x in [*t['delta'],*t['span']]],f'{vol:.6f}'])
            page.items.append(t)
        table(page,'SOLID OCCURRENCES   /   '+page.unit.upper()+'    VOLUME IN '+page.unit.upper()+'^3',
            ['REF','X MIN','Y MIN','Z MIN','X SIZE','Y SIZE','Z SIZE','VOLUME'],rows,[28,45,45,45,45,45,45,65],34,242)
        page.text(33,51,'ONE ROW PER STEP SOLID    /    QTY AND PROCUREMENT NAMES REQUIRE APPROVAL',2.7)
        pages.append(page)
    return pages,values
