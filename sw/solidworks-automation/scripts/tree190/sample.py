"""Independent engineering test article. Dimensions below are fixtures only."""
from pathlib import Path
import sys
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Pnt,gp_Ax2,gp_Dir
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound

def block(x,y,z,a,b,c):
    return BRepPrimAPI_MakeBox(gp_Pnt(x,y,z),a,b,c).Shape()
def shaft(x,y,z,d,h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),d/2,h).Shape()
def fixture():
    s=block(0,0,0,144,91,13)
    loc=[(18,20),(126,22),(74,75)]
    pins=[];washers=[]
    for i,(x,y) in enumerate(loc):
        diameter=[11,12,9][i];h=[21,28,16][i];c=13+h
        s=BRepAlgoAPI_Cut(s,shaft(x,y,-1,diameter,15)).Shape()
        pins.append(BRepAlgoAPI_Fuse(shaft(x,y,0,diameter,c),shaft(x,y,c,diameter+6,4+i)).Shape())
        washers.append(BRepAlgoAPI_Cut(shaft(x,y,13,diameter+12,h),shaft(x,y,12,diameter,h+2)).Shape())
    for x,y,d,r,depth in [(30,64,6,12,4),(110,64,5,10,5.5)]:
        s=BRepAlgoAPI_Cut(BRepAlgoAPI_Cut(s,shaft(x,y,-1,d,15)).Shape(),shaft(x,y,13-depth,r,depth+1)).Shape()
    for x,y,d,depth in [(52,20,7,8),(92,18,6,9)]:
        s=BRepAlgoAPI_Cut(s,shaft(x,y,13-depth,d,depth+1)).Shape()
    for tool in [block(51,36,-1,36,10,15),shaft(51,41,-1,10,15),shaft(87,41,-1,10,15),
                 block(14,54,-1,8,20,15),shaft(18,54,-1,8,15),shaft(18,74,-1,8,15)]:
        s=BRepAlgoAPI_Cut(s,tool).Shape()
    u=ShapeUpgrade_UnifySameDomain(s,True,True,False);u.Build()
    return [u.Shape(),*pins,*washers]

def export(file,items):
    if file.exists():raise FileExistsError(file.name)
    b=BRep_Builder();c=TopoDS_Compound();b.MakeCompound(c)
    for x in items:b.Add(c,x)
    if not BRepCheck_Analyzer(c).IsValid():raise ValueError('broken test fixture')
    w=STEPControl_Writer()
    if w.Transfer(c,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(file.resolve()))!=IFSelect_RetDone:raise ValueError('STEP write')
if __name__=='__main__':
    dst=Path(sys.argv[1]);dst.mkdir(exist_ok=False,parents=True)
    bodies=fixture();export(dst/'fixture.step',bodies);export(dst/'base.step',bodies[:1])
