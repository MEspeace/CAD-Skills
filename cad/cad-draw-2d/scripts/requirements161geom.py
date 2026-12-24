"""Read a centred, axis-aligned bored plate, entry bevel, two pilot holes and a mating pin from STEP."""
import math
from pathlib import Path
import numpy as np
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Cone,GeomAbs_Plane
from derive14 import load as step,g
from fit154 import seats
from requirements161 import need,close,hash_file


def box(body):
    b=Bnd_Box();BRepBndLib.AddOptimal_s(body,b,False,False)
    return np.array([b.CornerMin().Coord(),b.CornerMax().Coord()]).round(7)

def volume(body):
    props=GProp_GProps();BRepGProp.VolumeProperties_s(body,props,1.e-8,True,False)
    return props.Mass()

def one(file):
    _,parts=step(file)
    need(len(parts)==1 and BRepCheck_Analyzer(parts[0]).IsValid(),'SOURCE_SOLID')
    return parts[0]

def ledger(plate,pin,manifest):
    files={'plate':hash_file(plate),'mate':hash_file(pin)}
    need(files==manifest['models'],'STALE_MODEL')
    body=one(plate);other=one(pin)
    base,top=box(body);L,W,T=top-base
    need(np.linalg.norm(base)<.0001,'FRAME_ORIGIN')
    walls=seats(body);shafts=seats(other)
    need(len(walls)==3 and all(x['inside'] for x in walls) and len(shafts)==1
         and not shafts[0]['inside'],'TOPOLOGY')
    for w in walls+shafts:
        need(abs(w['sweep']-math.tau)<1e-6 and abs(w['axis'][2]-1)<1.e-6,'NOT_FULL_Z_CYLINDER')
    c=np.array([L/2,W/2])
    ports=sorted(walls,key=lambda b:b['origin'][0]);main=ports[1];mate=shafts[0]
    need(max(np.linalg.norm(f['origin'][:2]-c) for f in (main,mate))<.00001,'COAXIALITY')
    overlap=min(main['interval'][1],mate['interval'][1])-max(main['interval'][0],mate['interval'][0])
    d=2*main['radius_mm'];D=2*mate['radius_mm']
    need(abs(volume(other)-math.pi*D*D/4*np.ptp(mate['interval']))<.0001,'NOT_SIMPLE_MATE')
    planes=[];cones=[]
    for f in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face):
        s=g.BRepAdaptor_Surface(f)
        if s.GetType()==GeomAbs_Plane and abs(s.Plane().Axis().Direction().Z())>.999999:
            planes.append(box(f))
        elif s.GetType()==GeomAbs_Cone:
            cones.append((s.Cone(),box(f)))
    need(len(cones)==1,'EDGE_COUNT')
    cone,bounds=cones[0]
    angle=math.degrees(cone.SemiAngle())
    close(round(angle,7),45,'UNSUPPORTED_ENTRY_ANGLE')
    need(abs(cone.Axis().Direction().Z()-1)<1.e-6 and angle>0 and
         np.linalg.norm(bounds.mean(0)[:2]-c)<.00001,'ENTRY_DIRECTION')
    leg=(bounds[1,0]-bounds[0,0]-d)/2
    close(bounds[1,2],T,'ENTRY_FACE')
    close(bounds[0,2],round(main['interval'][1],7),'EDGE_GAP')
    close(round(main['interval'][0],7),0,'NOT_THROUGH_BORE')
    close(round(float(T-bounds[0,2]),7),round(float(leg/math.tan(math.radians(angle))),7),'CHAMFER_GEOMETRY')
    for z in [0,T]:
        need(sum(np.max(abs(p-[[0,0,z],[L,W,z]]))<1.e-5 for p in planes)==1,'DATUM_PLANE')
    axial=T-bounds[0,2];a=d/2;b=a+leg
    expected=L*W*T-math.pi*a*a*(T-axial)-math.pi*axial*(a*a+a*b+b*b)/3
    pilots=[]
    for item in (ports[0],ports[2]):
        l,h=item['interval'];x,y=item['origin'][:2];diameter=item['radius_mm']*2
        close(round(h,7),T,'PILOT_ENTRY')
        expected-=math.pi*(diameter/2)**2*(h-l)
        pilots.append(dict(x=x,y=y,diameter=diameter,depth=h-l,through=bool(abs(l)<1.e-5)))
    need(abs(volume(body)-expected)<max(.0001,1e-8*expected),'UNEXPLAINED_MATERIAL')
    def tidy(x):
        if isinstance(x,dict):return {k:tidy(v) for k,v in x.items()}
        if isinstance(x,list):return [tidy(v) for v in x]
        if isinstance(x,(float,np.floating)):return round(float(x),7)
        return x
    result=dict(part=manifest['part'],drawing=manifest['drawing'],revision=manifest['revision'],models=files,
                geometry=dict(length=L,width=W,thickness=T,primary='A',opposite='B',parallel=True,
                              bore=d,pin=D,axial_overlap=overlap,cones=len(cones),chamfer=leg,
                              angle=angle,pilots=pilots,plate_volume=volume(body)))
    return tidy(result)
