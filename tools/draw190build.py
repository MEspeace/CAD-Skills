"""Build new STEP fixtures before projection. All primitive inputs are frozen in an operation ledger."""
import sys,math,json
from pathlib import Path
from OCP.gp import gp_Pnt,gp_Ax2,gp_Dir
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse,BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from model157 import inventory
from native14 import digest,write,read

def box(x,y,z,l,w,h):return ['box',x,y,z,l,w,h]
def cyl(x,y,z,r,d,axis='z'):return ['cylinder',x,y,z,r,d,axis]
def build():
    yoke=[['base',box(-57,-32,0,114,64,11)]]
    for x in (-27,15):
        yoke+=[['union',box(x,-19,10,12,38,41)],['union',cyl(x,0,51,19,12,'x')]]
    yoke.append(['cut',cyl(-30,0,51,7,60,'x')])
    for x in (-44,44):
        for y in (-21,21):yoke+=[['cut',cyl(x,y,-1,4,14)],['cut',cyl(x,y,6,7,7)]]
    for y in (-19,19):
        yoke.append(['cut',box(-6,y-5,-1,12,10,13)])
        for x in (-6,6):yoke.append(['cut',cyl(x,y,-1,5,13)])
    yoke.append(['cut',cyl(0,0,-1,8,14)])
    bodies=[dict(role='YOKE',ops=yoke)]
    bodies.append(dict(role='AXLE',ops=[['base',cyl(-33,0,51,6.95,66,'x')],['union',cyl(-36,0,51,10,3.5,'x')],['cut',cyl(30,0,43,1.7,16)]]))
    bodies.append(dict(role='ROLLER',ops=[['base',cyl(-11,0,51,24,22,'x')],['cut',cyl(-12,0,51,7.1,24,'x')]]+
        [['cut',cyl(-12,round(15*math.cos(i*math.pi/3),6),round(51+15*math.sin(i*math.pi/3),6),3.5,24,'x')] for i in range(6)]))
    for x in [-14.95,11.05]:bodies.append(dict(role='SPACER',ops=[['base',cyl(x,0,51,10,3.9,'x')],['cut',cyl(x-.1,0,51,7.1,4.1,'x')]]))
    return bodies

def volume(q):
    p=GProp_GProps();BRepGProp.VolumeProperties_s(q,p);return p.Mass()

def create(home,count):
    name='NEW01' if count==1 else 'NEW02';base=home/'samples';step=base/(name+'.step')
    spec=home/'spec';spec.mkdir(exist_ok=True)
    p=spec/(name+'.json')
    if not p.exists():write(p,dict(id=name,unit='mm',scope='Review only',bodies=build()[:count]))
    inputs=read(p);builder=BRep_Builder();compound=TopoDS_Compound();builder.MakeCompound(compound)
    volumes=[];built=[]
    for b in inputs['bodies']:
        q=None
        for op,(k,*args) in b['ops']:
            if k=='box':add=BRepPrimAPI_MakeBox(gp_Pnt(*args[:3]),*args[3:]).Shape()
            elif k=='cylinder':
                x,y,z,r,d,axis=args
                n=gp_Dir(1,0,0) if axis=='x' else gp_Dir(0,0,1)
                add=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),n),r,d).Shape()
            else:raise ValueError(k)
            if op=='base':q=add
            else:
                a=(BRepAlgoAPI_Cut if op=='cut' else BRepAlgoAPI_Fuse)(q,add)
                a.SimplifyResult();q=a.Shape()
            assert BRepCheck_Analyzer(q).IsValid()
        vol=volume(q);assert vol>0
        for old in built:assert abs(volume(BRepAlgoAPI_Common(q,old).Shape()))<1.e-5
        volumes.append(vol);built.append(q);builder.Add(compound,q)
    if not step.exists():
        writer=STEPControl_Writer()
        assert writer.Transfer(compound,STEPControl_AsIs)==IFSelect_RetDone
        assert writer.Write(str(step))==IFSelect_RetDone
    _,solids,_,box,info=inventory(step)
    assert len(solids)==count
    assert all(abs(a-b)<1.e-4 for a,b in zip(sorted(volumes),sorted(map(volume,solids))))
    meta=dict(id=name,repo='MechanicalStudio',file=p.name,source=digest(p),sha256=digest(step),solids=len(solids),faces=info['faces'],box=box.tolist(),volumes=volumes,interference_pairs=count*(count-1)//2)
    if not step.with_suffix('.json').exists():write(step.with_suffix('.json'),meta)
    print(meta,flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1])
    create(h,1);create(h,5)
