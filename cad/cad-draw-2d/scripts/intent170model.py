"""Physical evidence only: read the original STEP, never a drawing or a planned model."""
import hashlib,math
import numpy as np
import shapely as sh
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopAbs import TopAbs_SOLID,TopAbs_SHELL,TopAbs_EDGE,TopAbs_FACE,TopAbs_IN,TopAbs_OUT
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

def need(ok,word):
    if not ok:raise ValueError('INTENT170_3D_'+word)

def members(s,kind):
    it=TopExp_Explorer(s,kind)
    while it.More():
        yield it.Current()
        it.Next()

def box(s):
    b=Bnd_Box();BRepBndLib.AddOptimal_s(s,b,False,False)
    return np.array([b.CornerMin().Coord(),b.CornerMax().Coord()])

def near(a,b,tol=.000005):
    return bool(np.all(np.isfinite(a)) and np.max(abs(np.subtract(a,b)))<tol)

def scan(step,stock):
    r=STEPControl_Reader()
    need(r.ReadFile(str(step))==IFSelect_RetDone and r.TransferRoots()>0,'STEP')
    root=r.OneShape()
    solids=list(members(root,TopAbs_SOLID))
    need(len(solids)==1 and len(list(members(root,TopAbs_SHELL)))==1,'BODY_OR_CAVITY')
    solid=TopoDS.Solid(solids[0])
    for k in (TopAbs_FACE,TopAbs_EDGE):
        need(len(list(members(root,k)))==len(list(members(solid,k))),'FREE_GEOMETRY')
    need(BRepCheck_Analyzer(solid).IsValid(),'INVALID')
    need(near(box(solid),[[0,0,0],stock]),'STOCK_DATUM')
    cyl=[];wall=[];flat=[]
    for j,raw in enumerate(members(solid,TopAbs_FACE),1):
        f=TopoDS.Face(raw);ad=BRepAdaptor_Surface(f);kind=ad.GetType().name
        prop=GProp_GProps();BRepGProp.SurfaceProperties_s(f,prop)
        area=abs(prop.Mass());centre=prop.CentreOfMass().Coord()
        bb=box(f)
        if kind=='GeomAbs_Cylinder':
            c=ad.Cylinder();v=c.Axis().Direction()
            need(math.hypot(v.X(),v.Y())<1e-8,'NONAXIAL')
            cyl.append(dict(id=j,mm=[*c.Location().Coord()[:2],2*c.Radius(),*bb[:,2]],area=area))
        elif kind=='GeomAbs_Plane':
            vector=np.abs(ad.Plane().Axis().Direction().Coord());k=int(vector.argmax())
            need(np.linalg.norm(np.delete(vector,k))<1e-8,'SLOPE')
            if k==2:flat.append(dict(id=j,z=centre[2],centre=centre[:2],area=area))
            else:wall.append(dict(id=j,box=bb,area=area))
        else:raise ValueError('INTENT170_3D_UNEXPLAINED_SURFACE_'+str(j))
    return solid,cyl,wall,flat

def equal_area(x,y):
    return abs(x-y)<max(2e-5,abs(y)*2e-8)

