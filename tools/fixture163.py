"""New combined straight and tilted through-bores with a skewed chamfer-free entry."""
from pathlib import Path
import sys,math,json
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone


def create(target,angle=30.,azimuth=0.):
    a=math.radians(angle);b=math.radians(azimuth)
    block=BRepPrimAPI_MakeBox(100.,60.,20.).Shape()
    direction=(math.sin(a)*math.cos(b),math.sin(a)*math.sin(b),math.cos(a))
    tilted=[x-10*v for x,v in zip((30.,30.,0.),direction)]
    for start,axis,diameter in [(tilted,direction,10.),((79.,18.,-8.),(0.,0.,1.),8.)]:
        tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start),gp_Dir(*axis)),diameter/2,65.).Shape()
        block=BRepAlgoAPI_Cut(block,tool).Shape()
    w=STEPControl_Writer()
    if w.Transfer(block,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(target))!=IFSelect_RetDone:
        raise ValueError('STEP_EXPORT')
    return direction


if __name__=='__main__':
    root=Path(sys.argv[1]);root.mkdir(exist_ok=False)
    for i,(tilt,az) in enumerate([(30,0),(26,32),(23,59),(19,116),(37,-31),(33,9),(11,171)]):
        name=['CN','ISO','EN','DE','UK','US','JP'][i];v=create(root/(name+'.step'),tilt,az)
        (root/(name+'.json')).write_text(json.dumps(dict(size=[100,60,20],centre=[30,30,0],axis=v,tilt=tilt,az=az,diameter=10.,straight=[79,18,8])),'utf8')
