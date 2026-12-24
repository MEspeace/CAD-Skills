"""Resolve inclined planar openings by topology. Millimetres inside, no machining assumptions."""
from pathlib import Path
from collections import defaultdict
import math
import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface,BRepAdaptor_Curve
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepGProp import BRepGProp
from OCP.BRep import BRep_Tool
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT,TopAbs_REVERSED
from OCP.gp import gp_Pnt
from derive14 import load,g,unit
from draft_sources import require
from native14 import digest


def faces_of(body):return list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))
def edges_of(face):return list(g.sub(face,g.TopAbs_EDGE,g.TopoDS.Edge))
def kind(ad):return ad.GetType().name.removeprefix('GeomAbs_')
def outward(face):
    n=np.array(BRepAdaptor_Surface(face).Plane().Axis().Direction().Coord())
    return -n if face.Orientation()==TopAbs_REVERSED else n


def area(face):
    prop=GProp_GProps()
    BRepGProp.SurfaceProperties_s(face,prop)
    return abs(prop.Mass())


def tilted(n):return np.sqrt(max(0.,1.-max(abs(n))**2))>1.e-6


def basis(a,n):
    dot=float(a@n);require(dot<-.00001,'AXIS_TANGENT')
    proj=a-dot*n
    if np.linalg.norm(proj)<1.e-6:
        seed=np.eye(3)[np.argmin(abs(n))]
        proj=seed-(seed@n)*n
    u=unit(proj);v=unit(np.cross(n,u))
    horizontal=unit(np.cross(a,v))
    # Looking along +v. The axis runs down in the longitudinal section.
    return np.array([u,v,n]),np.array([horizontal,-a,-v])


def cylinder_set(faces,ads,edges,owners,group):
    fid=min(group);c=ads[fid].Cylinder();r=float(c.Radius())
    a=np.array(c.Axis().Direction().Coord());origin=np.array(c.Location().Coord())
    rims=defaultdict(list)
    # Interior seams shared between adjacent patches do not define openings.
    for j in sorted(group):
        for edge in edges[j]:
            if BRep_Tool.Degenerated_s(edge) or BRep_Tool.IsClosed_s(edge,faces[j]):continue
            neighbours=owners[hash(edge)]
            if len(neighbours&group)>1:continue
            other=neighbours-group
            require(len(other)==1,'EDGE_NEIGHBOURS')
            peer=next(iter(other));require(kind(ads[peer])=='Plane','NONPLANAR_RIM')
            rims[peer].append(edge)
    require(len(rims)==2,'PARTIAL_OR_BRANCH')
    ends=[]
    for j,segments in rims.items():
        plane=ads[j].Plane()
        n=outward(faces[j]);denom=float(a@n)
        require(abs(denom)>.015,'SIDE_TRIM')
        t=(np.array(plane.Location().Coord())-origin)@n/denom
        point=origin+t*a
        # A complete ring must wind once, even when exported as two half faces.
        sweep=0.
        for edge in segments:
            adv=BRepAdaptor_Curve(edge)
            seq=np.array([adv.Value(x).Coord() for x in np.linspace(adv.FirstParameter(),adv.LastParameter(),65)])
            radial=np.cross(seq-point,a)
            require(np.max(abs(np.linalg.norm(radial,axis=1)-r))<.0004,'RIM_OFF_CYLINDER')
            angles=np.arctan2(np.cross(radial[:-1],radial[1:])@a,(radial[:-1]*radial[1:]).sum(1))
            sweep+=abs(float(angles.sum()))
        require(abs(sweep-math.tau)<.0005,'INCOMPLETE_RING')
        state=BRepClass_FaceClassifier(faces[j],gp_Pnt(*point),1.e-6).State()
        require(state in (TopAbs_IN,TopAbs_OUT),'END_UNCLEAR')
        ends.append(dict(face=j,pt=point,normal=n,open=state==TopAbs_OUT,t=t,area=area(faces[j])))
    # A cap is material; a real mouth lies inside the inner loop of the plane.
    inner=faces[fid].Orientation()==TopAbs_REVERSED
    if inner:require(any(t['open'] for t in ends),'CLOSED_CAVITY')
    else:require(sum(e['open'] for e in ends)==1,'OUTER_WALL_NOT_BOSS')
    # Larger connected planar area wins; this is a geometric reference, not tool entry.
    head,tail=sorted(ends,key=lambda d:(not d['open'],-round(d['area'],5),d['face']))
    vector=tail['pt']-head['pt'];length=float(np.linalg.norm(vector))
    require(length>.0001,'DEGENERATE_CYLINDER')
    direction=unit(vector)
    if not inner:
        # Only the cap can be the inward looking end of an external shoulder.
        head,tail=tail,head;direction=-direction
    n=head['normal']
    require(direction@n<-.015,'BACKSIDE')
    require(abs(sum(area(faces[i]) for i in group)-2*math.pi*r*length)<max(.002,.00001*length*r),'INTERRUPTED_WALL')
    faceframe,cutframe=basis(direction,n)
    U=cutframe[0]
    lo=max(-s*r*(U@n)/(direction@n) for s in (-1,1))
    normal=tail['normal']
    hi=min(length-s*r*(U@normal)/(direction@normal) for s in (-1,1))
    require(hi-lo>max(.003,.001*r),'NO_DIAMETRAL_WITNESS')
    typ=('OPEN' if tail['open'] else 'BLIND') if inner else 'BOSS'
    return dict(kind=typ,face=head['face'],opposite=tail['face'],walls=sorted(group),
                centre=head['pt'].tolist(),end=tail['pt'].tolist(),direction=direction.tolist(),
                tilt=math.degrees(math.acos(np.clip(-direction@n,-1.,1.))),
                normal=n.tolist(),radius=r,length=length,witness=(lo+hi)/2,
                inclined=bool(tilted(direction)),oblique_entry=bool(abs(direction@n)<1.-1.e-8),
                faceframe=faceframe.tolist(),cutframe=cutframe.tolist())


