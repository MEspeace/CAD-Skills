"""Re-space dimensions around fixed labels in a parallel projection, preserving both extrema."""
import numpy as np
import shapely as sh

def refine(views,placed,original,split,scale,blocked,letters):
    if not placed:return [],[]
    proposals=[]
    for k in (0,1):
        choices=[]
        for idx in ([0,2] if split else [0]):
            pts=np.vstack(views[idx]);axis=1-k
            lo=pts.min(0);hi=pts.max(0)
            for sign in (-1,1):
                ends=[]
                for x in (lo[k],hi[k]):
                    joint=pts[abs(pts[:,k]-x)<1.e-5]
                    ends.append(joint[np.argmax(sign*joint[:,axis])])
                for move in ([12,17,22,27,32] if idx else [15,20,25,29,33,38,43,48]):
                    t=(lo if sign<0 else hi)[axis]+sign*move
                    box=sh.box(lo[0]-6,t-7,hi[0]+6,t+7) if k==0 else sh.box(t-7,lo[1]-6,t+7,hi[1]+6)
                    if not sh.box(28,49,410,249).covers(box):continue
                    if any(box.distance(k)<1.5 for k in blocked):continue
                    if any(box.distance(r)<2 or box.distance(l)<2 for r,l,_ in placed.values()):continue
                    ext=[]
                    for end in ends:
                        q=end.copy();q[axis]=t+sign*1.25
                        ext.append(sh.LineString([end,q]))
                    if any(line.distance(r)<2 for line in ext for r,_,_ in placed.values()):continue
                    if any(line.distance(r)<1 for line in ext for r in letters):continue
                    crosses=sum(int(line.crosses(l)) for line in ext for _,l,_ in placed.values())
                    if any(l.intersection(line).length>.05 for line in ext for _,l,_ in placed.values()):continue
                    middle=np.mean(ends,axis=0);middle[axis]=t
                    text=sh.box(middle[0]-12,middle[1]-5,middle[0]+12,middle[1]+5) if not k else sh.box(middle[0]-5,middle[1]-12,middle[0]+5,middle[1]+12)
                    cost=100*crosses+move*.06+.02*sum(l.length for l in ext)+idx*3
                    choices.append((cost,box,text,ext,dict(p=(ends[0]*scale).tolist(),q=(ends[1]*scale).tolist(),base=(middle*scale).tolist()),[idx,sign,move]))
        proposals.append(choices)
    pairs=[(a,b) for a in proposals[0] for b in proposals[1] if a[1].distance(b[1])>2
           and a[5][0]==b[5][0] and all(e.distance(b[2])>2 for e in a[3]) and all(e.distance(a[2])>2 for e in b[3])]
    if not pairs:return [],[],None
    a,b=min(pairs,key=lambda pair:pair[0][0]+pair[1][0])
    return [a[4],b[4]],[a[5],b[5]],sum(int(e.crosses(l)) for e in a[3]+b[3] for _,l,_ in placed.values())
