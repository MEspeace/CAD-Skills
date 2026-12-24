"""Analytical validation fixtures. These are synthetic unapproved shafts."""
from pathlib import Path
import math
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse,BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2,gp_Trsf,gp_Ax1,gp_Vec
from draft154 import save

def cylinder(x,y,z,r,h,along=False):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(1,0,0) if along else gp_Dir(0,0,1)),r,h).Shape()

def fixture(file,i=0,change=''):
    L=[1020.,885.,1350.,975.,1100.,1270.,1510.][i]
    r=[20.,18.,22.,21.,23.,19.05,20.5][i];a=70.+2*i;b=76.+i
    re=r-5.;rt=r-4.
    choices=[(0,a,re),(a,a+5,re-2),(a+5,L-b-5,r),(L-b-5,L-b,rt-2),(L-b,L,rt)]
    body=None
    for x,end,h in choices:
        item=cylinder(x,0,0,h,end-x,True)
        body=item if body is None else BRepAlgoAPI_Fuse(body,item).Shape()
    # A closed, flat-bottomed prismatic keyseat and transverse bore.
    pocket=BRepPrimAPI_MakeBox(gp_Pnt(12.,-4.,re-4.),gp_Pnt(a-14.,4.,re+8.)).Shape()
    body=BRepAlgoAPI_Cut(body,pocket).Shape()
    dr=[4.,4.5,5.,4.25,5.,4.7625,4.1][i]
    body=BRepAlgoAPI_Cut(body,cylinder(L-28.,0.,-2*r,dr,4*r)).Shape()
    if i in (1,3,6):
        body=BRepAlgoAPI_Cut(body,cylinder(L-53.,0.,-2*r,dr*.75,4*r)).Shape()
    if change=='mid_bore':body=BRepAlgoAPI_Cut(body,cylinder(L*.5,0.,-2*r,3.,4*r)).Shape()
    if change=='blind':body=BRepAlgoAPI_Cut(body,cylinder(L*.5,0.,r-3.,1.5,9.)).Shape()
    if change=='internal':body=BRepAlgoAPI_Cut(body,cylinder(L*.5,0.,0.,4.,15.,True)).Shape()
    if change=='bored':body=BRepAlgoAPI_Cut(body,cylinder(-1.,0.,0.,3.,L+2.,True)).Shape()
    if change=='groove':
        ring=BRepAlgoAPI_Cut(cylinder(L*.5,0.,0.,r+1.,.6,True),cylinder(L*.5-1,0.,0.,r-1.,2.6,True)).Shape()
        body=BRepAlgoAPI_Cut(body,ring).Shape()
    tr=gp_Trsf();tr.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(1,1,1)),2*math.pi/3*(i%3))
    tr.SetTranslationPart(gp_Vec(12.*i,-7.*i,3.*i))
    body=BRepBuilderAPI_Transform(body,tr,True).Shape()
    if not BRepCheck_Analyzer(body).IsValid():raise ValueError('INVALID_EXAMPLE')
    writer=STEPControl_Writer()
    if writer.Transfer(body,STEPControl_AsIs)!=IFSelect_RetDone or writer.Write(str(file))!=IFSelect_RetDone:raise ValueError('STEP_WRITE')
    return dict(length_mm=L,diameter_mm=2*r,left_diameter_mm=2*re,right_diameter_mm=2*rt,left_mm=a+5,right_mm=b+5,
                slot_mm=[12.,a-14.,8.,4.],transverse_mm=[L-28.,2*dr],rotation_deg=120*(i%3),source='synthetic',fault=change)

if __name__=='__main__':
    import sys
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
    for j,k in enumerate(('CN','ISO','EN','DE','UK','US','JP')):
        save(out/(k+'.json'),fixture(out/(k+'.step'),j))
    for label in ['mid_bore','blind','internal','bored','groove']:
        save(out/(label+'.json'),fixture(out/(label+'.step'),0,label))