def inspect_body(body,idx):
    faces=dict(enumerate(faces_of(body),1))
    ads={i:BRepAdaptor_Surface(f) for i,f in faces.items()}
    edges={i:edges_of(f) for i,f in faces.items()};owners=defaultdict(set)
    for i,ls in edges.items():
        for e in ls:owners[hash(e)].add(i)
    rows=[];axes={};planes=[]
    for j,f in faces.items():
        ad=ads[j];name=kind(ad)
        row=dict(body=idx,face=j,kind=name,area_mm2=float(area(f)))
        if name=='Cylinder':
            cy=ad.Cylinder();z=np.array(cy.Axis().Direction().Coord());p=np.array(cy.Location().Coord())
            axes[j]=(z,p,cy.Radius(),f.Orientation()==TopAbs_REVERSED)
            row.update(inclined=bool(tilted(z)),direction=z.tolist(),internal=axes[j][3])
        elif name=='Plane':
            n=outward(f);row.update(inclined=bool(tilted(n)),direction=n.tolist())
            if row['inclined']:planes.append(j)
        rows.append(row)
    candidates=[];remaining=set(axes);held=[]
    while remaining:
        seed=min(remaining);a,p,r,side=axes[seed]
        group={seed};todo=[seed];remaining.remove(seed)
        while todo:
            j=todo.pop()
            for edge in edges[j]:
                for t in owners[hash(edge)]&remaining:
                    b,q,s,other=axes[t]
                    if side==other and abs(s-r)<1.e-6 and np.linalg.norm(np.cross(a,b))<1.e-7 and np.linalg.norm(np.cross(a,q-p))<.000002:
                        todo.append(t);group.add(t);remaining.remove(t)
        try:
            obj=cylinder_set(faces,ads,edges,owners,group)
            obj['body']=idx;obj['id']='B%d-F%d'%(idx,seed)
            candidates.append(obj)
        except (ValueError,RuntimeError,ZeroDivisionError) as exc:
            held.append(dict(body=idx,walls=sorted(group),inclined=bool(tilted(a)),internal=side,reason=str(exc)[:90]))
    return dict(body=idx,faces=rows,axes=candidates,held=held,planes=planes)


def inventory(step):
    sha=digest(step);_,bodies=load(step)
    info=[inspect_body(body,i+1) for i,body in enumerate(bodies)]
    require(sha==digest(step),'MODEL_CHANGED')
    return dict(source=sha,bodies=info,approved=False)


def choose(info):
    """Choose views, not a claim of blanket feature completion."""
    queue=[]
    for obj in info['bodies']:
        for t in obj['axes']:
            if t['inclined'] or t['oblique_entry']:
                queue.append(dict(t,view='AXIAL',score=350 if t['kind']!='BOSS' else 310))
        for j in obj['planes']:
            f=obj['faces'][j-1]
            if f['area_mm2']<.05:continue
            queue.append(dict(body=obj['body'],face=j,kind='PLANE',view='AUX',score=200,
                              id='B%d-P%d'%(obj['body'],j),area=f['area_mm2']))
        for t in obj['axes']:
            if not t['inclined'] and not t['oblique_entry']:
                queue.append(dict(t,view='AXIAL',score=110 if t['kind']!='BOSS' else 90))
    return sorted(queue,key=lambda q:(-q['score'],-q.get('area',q.get('radius',0.)**2),q['body'],q['face']))
