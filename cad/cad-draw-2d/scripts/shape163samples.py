"""Construct new asymmetric sloped support fixtures. Intended for validation only."""
from pathlib import Path
import math,sys
import numpy as np
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeCylinder
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakePolygon,BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,BRepBuilderAPI_MakeEdge)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt,gp_Vec
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.IFSelect import IFSelect_RetDone
from draft154 import save
from draft_sources import require

NAMES=('CN','ISO','EN','DE','UK','US','JP')


def fixture(path,i=0,extra=None):
    path=Path(path)
    require(not path.exists(),'STEP_EXISTS')
    phi=math.radians([17,-28,33,9,-19,26,38][i])
    tilt=math.radians([14,18,23,16,26,19.5,12][i])
    theta=math.radians(-28. if extra=='reverse' else [22,33,18,39,26,31,44][i])
    u=np.array([math.cos(phi),math.sin(phi),0.])
    v=np.array([-math.sin(phi)*math.cos(tilt),math.cos(phi)*math.cos(tilt),math.sin(tilt)])
    n=np.cross(u,v);origin=np.array([21.4-4*i,-32.+8*i,25.+i])
    def position(x,y,z=0.):return origin+x*u+y*v+z*n
    L,W,H=(152.+2*i,76.+i,16.+i)
    x,y,rise=(L-34.,W-29.,15.+i*.8)
    diameter=24.+i
    a,b=48.+i,32.+.65*i
    depth=8.+i*.75
    length=52.+2*i;width=14.+i
    if i==5:
        L,W,H=165.1,82.55,19.05
        x,y,rise=127.,50.8,19.05
        a,b=50.8,31.75
        diameter,length,width,depth=31.75,63.5,19.05,12.7
    through=(i==2 or extra=='through')
    # With a flat world-horizontal underside the top is a real inclined pad.
    # A parallel underside is used only for the constant-depth through slot.
    taper=0. if through else W*math.tan(tilt)
    profile=BRepBuilderAPI_MakePolygon()
    for yy,z in [(0.,0.),(W,0.),(W,-H-taper),(0.,-H)]:
        profile.Add(gp_Pnt(*position(0,yy,z)))
    profile.Close()
    face=BRepBuilderAPI_MakeFace(profile.Wire()).Face()
    root=BRepPrimAPI_MakePrism(face,gp_Vec(*(u*L))).Shape()
    cyl=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*position(x,y,-.5)),gp_Dir(*n)),diameter/2,rise+.5).Shape()
    root=BRepAlgoAPI_Fuse(root,cyl).Shape()
    c=position(a,b);s=math.cos(theta)*u+math.sin(theta)*v;w=np.cross(n,s)
    R=width/2;d=(length-width)/2
    def pt(sx,sy):return gp_Pnt(*(c+n+sx*s+sy*w))
    wire=BRepBuilderAPI_MakeWire()
    wire.Add(BRepBuilderAPI_MakeEdge(pt(-d,-R),pt(d,-R)).Edge())
    wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(pt(d,-R),pt(d+R,0.),pt(d,R)).Value()).Edge())
    wire.Add(BRepBuilderAPI_MakeEdge(pt(d,R),pt(-d,R)).Edge())
    wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(pt(-d,R),pt(-d-R,0.),pt(-d,-R)).Value()).Edge())
    tool=BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire()).Face(),gp_Vec(*(-n*(2+H if through else 1.+depth)))).Shape()
    root=BRepAlgoAPI_Cut(root,tool).Shape()
    if extra=='annular':
        tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*position(x,y,-H-65)),gp_Dir(*n)),4.,H+rise+70.).Shape()
        root=BRepAlgoAPI_Cut(root,tool).Shape()
    require(BRepCheck_Analyzer(root).IsValid(),'INVALID_FIXTURE')
    writer=STEPControl_Writer()
    require(writer.Transfer(root,STEPControl_AsIs)==IFSelect_RetDone and writer.Write(str(path))==IFSelect_RetDone,'STEP_WRITE')
    return dict(tilt_deg=math.degrees(tilt),slot_deg=math.degrees(theta),frame=[u,v,n],origin=origin,
                boss=dict(center=position(x,y),diameter=diameter,depth=rise),
                slot=dict(center=c,diameter=width,length=length,depth=H if through else depth,
                          termination='through' if through else 'blind'),approved=False)


if __name__=='__main__':
    base=Path(sys.argv[1]);base.mkdir(parents=True,exist_ok=False)
    for i,key in enumerate(NAMES):save(base/(key+'.json'),fixture(base/(key+'.step'),i))
    save(base/'annular.json',fixture(base/'annular.step',0,'annular'))
