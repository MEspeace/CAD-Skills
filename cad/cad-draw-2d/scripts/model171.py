"""Model-first example adapter. Every dimension of the mounted hardware comes from the task."""
from pathlib import Path
import math,numpy as np
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Common,BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepCheck import BRepCheck_Analyzer
from derive14 import load
from oracle157 import _bounds
from startup171 import require,check,write,sha
import brief161model,brief161parse,intent170


def cylinder(center,z,d,h):
    ax=gp_Ax2(gp_Pnt(*center,z),gp_Dir(0,0,1))
    return BRepPrimAPI_MakeCylinder(ax,d/2,h).Shape()


def measure(s):
    gp=GProp_GProps();BRepGProp.VolumeProperties_s(s,gp,1e-8,True,False)
    return float(gp.Mass())


def build(t,root):
    check(t,root)
    key=t['profile'];angle=t['projection'];text=t['brief']
    args=(text,key,angle);req=brief161parse.parse(*args)
    inp=intent170.read_source(*args)
    require(req['unit']==inp['unit']==t['unit'],'UNIT_BRIEF')
    L,W,T=req['stock_mm']
    am=t['assembly_mm'];points=am['seats'];d=am['pin_d'];s=am['sleeve_d'];h=am['sleeve_height']
    a,b=am['head_d'],am['head_height']
    stations={0,L}
    for x,y in points:
        hits=[f for f in req['features'] if f['kind']=='through' and np.allclose([x,y,d],[f['x'],f['y'],f['a']],atol=1e-7,rtol=0)]
        require(len(hits)==1,'NO_MATCHING_SEAT')
        stations.add(x)
    require({v[j] for v in t['spans'] for j in ('lo','hi')}==stations,'CHAIN_FEATURES')
    p=root/'part.step';asm=root/'assembly.step'
    brief161model.model(req,p)
    base=intent170.model(text,p,key,angle)
    require(base['status']=='REVIEW','PRIMARY_MODEL')
    write(root/'before.json',base)
    _,parts=load(p)
    bodies=list(parts)
    for xy in points:
        pin=BRepAlgoAPI_Fuse(cylinder(xy,0,d,T+h),cylinder(xy,T+h,a,b))
        require(pin.IsDone(),'PIN_FUSE');bodies.append(pin.Shape())
    for xy in points:
        sleeve=BRepAlgoAPI_Cut(cylinder(xy,T,s,h),cylinder(xy,T-1,d,h+2))
        require(sleeve.IsDone(),'SLEEVE_BORE');bodies.append(sleeve.Shape())
    maker=BRep_Builder();group=TopoDS_Compound();maker.MakeCompound(group)
    for body in bodies:maker.Add(group,body)
    writer=STEPControl_Writer()
    require(not asm.exists() and writer.Transfer(group,STEPControl_AsIs)==IFSelect_RetDone and
        writer.Write(str(asm.resolve()))==IFSelect_RetDone,'STEP_EXPORT')
    record=verify(t,root)
    write(root/'model.json',record)
    return record


def verify(t,root):
    p=root/'part.step';asm=root/'assembly.step'
    data=intent170.model(t['brief'],p,t['profile'],t['projection'])
    solids=load(asm)[1];L,W,T=data['stock_mm'];am=t['assembly_mm'];points=am['seats']
    d=am['pin_d'];s=am['sleeve_d'];h=am['sleeve_height'];a=am['head_d'];b=am['head_height']
    require(len(solids)==1+len(points)*2 and BRepCheck_Analyzer(load(asm)[0]).IsValid(),'BODY_COUNT_OR_TOPOLOGY')
    ids=t['assembly']['bom'];n=len(points)
    require([r['bodies'] for r in ids]==[[1],list(range(2,n+2)),list(range(n+2,2*n+2))],'PART_IDENTITY')
    stock=load(p)[1][0]
    for one,two in ((solids[0],stock),(stock,solids[0])):
        op=BRepAlgoAPI_Cut(one,two);require(op.IsDone() and abs(measure(op.Shape()))<1e-5,'BASE_PART_DELTA')
    records=[]
    for i,body in enumerate(solids):
        lo,hi=_bounds(body);vol=measure(body)
        if i>0:
            cx,cy=points[(i-1)%n]
            D,z0,z1=(a,0,T+h+b) if i<=n else (s,T,T+h)
            nominal=math.pi/4*((T+h)*d*d+b*a*a if i<=n else h*(s*s-d*d))
            require(np.allclose([*lo,*hi,vol],[cx-D/2,cy-D/2,z0,cx+D/2,cy+D/2,z1,nominal],rtol=1e-8,atol=1e-6),'BODY_GEOMETRY')
        for earlier in solids[:i]:
            common=BRepAlgoAPI_Common(earlier,body)
            require(common.IsDone() and abs(measure(common.Shape()))<.00001,'INTERFERENCE')
        records.append(dict(body=i+1,volume_mm3=vol,lo=lo.tolist(),hi=hi.tolist()))
    return dict(part=sha(p),assembly=sha(asm),stock_mm=[L,W,T],occurrences=records,approved=False)
