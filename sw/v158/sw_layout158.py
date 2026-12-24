"""Allocate the native B detail and linked leaders in paper millimetres."""
from itertools import groupby
import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union


def perimeter(wire,scale):
    for edge in wire:
        if edge['kind']=='line':
            yield LineString(np.array([edge['start'],edge['end']])*scale)
        elif edge['kind']=='circle':
            yield Point(np.array(edge['center'])*scale).buffer(scale*edge['diameter']/2,resolution=80).boundary
        else:
            c=np.array(edge['center'])
            a,b=np.array([edge['start'],edge['mid']])-c
            angle=np.arctan2(a[1],a[0])
            sense=np.sign(a[0]*b[1]-a[1]*b[0])
            u=angle+sense*np.linspace(0,edge['sweep'],128)
            yield LineString((c+np.column_stack((np.cos(u),np.sin(u)))*edge['diameter']/2)*scale)


def choose(job):
    s=job['scale']
    us=job['profile']=='US-M'
    holes=job['holes']
    centers=np.array([h['center'] for h in holes])*s
    radii=np.array([h['diameter'] for h in holes])*s/2
    seeds=[next(g)[0] for _,g in groupby(enumerate(holes),key=lambda t:t[1]['diameter'])]
    if len(seeds)>6 or len(holes)<2:
        raise ValueError('needs 2+ bores and at most six diameter groups')
    # Favor a separate cut through a repeated row. Keep the most crowded
    # changed bore(s) in the detail. Account for the B label right of its ring.
    rows=sorted(set(centers[:,1]),key=lambda y:(-sum(centers[:,1]==y),abs(y)))
    candidates=[]
    edges=np.stack([a['start'] for a in job['outline'] if 'start' in a] or [[-1.e4,-1.e4]])*s
    for i,point in enumerate(centers):
        if i in seeds or radii[i]!=radii[0]:continue
        near=np.argsort(np.linalg.norm(centers-point,axis=1))
        for ctr in [point]+[(point+centers[j])/2 for j in near[1:4]]:
            dist=np.linalg.norm(centers-ctr,axis=1)
            for target in [.25,.5,.75,1.,1.5,2.,2.5,3.,4.,5.,6.,8.,10.]:
                rad=33*s/target
                if not 5<rad<=17 or rad<=dist[i]+radii[i]+1.5:continue
                if min(abs(dist-rad)-radii)<.45:continue
                if min(dist[seeds]-radii[seeds])<rad+1.3:continue
                inside=(dist+radii<rad)
                label=ctr+[rad+2.6,0]
                if min(np.linalg.norm(centers-label,axis=1)-radii)<3.5:continue
                edgecount=int((np.linalg.norm(edges-ctr,axis=1)<rad).sum())
                for level in rows:
                    if abs(ctr[1]-level)<rad+5:continue
                    score=inside.sum()*10+min(edgecount,6)+min(sum(centers[:,1]==level),4)*1.25 + min(2,target/s*.3)-abs(level)*.01
                    candidates.append((score,i,level,ctr,rad,target))
                    break
    if not candidates:raise ValueError('no safe index circle')
    w,h=np.array(job['extent'][:2])*s*.5
    perimeter_paths=unary_union([g for wire in [job['outline']]+job['openings'] for g in perimeter(wire,s)])
    for _,i,level,c,r,local in sorted(candidates,key=lambda x:-x[0]):
        # The default B label sits to the right of the ring. Leave a margin on all sides.
        frame=box(c[0]+r+.55,c[1]-2.5,c[0]+r+4.8,c[1]+2.5)
        if frame.distance(perimeter_paths)<.4:continue
        plan=route(centers,radii,seeds,c,r,level,w,h,us)
        if plan is not None:
            return float(level/s),dict(center=(c/s).tolist(),scale=local,radius=float(r/s),anchor=i),plan
    raise ValueError('no safe diameter corridors')


def route(centers,radii,seeds,c,r,level,w,h,us):
    arrows=[LineString([(a*(w+7),level),(a*(w+7),level-13)]) for a in [-1,1]]
    blockers=unary_union([g.buffer(4.2) for g in arrows]+[Point(c).buffer(r+1.5),Point(c+[r+2.6,0]).buffer(4)])
    groups=[]
    for i in seeds:
        a=centers[i]
        scores=[]
        limits=[yy for yy in [-48,-43,43,48] if abs(yy)>h+8]
        slots=[(xx,yy) for xx in range(-68,69,8) for yy in limits]
        slots+=[(xx,yy) for xx in [-70,-63,63,70] for yy in range(-37,38,8) if abs(xx)>w+15]
        for dest in slots:
            xy=np.array(dest,dtype=float)
            end=xy.copy()
            if us:end[0]+=(-17 if a[0]<xy[0] else 17)
            vector=end-a;length=np.linalg.norm(vector)
            if abs(vector[1])<5 or abs(vector[0])<3 or length<15:continue
            line=LineString([a,end,xy])
            if line.intersects(blockers) or Point(xy).distance(blockers)<10:continue
            d=centers-a
            point=d-(np.clip((d@vector)/(length**2),0,1)[:,None]*vector)
            gap=np.linalg.norm(point,axis=1)-radii
            gap[i]=1e3
            if gap.min()<.9:continue
            score=length+max(0,4-gap.min())*2+max(0,abs(xy[0])-64)
            scores.append((score,xy,line))
        if not scores:return None
        groups.append(sorted(scores,key=lambda q:q[0]))
    # Prioritize constrained groups and keep other leaders out of the text envelope.
    for order in [sorted(range(len(groups)),key=lambda i:len(groups[i])),range(len(groups))]:
        picks={}
        for index in order:
            for score,xy,g in groups[index]:
                if all(g.distance(o)>1.4 and Point(xy).distance(o)>(16 if us else 13) and
                       Point(loc).distance(g)>(16 if us else 13) and np.linalg.norm(xy-loc)>24 for loc,o in picks.values()):
                    picks[index]=(xy,g);break
            else:break
        if len(picks)==len(groups):return [picks[i][0].tolist() for i in range(len(groups))]
    return None
