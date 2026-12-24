"""Generate a real-cut section from a single STEP solid. Local millimetres; keep engineering choices explicit."""
import math,hashlib,itertools,json
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.ops import polygonize,unary_union
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pln,gp_Ax2,gp_Ax3,gp_Dir,gp_Pnt
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
import mc_geo as g
from mc_intersection import section

def load(p):
    r=g.STEPControl_Reader()
    if r.ReadFile(str(p))!=g.IFSelect_RetDone or r.TransferRoots()<1:raise ValueError('STEP load')
    s=r.OneShape();solids=list(g.sub(s,g.TopAbs_SOLID,g.TopoDS.Solid))
    if not solids:raise ValueError('no solids')
    return s,solids
def unit(v):
    if np.linalg.norm(v)<1.e-7:raise ValueError('degenerate leg')
    return np.asarray(v)/np.linalg.norm(v)
def vecs(k):
    z=np.eye(3)[k];u=np.eye(3)[(k+1)%3];v=np.cross(z,u)
    return u,v,z
def choose(solid,kind,rank=0):
    # Reunite split cylindrical faces on the same axis. Partial fillets alone are unsuitable.
    byaxis={}
    for f in g.sub(solid,g.TopAbs_FACE,g.TopoDS.Face):
        a=g.BRepAdaptor_Surface(f)
        if a.GetType()!=g.GeomAbs_Cylinder or f.Orientation()!=g.TopAbs_REVERSED:continue
        c=a.Cylinder();v=np.abs(c.Axis().Direction().Coord());k=int(np.argmax(v))
        if v[k]<.999999:continue
        org=np.array(c.Location().Coord());axes=np.array(vecs(k));u,w,z=axes@org
        D=round(c.Radius(),5);bb=g.bbox(f);span=bb[k+3]-bb[k]
        if D<.05 or span<.05:continue
        key=(k,round(u,5),round(w,5),D)
        q=byaxis.setdefault(key,[0.,0.])
        q[0]+=abs(a.LastUParameter()-a.FirstUParameter());q[1]=max(q[1],span)
    groups=[{} for _ in range(3)]
    for (k,x,y,r),(s,h) in byaxis.items():
        if s<math.pi*1.84:continue
        weight=math.sqrt(r*h)
        if groups[k].get((x,y),(0,))[0]<weight:groups[k][x,y]=(weight,r,h)
    k=max(range(3),key=lambda i:sum(o[0] for o in groups[i].values()))
    if len(groups[k])<2:raise ValueError('insufficient cylindrical features for auto route')
    u,v,z=vecs(k);points=np.array(list(groups[k]));weights=np.array(list(groups[k].values()))
    b=g.bbox(solid);corners=np.array(list(itertools.product(*zip(b[:3],b[3:]))))
    if np.ptp(corners@u)<np.ptp(corners@v):
        u,v=v,-u;points=points[:,::-1]*[1,-1]
    M=np.array([u,v]);B=corners@M.T;lo=B.min(0);hi=B.max(0);span=hi-lo
    d=max(span)*.047
    options=[]
    if kind=='offset':
        for i,j in itertools.permutations(range(len(points)),2):
            x,y=points[i];xx,yy=points[j]
            if xx-x<max(d*3,weights[i,1]+weights[j,1]+d) or abs(y-yy)<.7*d:continue
            bar=(x+weights[i,1]+xx-weights[j,1])/2
            if not(lo[0]+d<bar<hi[0]-d):continue
            left=(points[:,0]<bar)&(abs(points[:,1]-y)<.001)
            right=(points[:,0]>bar)&(abs(points[:,1]-yy)<.001)
            merit=sum(weights[left|right,0])+.04*(xx-x)-.015*abs(y-yy)
            route=[[lo[0]-d,y],[bar,y],[bar,yy],[hi[0]+d,yy]]
            options.append((merit,tuple(np.array(route).round(5).flatten()),[i,j]))
    elif kind=='aligned':
        # Pick the dominant central cylindrical feature as the hinge, two noncollinear radial features as arms.
        if len(points)<3:raise ValueError('need hinge and two arms')
        mid=(lo+hi)/2
        i=max(range(len(points)),key=lambda k:weights[k,0]/(1+2*np.linalg.norm((points[k]-mid)/span)))
        piv=points[i]
        def exitpt(q):
            a=unit(q-piv)
            L=min(((hi[n] if a[n]>0 else lo[n])-piv[n])/a[n] for n in [0,1] if abs(a[n])>1e-7)
            return piv+(L+d)*a
        for j,h in itertools.combinations([t for t in range(len(points)) if t!=i],2):
            if min(np.linalg.norm(points[q]-piv) for q in (j,h))<d:continue
            ang=math.degrees(math.acos(np.clip(unit(points[j]-piv)@unit(points[h]-piv),-1,1)))
            if not 60<=ang<=165:continue
            if points[j,0]>points[h,0]:j,h=h,j
            merit=weights[j,0]+weights[h,0]+.025*np.linalg.norm(points[j]-points[h])-.015*abs(ang-120)
            path=np.array([exitpt(points[j]),piv,exitpt(points[h])])
            options.append((merit,tuple(path.flatten()),[j,i,h]))
    else:raise ValueError('choose offset or aligned')
    if not options:raise ValueError('insufficient noncollinear anchors')
    opts=sorted({k:(v,t) for v,k,t in options}.items(),key=lambda kv:(-kv[1][0],kv[0]))
    if rank>=len(opts):raise ValueError("no more routes")
    path,(merit,idx)=opts[rank]
    route=np.array(path).reshape((-1,2))
    return dict(kind=kind,axes=[u.tolist(),v.tolist(),z.tolist()],path=route.tolist(),holes=points.tolist(),
        selected=idx,alternatives=len(opts),candidate=rank+1,rank=float(merit),next_score=float(opts[rank+1][1][0]) if len(opts)>rank+1 else None,
        decision='geometric proposal only')