def observe(req,step):
    sha=hashlib.sha256(step.read_bytes()).hexdigest()
    L,W,T=req['stock_mm']
    solid,cyl,walls,planes=scan(step,req['stock_mm'])
    counts=dict(cylinders=len(cyl),planar_walls=len(walls),horizontal=len(planes))
    classifier=BRepClass3d_SolidClassifier(solid)
    classifier.PerformInfinitePoint(1e-7);need(classifier.State()==TopAbs_OUT,'INVERTED')
    outer=sh.box(0,0,L,W)
    top=bottom=L*W
    volume=L*W*T
    first=np.array([L/2,W/2,T/2])*volume
    details=[];probes=0

    def require_material(x,y,z,material):
        nonlocal probes
        classifier.Perform(gp_Pnt(float(x),float(y),float(z)),1e-7)
        need(classifier.State()==(TopAbs_IN if material else TopAbs_OUT),'MATERIAL_'+fid)
        probes+=1

    def lost(area,h,x,y):
        nonlocal first,volume
        volume-=area*h
        first-=area*h*np.array([x,y,T-h/2])

    def match_wall(p,q):
        a,b=np.min([p,q],0),np.max([p,q],0)
        target=np.array([[*a,0],[*b,T]])
        area=T*math.dist(p,q)
        hits=[i for i,t in enumerate(walls) if near(t['box'],target) and equal_area(t['area'],area)]
        need(len(hits)==1,'STRAIGHT_EDGE_'+fid)
        return walls.pop(hits[0])['id']

    def floor(area,z,point=None):
        hits=[i for i,t in enumerate(planes) if abs(t['z']-z)<.000005 and equal_area(t['area'],area)
              and (point is None or near(t['centre'],point))]
        need(len(hits)==1,'FLOOR_'+fid)
        return planes.pop(hits[0])['id']

    def round_wall(point,r,z0,z1,portion=1.0):
        x,y=point;want=[x,y,2*r,z0,z1]
        hits=[i for i,t in enumerate(cyl) if near(t['mm'],want)]
        need(hits,'AXIS_DIAMETER_DEPTH_'+fid)
        matched=[cyl.pop(i) for i in reversed(hits)]
        area=math.fsum(t['area'] for t in matched)
        need(equal_area(area,2*math.pi*r*(z1-z0)*portion),'ANGULAR_COVERAGE_'+fid)
        if portion==1:
            margin=min(.004,r/8)
            for t in range(8):
                angle=(t+.17)*math.pi/4
                for off in (-margin,margin):
                    require_material(x+(r+off)*math.cos(angle),y+(r+off)*math.sin(angle),(z0+z1)*.5,off>0)
        return dict(face_ids=[q['id'] for q in matched],observed_mm=[float(x) for x in matched[0]['mm']],
                    sampled_area_mm2=area)

    for f in req['features']:
        fid,k,x,y,a,b,h=[f[j] for j in ('id','kind','x','y','a','b','depth')]
        info=dict(id=fid,kind=k,walls=[])
        if k in ('corner','notch'):
            outer=outer.difference(sh.box(x,y,x+a,y+b))
            top-=a*b;bottom-=a*b
            lost(a*b,T,x+a/2,y+b/2)
            require_material(x+a/2,y+b/2,T/2,False)
            info['removed_rect_mm']=[x,y,a,b]
        elif k in ('slot_x','slot_y'):
            u=np.array([1.,0.]) if k=='slot_x' else np.array([0.,1.])
            v=u[::-1];r=b/2
            p,q=np.array([x,y])-.5*(a-b)*u,np.array([x,y])+.5*(a-b)*u
            area=math.pi*r*r+(a-b)*b
            top-=area;bottom-=area;lost(area,T,x,y)
            info['flanks']=[match_wall(p+sign*r*v,q+sign*r*v) for sign in (-1,1)]
            for end in (p,q):info['walls'].append(round_wall(end,r,0,T,.5))
            require_material(x,y,T/2,False)
            for sign in (-1,1):
                for delta in (-.004,.004):
                    for unit,diameter in ((u,a),(v,b)):
                        xy=np.array([x,y])+sign*unit*(diameter/2+delta)
                        require_material(*xy,T/2,delta>0)
        else:
            r=a/2
            small=math.pi*r*r
            large=math.pi*(b/2)**2 if b is not None else small
            top-=large
            if k!='blind':bottom-=small
            z0=T-h if k=='blind' else 0.
            z1=T-h if k=='counterbore' else T
            info['walls'].append(round_wall((x,y),r,z0,z1))
            if k=='counterbore':
                info['walls'].append(round_wall((x,y),b/2,T-h,T))
                info['floor']=floor(large-small,T-h,(x,y))
                lost(large-small,h,x,y)
                annulus=(a+b)/4
                require_material(x+annulus,y,T-h/2,False)
                require_material(x+annulus,y,(T-h)/2,True)
            if k=='blind':info['floor']=floor(small,T-h,(x,y))
            lost(small,h if k=='blind' else T,x,y)
            require_material(x,y,T-h/2,False)
            require_material(x,y,(T-h)/2 if h<T else .2*T,k=='blind')
        details.append(info)
    fid='STOCK'
    need(outer.geom_type=='Polygon' and not outer.interiors,'STOCK_CONNECTIVITY')
    pts=list(outer.exterior.coords)
    for p,q in zip(pts,pts[1:]):match_wall(p,q)
    floor(top,T);floor(bottom,0)
    need(not (walls or cyl or planes),'EXCESS_FACES')
    props=GProp_GProps();BRepGProp.VolumeProperties_s(solid,props)
    need(abs(props.Mass()-volume)<max(.00005,volume*1e-9),'VOLUME')
    need(near(first/volume,props.CentreOfMass().Coord()),'CENTROID')
    need(hashlib.sha256(step.read_bytes()).hexdigest()==sha,'CHANGED')
    return dict(scope='ORIGINAL_TEXT_TO_STEP',step_sha256=sha,volume_mm3=props.Mass(),
                centroid_mm=list(props.CentreOfMass().Coord()),faces=counts,probes=probes,features=details,
                unsupported_claims=['material specification','tolerances','process suitability'])
