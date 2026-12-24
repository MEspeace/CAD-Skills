"""Create two synthetic test inputs. Never use the test tolerances for production."""
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
from OCP.IFSelect import IFSelect_RetDone
import json,sys
from pathlib import Path
def generate(root):
    root.mkdir(exist_ok=False,parents=True)
    model=BRepPrimAPI_MakeBox(gp_Pnt(0,-15,0),100,50,18).Shape()
    for x,y,r in [(20,0,5),(70,20,6),(50,10,4)]:
        tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,-1),gp_Dir(0,0,1)),r,20).Shape()
        model=BRepAlgoAPI_Cut(model,tool).Shape()
    w=STEPControl_Writer()
    if w.Transfer(model,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(root/'plate.step'))!=IFSelect_RetDone:raise ValueError('STEP export failed')
    route=dict(kind='offset',axes=[[1,0,0],[0,1,0],[0,0,1]],path=[[-5,0],[40,0],[40,20],[105,20]])
    spec=dict(name='Synthetic bracket',number='TEST-14',revision='A',route=route,note='TEST ONLY   /   SOFTWARE VERIFICATION',datums={'A':[0,13]},gdt=[
        dict(kind='perpendicularity',value_mm=.02,target='right face',basis='software trial only',point_mm=[100,6],datums=['A'])])
    (root/'spec.json').write_text(json.dumps(spec,indent=2),'utf8')
if __name__=='__main__':generate(Path(sys.argv[1]))
