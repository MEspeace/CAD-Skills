"""A3 true local removed sections of independently enumerated split slot ends."""
from pathlib import Path
import shapely as sh
import numpy as np
from draft_sheet import Page
from draft_sources import require
from layout156 import dimension
from derive14 import load
from axisview163 import cut
from focus158 import clip
from coverage163 import inventory

def targets(book):
    items={r['face']:r for r in book['faces'] if r['scope']=='SLOT_END_CANDIDATE'}
    active=set(items);groups=[]
    while active:
        ids=[min(active)]
        active.remove(ids[0])
        for i in ids:
            for j in items[i]['slot_partners']:
                if j in active:ids.append(j);active.remove(j)
        if len(ids)<=2:continue
        walls=[items[i] for i in ids]
        require(all(t['principal']=='Z' for t in walls),'SLOT_DIRECTION')
        order=sorted(walls,key=lambda t:t['axis_point_mm'][0])
        a,b=[np.array(t['axis_point_mm'][:2]) for t in [order[0],order[-1]]]
        require(b[0]-a[0]>.01 and abs(a[1]-b[1])<.000001,'SLOT_HORIZONTAL')
        radius=walls[0]['radius_mm'];sides=[]
        for p in (a,b):
            ends=[r for r in walls if np.linalg.norm(r['axis_point_mm'][:2]-p)<1.e-5]
            require(abs(sum(t['u_span_deg'] for t in ends)-180)<.0001,'SLOT_END_GROUP')
            sides.append(sorted(r['face'] for r in ends))
        level=(max(r['axial_range_mm'][0] for r in walls)+min(r['axial_range_mm'][1] for r in walls))/2
        groups.append(dict(a=a,b=b,radius=radius,level=level,sides=sides))
    return sorted(groups,key=lambda q:q['a'][0])

def make(step,key,title):
    book=inventory(step);require(book['bodies']==1 and key in ('EN-M','DE-M'),'SOURCE')
    groups=targets(book);require(1<=len(groups)<=2,'SPLIT_SLOTS')
    model=load(step)[1][0]
    s=.125 if len(groups)==2 else .2
    p=Page(key,title+'   /   SLOT EVIDENCE',s,book,'LOCAL SECTIONS',1)
    p.job['purpose']='Mechanical A3 review'
    for row in p.entities:
        if row.get('value')=='REV   1.5.4':row['value']='REV   1.6.3'
    p.notes=['REV   1.6.3' if q=='REV   1.5.4' else q for q in p.notes]
    p.line(300,66,300,269);p.line(25,66,415,66)
    p.text(32,54,'TRUE XY CUT    /    RIGHT +X    UP +Y    VIEW FROM +Z    /    LOCAL MATERIAL ONLY',3.2)
    p.text(32,42,'DEPTH AND OPENINGS UNRESOLVED   /   ORIGINAL ON HOLD',3.1)
    p.text(306,54,'A, B   MODEL CENTRES',3.1)
    p.text(306,42,'MM   /   B1   /   FIRST ANGLE',3.1)
    if len(groups)==2:p.line(25,167,415,167)
    for idx,row in enumerate(groups):
        cy=216-101*idx if len(groups)==2 else 167
        number='S'+str(idx+1)
        a,b=row['a'],row['b'];t=float(row['level']);r=row['radius']
        mid=(a+b)/2
        view=cut(model,np.array([*mid,t]),np.eye(3),False)
        dx=.75 if len(groups)==2 else 1.1;dy=1.1
        rect=[a[0]-r-dx,mid[1]-r-dy,b[0]+r+dx,mid[1]+r+dy]
        part=clip(view,sh.box(*rect))
        require(len(part['paths'])==1 and len(part['rings'])==1 and len(part['rings'][0]['holes'])==1,
                'CROP_NOT_ISOLATED')
        # The backend can set an island-ignoring hatch style on a newly created
        # nested loop. Split the actual material into simple polygons instead.
        boundary=part['rings'][0]
        material=sh.Polygon(boundary['outer'],boundary['holes'])
        fills=[]
        for floor,ceiling in ((rect[1],mid[1]),(mid[1],rect[3])):
            zone=material.intersection(sh.box(rect[0],floor,rect[2],ceiling))
            require(zone.geom_type=='Polygon' and not len(zone.interiors),'MATERIAL_SPLIT')
            fills.append(dict(outer=np.array(zone.exterior.coords),holes=[],item=1,hatch=boundary['hatch']))
        part['rings']=fills
        anchor=np.array([161.,cy])
        ink=np.vstack(part['paths'])
        q=p.locate(part,anchor+((ink.max(0)+ink.min(0))/2-mid)/s)
        left,right=a+q['origin'],b+q['origin']
        p.line(left[0]/s-r/s-4,cy,right[0]/s+r/s+4,cy,'center')
        for x,sign,label in ((left,-1,'A'),(right,1,'B')):
            p.line(x[0]/s,cy-r/s-4,x[0]/s,cy+r/s+4,'center')
            p.text(x[0]/s-sign*6-1.3,cy-7,label,3.2)
            dimension(p,q['layer'],x-[0,r],x+[0,r],x+[sign*(r+dx+13*s),0],1,'diameter',True)
        dimension(p,q['layer'],left,right,(left+right)/2+[0,r+dy+11*s],0,'pitch')
        y=cy+39
        p.text(32,y,number+'   /   XY',3.5)
        p.text(307,y,number+'   /   Z   '+p.number(t,6),3.6)
        for i,(x,fs) in enumerate(zip((a,b),row['sides'])):
            lbl='AB'[i];yy=y-14-37*i
            p.text(307,yy,lbl+'    X   '+p.number(x[0],6),3.2)
            p.text(307,yy-10,'     Y   '+p.number(x[1],6),3.2)
            p.text(307,yy-20,'     '+ ' + '.join('F'+str(k) for k in fs),3.2)
        p.routes.append(dict(section=number,level=t,faces=row['sides'],bounds=rect))
    return p
