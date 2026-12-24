"""Local STEP recognizer for straight closed slots and solid cylindrical pads.

The recognizer consumes the actual trim wires and shell adjacency; no generated
feature list, filename pattern or fixture parameters are accepted as evidence.
"""
from pathlib import Path
import math
from collections import defaultdict
import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Line,GeomAbs_Cylinder,GeomAbs_Circle
from OCP.TopAbs import TopAbs_FACE,TopAbs_EDGE,TopAbs_WIRE,TopAbs_REVERSED,TopAbs_IN,TopAbs_OUT
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from derive14 import load,g
from native14 import digest

EPS=.00002


def need(ok,reason):
    if not ok:raise ValueError('SHAPE163_'+reason)


def edges(shape):return list(g.sub(shape,TopAbs_EDGE,TopoDS.Edge))


def faces(shape):return list(g.sub(shape,TopAbs_FACE,TopoDS.Face))


def wires(face):return list(g.sub(face,TopAbs_WIRE,TopoDS.Wire))


def unit(v):
    size=np.linalg.norm(v)
    need(size>EPS,'NO_AXIS')
    return np.array(v)/size


def coord(p):return np.asarray(p.Coord())


def normal(face):
    s=BRepAdaptor_Surface(face)
    need(s.GetType()==GeomAbs_Plane,'PLANAR_FACE_REQUIRED')
    sign=-1. if face.Orientation()==TopAbs_REVERSED else 1.
    return sign*coord(s.Plane().Axis().Direction())


def area(face):
    z=GProp_GProps();BRepGProp.SurfaceProperties_s(face,z)
    return abs(z.Mass())


def plane_frame(plane):
    """Use a real long straight outer edge, with deterministic sign and tie break."""
    n=normal(plane);outer=BRepTools.OuterWire_s(plane);edge_list=[];points=[]
    for e in edges(outer):
        c=BRepAdaptor_Curve(e)
        if c.GetType()==GeomAbs_Line:
            a,b=[coord(c.Value(t)) for t in (c.FirstParameter(),c.LastParameter())]
            points.extend([a,b])
            if np.linalg.norm(b-a)<EPS:continue
            u=unit(b-a)
            if u[np.argmax(abs(u))]<0:u=-u
            edge_list.append((round(float(np.linalg.norm(b-a)),5),tuple(np.round(u,8)),u))
        else:
            q=GCPnts_QuasiUniformDeflection(c,.0002)
            need(q.IsDone(),'TRIM_SAMPLING')
            points.extend(coord(q.Value(i+1)) for i in range(q.NbPoints()))
    need(len(points)>2,'EMPTY_SUPPORT')
    if edge_list:u=max(edge_list,key=lambda t:t[:2])[2]
    else:
        e=np.eye(3)[np.argmin(abs(n))];u=unit(e-n*(n@e))
    v=unit(np.cross(n,u));u=np.cross(v,n)
    frame=np.array([u,v,n]);points=np.array(points)@frame.T
    origin=points.min(0)@frame
    return frame,origin,np.ptp(points[:,:2],axis=0)


