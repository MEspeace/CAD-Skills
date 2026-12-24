"""Axial wall and slot coordinate maps. Link every interval to its own DWG row.
The XYZ minima are coordinate references only. No functional datum is inferred."""
from pathlib import Path
from collections import defaultdict
import numpy as np,shapely as sh
from draft_sheet import Page,scale_for
from draft_sources import require
from reading157 import validated_master
from native14 import read,digest
from detail151 import table
from draft154 import save
from model157 import frame_of
from detail158 import export

XYZ='XYZ'
CAP=15

def series(info):
    """Keep coincident stations together, including exterior and interior walls."""
    by=defaultdict(lambda:defaultdict(list))
    for feature in info['features']:
        k=feature['axis']
        if feature['kind'] not in ('chain','slot'):continue
        j=XYZ.index(k)
        if feature['kind']=='chain':
            for i,r in enumerate(feature['segments'],1):
                c=tuple(round(a,6) for a in feature['uv'])
                by[k][c].append((feature['id']+'-'+str(i),feature['role'],r['dia'],r['start'],r['end']))
        else:
            for i,point in enumerate(feature['centres']):
                c=tuple(np.round(np.array(point)-np.delete(info['origin_mm'],j),6))
                origin=info['origin_mm'][j]
                by[k][c].append((feature['id'],'S'+'AB'[i],feature['values'][0],feature['start']-origin,feature['end']-origin))
    for k,centres in sorted(by.items()):
        items=[];count=0
        for point,stages in sorted(centres.items()):
            require(len(stages)<=CAP,'COAXIAL_CONTINUATION_REQUIRED')
            if count+len(stages)>CAP:
                yield k,items;items=[];count=0
            items.append((point,sorted(stages)));count+=len(stages)
        if items:yield k,items


def anchors(q,s,points):
    """Pack centre references on blank paper. Guard true, hidden and prior annotations."""
    o=q['origin']
    blockers=[sh.LineString((np.array(z)+o)/s) for z in q['paths']+q['hidden']]
    tree=sh.STRtree(blockers);window=sh.box(29,80,197,244)
    attempts=[]
    for order in [list(range(len(points))),list(reversed(range(len(points)))),sorted(range(len(points)),key=lambda i:points[i][1])]:
        occupied=[];leaders=[];selected={};cost=0
        for i in order:
            pt=points[i];best=None
            for length in [11,15,21,28,35,44,54,66,80,95,114]:
                for t in range(16):
                    ang=(t+.5)*np.pi/8;ray=np.array([np.cos(ang),np.sin(ang)])
                    c=pt+length*ray
                    if c[0]<35 or c[0]>190 or c[1]<85 or c[1]>239:continue
                    box=sh.box(c[0]-5.9,c[1]-4.3,c[0]+5.9,c[1]+4.3)
                    if len(tree.query(box,predicate='intersects')):continue
                    if any(box.intersects(o) for o in occupied+leaders):continue
                    end=c-ray*min(5.5/abs(ray[0]),3.7/abs(ray[1]))
                    ln=sh.LineString([pt,end])
                    if any(ln.intersects(o) for o in occupied+leaders):continue
                    if any(i!=j and sh.Point(other).distance(ln)<1.8 for j,other in enumerate(points)):continue
                    score=length+2.0*len(tree.query(ln,predicate='intersects'))
                    if best is None or score<best[0]:best=(score,c,end,ln,box)
                if best is not None and length>=best[0]:break
            if best is None:break
            value,c,end,ln,box=best
            cost+=value;selected[i]=(c,end);occupied.append(box);leaders.append(ln.buffer(.45))
        if len(selected)==len(points):attempts.append((cost,selected))
    require(attempts,'INDEX_NO_SPACE')
    return min(attempts,key=lambda v:v[0])[1]


