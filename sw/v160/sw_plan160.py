"""Geometric, order-independent mate candidates for an unfamiliar multibody STEP."""
from pathlib import Path
import sys,math,json,itertools,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v157'))
from recover import *
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common


def source(p):
    r=STEPControl_Reader();check(r.ReadFile(str(p))==IFSelect_RetDone and r.TransferRoots()>0,'STEP')
    bodies=list(each(r.OneShape(),TopAbs_SOLID))
    check(2<=len(bodies)<=20,'isolated multibody STEP required')
    check(all(BRepCheck_Analyzer(b).IsValid() for b in bodies),'invalid solid')
    return bodies


def normalize(bodies):
    # Use a shared principal cylinder axis selected from all members.
    votes=[]
    for b in bodies:
        axes=set()
        for e in each(b,TopAbs_FACE):
            face=TopoDS.Face(e);s=BRepAdaptor_Surface(face)
            if s.GetType()!=GeomAbs_Cylinder:continue
            n=np.abs(s.Cylinder().Axis().Direction().Coord())
            if max(n)>.9999999:axes.add(int(np.argmax(n)))
        votes.append(axes)
    common=set.intersection(*votes)
    check(len(common)==1,'no unique shared principal axis')
    k=next(iter(common));z=np.eye(3)[k];x=np.eye(3)[(k+1)%3]
    A=np.array([x,np.cross(z,x),z])
    boxes=np.stack([bounds(b) for b in bodies])
    c=(boxes[:,0].min(0)+boxes[:,1].max(0))/2;c[k]=boxes[:,0,k].min()
    trans=np.column_stack([A,-A@c])
    return [canon(b,trans) for b in bodies],trans.tolist()


def describe(b):
    cylinders=[];planes=[]
    for e in each(b,TopAbs_FACE):
        f=TopoDS.Face(e);s=BRepAdaptor_Surface(f);lo,hi=bounds(f)
        if s.GetType()==GeomAbs_Cylinder:
            c=s.Cylinder()
            if abs(c.Axis().Direction().Z())<.999999:continue
            ctr=np.array(c.Location().Coord())[:2]
            cylinders.append(dict(radius=c.Radius(),inside=f.Orientation()==TopAbs_REVERSED,xy=ctr.tolist(),span=[lo[2],hi[2]]))
        if s.GetType()==GeomAbs_Plane and abs(s.Plane().Axis().Direction().Z())>.999999:
            planes.append(float(lo[2]))
    check(cylinders,'insufficient cylindrical evidence')
    return dict(cylinders=cylinders,planes=sorted(planes),extent=bounds(b).tolist(),volume=measure(b))


def plan(rows):
    options=[]
    for i,j in itertools.combinations(range(len(rows)),2):
        for a,b in itertools.product(rows[i]['cylinders'],rows[j]['cylinders']):
            if a['inside']==b['inside']:continue
            radial=(a['radius']-b['radius'])*(1 if a['inside'] else -1)
            if not -.00001<=radial<=.2:continue
            if np.linalg.norm(np.subtract(a['xy'],b['xy']))>.00001:continue
            overlap=min(a['span'][1],b['span'][1])-max(a['span'][0],b['span'][0])
            if overlap<.02:continue
            p,q=min(itertools.product(rows[i]['planes'],rows[j]['planes']),key=lambda v:(round(abs(v[0]-v[1]),6),v[0]+v[1]),default=(0.,0.))
            rank=(-overlap,radial,abs(p-q))
            options.append((rank,i,j,a,b,p,q))
    base=max(range(len(rows)),key=lambda k:max(x['radius'] for x in rows[k]['cylinders']))
    known={base};pairs=[]
    while len(known)<len(rows):
        eligible=[v for v in options if (v[1] in known)!=(v[2] in known)]
        check(eligible,'unconnected components or unresolved fit')
        rank,i,j,a,b,p,q=min(eligible,key=lambda v:v[0])
        if j in known:i,j,a,b,p,q=j,i,b,a,q,p
        peers=[v for v in eligible if v[0]==rank and {v[1],v[2]}=={i,j}]
        check(len(peers)==1,'ambiguous contact')
        pairs.append(dict(parent=i,child=j,ra=a['radius'],rb=b['radius'],za=p,zb=q,
                          center=a['xy'],gap=abs(p-q),overlap=-rank[0],radial=rank[1],
                          registration=not bool(rows[i]['planes'] and rows[j]['planes'])))
        known.add(j)
    return base,pairs


def section_plan(rows):
    # Ring geometry is only accepted at an axial station crossing all materials.
    low=max(t['extent'][0][2] for t in rows)
    high=min(t['extent'][1][2] for t in rows)
    check(high-low>.1,'no shared axial station')
    station=(low+high)/2
    rings=[]
    for i,t in enumerate(rows):
        inside=[u for u in t['cylinders'] if u['span'][0]<station<u['span'][1]]
        check(len(inside)==2 and all(np.linalg.norm(u['xy'])<1.e-5 for u in inside),'not an annular section')
        bore,outer=sorted(inside,key=lambda u:u['radius'])
        check(bore['inside'] and not outer['inside'],'ring orientation')
        rings.append(dict(member=i,inner=bore['radius'],outer=outer['radius']))
    rings.sort(key=lambda u:u['outer'])
    for a,b in zip(rings,rings[1:]):check(abs(a['outer']-b['inner'])<.00001,'gapped section')
    end=rings[-1];end['outer']=end['inner']+.58*(end['outer']-end['inner'])
    for i,g in enumerate(rings):g['angle']=[60.,135.,45.,120.][i%4]
    span=max(t['extent'][1][0]-t['extent'][0][0] for t in rows)
    check(8<=span<=10.5,'outside current template')
    return dict(depth=max(t['extent'][1][2] for t in rows)-station,rings=rings,window=end['outer'])


def infer(p,target,registered=False):
    raw=source(p);bodies,frame=normalize(raw)
    rows=[describe(b) for b in bodies]
    for i,j in itertools.combinations(range(len(bodies)),2):
        op=BRepAlgoAPI_Common(bodies[i],bodies[j])
        check(op.IsDone(),'interference operation failed')
        common=measure(op.Shape())
        check(common<=1.e-5,'interference %d %d %.9g mm3'%(i,j,common))
    base,pairs=plan(rows)
    if not registered:check(not any(e['registration'] for e in pairs),'need declared shared datum')
    target.mkdir(parents=True,exist_ok=False)
    for i,b in enumerate(bodies):
        file=target/('Member%02d.step'%i)
        w=STEPControl_Writer();w.Transfer(b,STEPControl_AsIs)
        check(w.Write(str(file))==IFSelect_RetDone,'write')
        match(b,solid(file))
    hints={} if registered else section_plan(rows)
    return dict(source=p.name,hash=sha(p),count=len(rows),basis=frame,base=base,pairs=pairs,rows=rows,**hints)


if __name__=='__main__':
    p,target=map(Path,sys.argv[1:3])
    data=infer(p,target)
    configs=[dict(**data,name='Nest'+k,projection='third' if k in ['UK','US','JP'] else 'first',profile=k+'-M') for k in ['CN','US','ISO','EN','DE','UK','JP']]
    save(target/'jobs.json',configs)
    save(target/'first.json',configs[:1])
    print(data['pairs'])