def _classify(plane,wire,solid,table,adj):
    shape=table[plane];frame,origin,span=plane_frame(shape);u,v,n=frame
    wallset=set();groups=[];segments=[]
    for edge in edges(wire):
        incident=adj[hash(edge)]-{plane}
        need(len(incident)==1,'NONMANIFOLD_EDGE')
        wallset.update(incident)
        c=BRepAdaptor_Curve(edge)
        if c.GetType()==GeomAbs_Line:
            segments.append(np.array([coord(c.Value(c.FirstParameter())),coord(c.Value(c.LastParameter()))]))
        elif c.GetType()==GeomAbs_Circle:
            cir=c.Circle();pt=coord(cir.Location());rad=cir.Radius()
            need(abs(n@coord(cir.Axis().Direction()))>1.-1e-9,'OBLIQUE_RIM')
            same=[r for r in groups if np.linalg.norm(r[0]-pt)<EPS and abs(r[1]-rad)<EPS]
            if not same:
                groups.append([pt,rad,0.]);same=[groups[-1]]
            same[0][2]+=c.LastParameter()-c.FirstParameter()
        else:raise ValueError('SHAPE163_NON_ANALYTIC_WIRE')
    need(groups,'NO_CIRCULAR_ENDS')
    radius=groups[0][1]
    need(radius>.001,'SMALL_RADIUS')
    if len(groups)==1 and not segments:
        if all(table[i].Orientation()==TopAbs_REVERSED for i in wallset):return None
        need(abs(groups[0][2]-math.tau)<1.e-5,'INCOMPLETE_BOSS_RIM')
        kind='boss';center=groups[0][0];axis=n;straight=0.;sign=1
    else:
        need(len(groups)==2 and len(segments)>=2,'NOT_CLOSED_SLOT')
        need(all(abs(row[1]-radius)<EPS and abs(row[2]-math.pi)<1.e-5 for row in groups),'ARC_SWEEP')
        p,q=groups[0][0],groups[1][0];center=(p+q)/2;axis=unit(q-p);straight=np.linalg.norm(q-p)
        if axis@u< -1.e-8 or (abs(axis@u)<=1.e-8 and axis@v<0):axis=-axis
        side=np.cross(n,axis);lengths=[0.,0.]
        for a,b in segments:
            need(abs(unit(b-a)@axis)>1.-1.e-9,'NON_PARALLEL_SLOT')
            transverse=(a-center)@side
            need(abs(abs(transverse)-radius)<EPS,'NOT_TANGENT')
            need(max(abs((a-center)@axis),abs((b-center)@axis))<=straight*.5+EPS,'OVERRUN')
            lengths[int(transverse>0)]+=np.linalg.norm(a-b)
        need(max(abs(np.array(lengths)-straight))<EPS,'SLOT_CLOSURE')
        kind='slot';sign=-1
    # Every wall must have the same two parallel trimming planes. Reject
    # beveled, annular, intersecting and varying-depth geometry.
    endfaces=set();wall_area=0.;zspan=[]
    for wall in sorted(wallset):
        part=table[wall];ad=BRepAdaptor_Surface(part)
        if ad.GetType()==GeomAbs_Cylinder:
            cy=ad.Cylinder()
            need(abs(cy.Radius()-radius)<EPS and abs(n@coord(cy.Axis().Direction()))>1.-1.e-9,'SIDE_AXIS')
            need((part.Orientation()==TopAbs_REVERSED)==(kind=='slot'),'WALL_ROLE')
        else:
            need(kind=='slot' and ad.GetType()==GeomAbs_Plane and abs(normal(part)@n)<1.e-8,'WALL_FORM')
        wall_area+=area(part)
        heights=[]
        for edge in edges(part):
            endfaces.update(adj[hash(edge)]-wallset-{plane})
            c=BRepAdaptor_Curve(edge)
            heights.extend([sign*((coord(c.Value(t))-center)@n) for t in (c.FirstParameter(),c.LastParameter())])
        need(min(heights)>-EPS and abs(min(heights))<EPS,'WRONG_SIDE')
        zspan.append(max(heights))
    need(len(endfaces)==1,'UNRESOLVED_TERMINATION')
    end_id=next(iter(endfaces));cap=table[end_id]
    direction=normal(cap)
    need(abs(n@direction)>1.-1.e-9,'INCLINED_END')
    depth=float(sign*((coord(BRepAdaptor_Surface(cap).Plane().Location())-center)@n))
    need(depth>.001 and max(abs(np.array(zspan)-depth))<EPS,'NONUNIFORM_DEPTH')
    need(abs(wall_area-(2*straight+math.tau*radius)*depth)<max(.0005,wall_area*1.e-7),'TRIMMED_WALL')
    if direction@n>0:
        need(len(wires(cap))==1 and abs(area(cap)-math.pi*radius**2-2*radius*straight)<.0005,'CAP_OR_FLOOR')
        end='raised' if sign>0 else 'blind'
    else:
        need(sign<0 and any(not w.IsSame(BRepTools.OuterWire_s(cap)) and
             all(bool(adj[hash(e)]&wallset) for e in edges(w)) for w in wires(cap)),'NO_EXIT')
        end='through'
    tool=BRepClass3d_SolidClassifier(solid)
    for p,inside in ((center+sign*n*depth*.5,sign>0),(center+sign*n*(depth+.0002),end=='blind')):
        tool.Perform(gp_Pnt(*p),1.e-7)
        need(tool.State()==(TopAbs_IN if inside else TopAbs_OUT),'MATERIAL')
    tilt=math.degrees(math.acos(np.clip(n[2],-1.,1.)))
    phi=math.degrees(math.atan2(axis@v,axis@u)) if kind=='slot' else None
    return dict(kind=kind,plane=plane,faces=sorted({plane,end_id}|wallset),walls=sorted(wallset),end_face=end_id,
              center=center.tolist(),normal=n.tolist(),axis=axis.tolist(),diameter=2.*radius,length=float(straight+2.*radius),
              depth=depth,termination=end,tilt_deg=tilt,in_plane_deg=phi,uv=((center-origin)@frame[:2].T).tolist(),
              origin=origin.tolist(),frame=frame.tolist(),support_span=span.tolist())