def segments(route,kind):
    if kind not in ('offset','aligned','full'):raise ValueError('invalid section type')
    if kind=='full' and len(route)!=2:raise ValueError('one straight cut required')
    q=np.asarray(route,float)
    if not np.isfinite(q).all() or q.ndim!=2 or q.shape[1]!=2:raise ValueError('path')
    if kind=='aligned' and len(q)!=3:raise ValueError('aligned needs two intersecting legs')
    if kind=='offset' and (len(q)<4 or len(q)%2):raise ValueError('invalid step count')
    first=unit(q[1]-q[0]);su=0.
    for i,(a,b) in enumerate(zip(q,q[1:])):
        dx=unit(b-a);length=float(np.linalg.norm(b-a))
        if kind=='offset' and i%2:
            if abs(dx@first)>1e-6:raise ValueError('connector must be perpendicular')
            continue
        if kind=='offset' and dx@first<.999999:raise ValueError('step legs must be parallel')
        if kind=='aligned' and i and abs(dx@first)>.99999:raise ValueError('collinear arms')
        yield a,dx,length,su
        su+=length
def polygons(shape):
    if shape.geom_type=='Polygon':return [shape]
    if hasattr(shape,'geoms'):return [p for child in shape.geoms for p in polygons(child)]
    return []
def lines(shape):
    if shape.geom_type in ('LineString','LinearRing'):return [np.array(shape.coords)] if shape.length>1e-5 else []
    if hasattr(shape,'geoms'):return [p for child in shape.geoms for p in lines(child)]
    return []
def intersect(solid,plane):
    op=BRepAlgoAPI_Common(solid,plane)
    if not op.IsDone():raise ValueError('boolean failed')
    return op.Shape()
def curves(shape,o,u,v):
    for e in g.sub(shape,g.TopAbs_EDGE,g.TopoDS.Edge):
        c=g.BRepAdaptor_Curve(e);q=GCPnts_QuasiUniformDeflection(c,.00065)
        if not q.IsDone() or q.NbPoints()<2:continue
        p=(np.array([q.Value(k).Coord() for k in range(1,q.NbPoints()+1)])-o)@np.array([u,v]).T
        if np.linalg.norm(np.ptp(p,axis=0))>1e-6:yield p
def projection(shape,z,u):
    out=[]
    for e in g.project(shape,'V',orient=(z,u),sag=.002,tangents=False):
        if e['h']:continue
        if e['t']=='C':
            r=e['r'];n=max(64,min(2000,math.ceil(math.pi/math.acos(max(-1,1-.001/max(r,1.e-6))))))
            a=np.linspace(0,math.tau,n+1);p=np.c_[np.cos(a),np.sin(a)]*r+e['p']
        elif e['t']=='L':p=np.array([e['p'],e['q']])
        else:p=np.array(e['pts'])
        if np.linalg.norm(np.ptp(p,axis=0))>1e-6:out.append(p)
    if not out:raise ValueError('empty projection')
    return out