def sheet(m,info,k,items,title,number):
    frame=frame_of(m['notes'][0]['axes']);u,v,n=frame
    planes=[(u,v,n),(u,-n,v),(-n,v,u)]
    j=XYZ.index(k);a,b=[p for p in range(3) if p!=j]
    ix=next(i for i,r in enumerate(planes) if abs(r[2][j])>.9)
    src=m['views'][ix]
    matrix=np.array(planes[ix][:2])
    w,h=np.ptp(np.array(src['exact_box']),axis=0)
    scale=scale_for(max(w/128,h/124,.1),m['profile'])
    p=Page(m['profile'],title,scale,info,'STATION MAP',number)
    for ent in p.entities:
        if ent.get('value','').startswith('REV   '):ent['value']='REV   1.6.0'
    p.notes=['REV   1.6.0' if s.startswith('REV   ') else s for s in p.notes]
    p.line(201,36,201,269)
    label=['FRONT','TOP','RIGHT'][ix]
    def orient(r):return ('+' if r.sum()>0 else '-')+XYZ[np.argmax(abs(r))]
    p.text(31,257,label+'    /    RIGHT '+orient(matrix[0])+'    UP '+orient(matrix[1]),3.5)
    p.text(207,257,'AXIS '+k+'    /    FROM MODEL MINIMA     '+p.unit.upper(),3.5)
    mapped=p.locate(src,[112,163])
    points=[];raw=[]
    for t,(pair,rows) in enumerate(items,1):
        point=np.array(info['origin_mm'],float)
        point[[a,b]]+=np.array(pair)
        points.append((matrix@point+mapped['origin'])/scale)
        for ident,kind,dia,start,end in rows:
            raw.append([str(t).zfill(2),ident,kind,*[p.number(value,5) for value in [*pair,dia,start,end,end-start]]])
    refs=anchors(mapped,scale,points)
    for i,pt in enumerate(points):
        c,end=refs[i]
        p.line(*pt,*end,'fine')
        p.text(c[0]-2.8,c[1]-1.5,str(i+1).zfill(2),3.3)
        for delta in np.eye(2)*1.6:p.line(*(pt-delta),*(pt+delta),'center')
    table(p,'EACH WALL SEGMENT   /   SLOT ENDS A AND B',
          ['NO','REF','K',XYZ[a],XYZ[b],'D/W',k+'0',k+'1','SPAN'],raw,[13,26,12,25,25,25,25,25,25],206,249)
    p.line(31,76,195,76)
    p.text(32,65,'I = INSIDE    O = OUTSIDE    SA / SB = SLOT ENDS',2.9)
    p.text(32,54,'D/W = DIAMETER OR SLOT WIDTH',3.)
    p.text(32,43,'COORDINATE REFERENCE ONLY',3.)
    p.text(207,43,'SPAN IS WALL LENGTH    /    CHECK DRILL DEPTH',3.)
    p.routes.append(dict(axis=k,projection=ix))
    return p


def make(step,master,reg,target,dll,first):
    m,_=validated_master(master)
    info=read(reg)
    require(digest(step)==info['sha256']==m['source'],'SOURCE')
    title=read(master/'status.json')['title']
    target.mkdir(exist_ok=False,parents=True);folders=[]
    queue=list(series(info))
    # Native AutoCAD may expand row height at enlarged paper scales.
    # Fit by complete stations. No coaxial stack is split across pages.
    while queue:
        k,items=queue.pop(0)
        try:
            p=sheet(m,info,k,items,title,first+len(folders))
            if p.s<1 and sum(len(rows) for xy,rows in items)>10:raise ValueError('INDEX_NO_SPACE')
        except ValueError as ex:
            if str(ex)!='INDEX_NO_SPACE' or len(items)<2:raise
            pos=len(items)//2
            queue[:0]=[(k,items[:pos]),(k,items[pos:])]
            continue
        loc=target/str(len(folders)+1)
        export(p,loc,dll);folders.append(loc)
    return folders