def recognize(step):
    """Enumerate local candidates on every planar support of each imported solid."""
    step=Path(step);source=digest(step);root,parts=load(step)
    need(BRepCheck_Analyzer(root).IsValid(),'INVALID_STEP')
    table=dict(enumerate(faces(root),1));orders={hash(f):i for i,f in table.items()}
    need(len(orders)==len(table),'AMBIGUOUS_FACE_INDEX')
    adj=defaultdict(set)
    for i,f in table.items():
        for e in edges(f):adj[hash(e)].add(i)
    out=[];holds=[];seen=set()
    for body_id,solid in enumerate(parts,1):
        for f in faces(solid):
            if BRepAdaptor_Surface(f).GetType()!=GeomAbs_Plane:continue
            ix=orders[hash(f)];outer=BRepTools.OuterWire_s(f)
            for j,w in enumerate(wires(f),1):
                if w.IsSame(outer):continue
                try:item=_classify(ix,w,solid,table,adj)
                except (ValueError,RuntimeError) as e:
                    holds.append(dict(body=body_id,plane=ix,wire=j,reason=str(e)[:160]));continue
                if item is None:continue
                key=tuple(item['walls'])
                if key in seen:continue
                seen.add(key)
                item.update(body=body_id,id='S'+str(len(out)+1).zfill(3))
                out.append(item)
    need(source==digest(step),'CHANGED_STEP')
    return dict(sha256=source,features=out,holds=holds,approved=False,bodies=len(parts),face_count=len(table))



def run(step,folder,key,dll,title='SEAT',plane=None):
    from shape163draw import native,select
    from shape163check import audit
    from draft154 import save
    folder=Path(folder)
    need(not folder.exists(),'FRESH_OUTPUT_REQUIRED')
    try:
        need(key in ('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M'),'PROFILE')
        catalog=native(step,folder,key,title,dll,plane)
        actual=select(catalog,plane)[0]['plane']
        evidence=audit(step,folder,key,actual)
        save(folder/'audit.json',evidence)
    except Exception as e:
        folder.mkdir(exist_ok=True,parents=True)
        save(folder/'hold.json',dict(status='HOLD',approved=False,reason=str(e)[:340]))
        raise
    return evidence


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--recognize-only',action='store_true')
    p.add_argument('--dll',type=Path);p.add_argument('--profile')
    p.add_argument('--plane',type=int);p.add_argument('--title',default='SEAT')
    a=p.parse_args()
    if a.recognize_only:
        data=recognize(a.step)
        with a.out.open('x',encoding='utf8') as fp:json.dump(data,fp,indent=1,allow_nan=False)
        print('Features',len(data['features']),'holds',len(data['holds']))
    else:
        if not a.dll or not a.profile:p.error('Drawing needs --dll and --profile')
        result=run(a.step,a.out,a.profile,a.dll,a.title,a.plane)
        print(result['status'])
        raise SystemExit(2)