def cut(solid,plan,background=True):
    uv=np.array(plan['axes'][:2]).T;z=np.array(plan['axes'][2])
    if np.linalg.det(plan['axes'])<=0 or not np.allclose(np.array(plan['axes'])@np.array(plan['axes']).T,np.eye(3),atol=1e-8,rtol=0):raise ValueError('view basis')
    bbox=np.array(g.bbox(solid)).reshape(2,3)
    H=2.*(np.max(abs(bbox))+np.max(abs(np.array(plan['path'])))+1.)
    shapes=[];extra=[];area=0.;lengths=[];checks=[];evidence=[]
    for a,dx,L,shift in segments(plan['path'],plan['kind']):
        u=uv@dx;o=uv@a;normal=np.cross(u,z);lengths.append(L)
        frame=gp_Ax3(gp_Pnt(*o),gp_Dir(*normal),gp_Dir(*u))
        face=BRepBuilderAPI_MakeFace(gp_Pln(frame),0,L,-H,H).Face()
        piece=intersect(solid,face)
        ref=g.GProp_GProps();g.BRepGProp.SurfaceProperties_s(piece,ref);exact=ref.Mass()
        if exact<=1e-6:raise ValueError('section misses material')
        # Each planar face contributes an outer ring and zero or more interior rings.
        allpolys=[]
        from OCP.BRepClass import BRepClass_FaceClassifier
        for f in g.sub(piece,g.TopAbs_FACE,g.TopoDS.Face):
            edges=[sh.LineString(np.round(p,5)) for p in curves(f,o,u,z)]
            rings=list(polygonize(sh.union_all(edges,grid_size=.0001)))
            for poly in rings:
                m=poly.representative_point()
                state=BRepClass_FaceClassifier(f,gp_Pnt(*(o+m.x*u+m.y*z)),1.e-6).State()
                if state.name=='TopAbs_IN':
                    from shapely.affinity import translate
                    allpolys.append(translate(poly,xoff=shift))
        if not allpolys:raise ValueError('open slice')
        formed=unary_union(allpolys)
        if abs(formed.area-exact)>max(.01,exact*.0004):raise ValueError('slice area inconsistent '+str((formed.area,exact)))
        # Independently evaluate 3D intersection curves without common-face boundary generation.
        refs=section(solid,normal,normal@o,u,z,sag=.00035)
        if L<=.004:raise ValueError("section leg too short for verification")
        retained=[sh.LineString(p-[o@u,0]+[shift,0]).intersection(sh.box(shift+.002,-H,shift+L-.002,H)) for p in refs]
        retained=[p for p in retained if p.length>1.e-6]
        if not retained:raise ValueError('no independent witness')
        original=unary_union(retained);bound=formed.boundary.intersection(sh.box(shift+.002,-H,shift+L-.002,H))
        residual=sh.hausdorff_distance(original,bound,densify=.1)
        if not np.isfinite(residual) or residual>.01:raise ValueError('section deviation '+str(residual))
        checks.append(float(residual));shapes+=allpolys;area+=exact
        if background:
            # Keep material behind the plane. Project each clipped solid, remove the artificial end walls.
            org=o-H*z-H*normal
            block=BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*org),gp_Dir(*normal),gp_Dir(*u)),L,2*H,H).Shape()
            half=intersect(solid,block)
            for arr in projection(half,normal,u):
                p=arr-[o@u,0]
                if np.max(abs(p[:,0]))<.0001 or np.max(abs(p[:,0]-L))<.0001:continue
                extra.append(p+[shift,0])
    united=sh.union_all(shapes,grid_size=.0001)
    if not united.is_valid or abs(united.area-area)>max(.02,.0005*area):raise ValueError('union fails area test')
    behind=[]
    if extra:
        visible=unary_union([sh.LineString(p) for p in extra]).difference(united.buffer(.003))
        behind=lines(visible)
    rings=[dict(outer=np.array(q.exterior.coords),holes=[np.array(x.coords) for x in q.interiors]) for q in polygons(united) if q.area>1.e-5]
    return rings,behind,dict(route_mm=sum(lengths),legs_mm=lengths,section_mm2=area,drawn_mm2=united.area,
         max_intersection_mm=max(checks),regions=len(rings),retained_edges=len(behind),method='Common / Section / cut HLR' if background else 'Common / Section')
