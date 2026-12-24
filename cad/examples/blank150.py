"""Generate original, dimension-driven test inputs from a blank workspace."""
from pathlib import Path
import sys,math

def fixture(file,width=132.,height=84.,thickness=18.,pitch_x=96.,pitch_y=56.,bore=9.,seat=16.,depth=6.):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
    from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
    if not (0<bore<seat<min(width-pitch_x,height-pitch_y) and 0<depth<thickness and pitch_x>62 and pitch_y>42):
        raise ValueError('feature clearance')
    solid=BRepPrimAPI_MakeBox(width,height,thickness).Shape()
    def hole(x,y,d,z=0):
        nonlocal solid
        axis=gp_Ax2(gp_Pnt(x,y,z if z else -1.),gp_Dir(0,0,1))
        tool=BRepPrimAPI_MakeCylinder(axis,d/2,thickness+2.).Shape()
        solid=BRepAlgoAPI_Cut(solid,tool).Shape()
    for i in [-1,1]:
        for j in [-1,1]:
            x=(width+i*pitch_x)/2;y=(height+j*pitch_y)/2
            hole(x,y,bore)
            hole(x,y,seat,thickness-depth)
    hole(width/2,height/2,26.)
    hole(width/2,height/2,40.,thickness-4.)
    pocket=BRepPrimAPI_MakeBox(gp_Pnt(width-10.,height/2-6.,-1.),12.,12.,thickness+2.).Shape()
    solid=BRepAlgoAPI_Cut(solid,pocket).Shape()
    a=STEPControl_Writer();a.Transfer(solid,STEPControl_AsIs);a.Write(str(file))
    if not file.is_file():raise RuntimeError('STEP writer')

def plan(file):
    import ezdxf
    doc=ezdxf.new('R2018',units=4);m=doc.modelspace()
    for name in ('A-WALL','A-GLAZ','A-DOOR','A-FLOR-STRS','A-FURN'):
        doc.layers.add(name)
    def line(p,q,layer):
        m.add_line(p,q,dxfattribs={'layer':layer})
    def box(x,y,X,Y,layer='A-WALL'):
        m.add_lwpolyline([(x,y),(X,y),(X,Y),(x,Y)],close=True,dxfattribs={'layer':layer})
    for a,b in [(0,1700),(3500,6000),(7100,9000),(11000,13200)]:box(a,0,b,240)
    for a,b in [(1700,3500),(9000,11000)]:
        for y in (40,120,200):line((a,y),(b,y),'A-GLAZ')
    for a,b in [(0,2000),(4200,9000),(11200,13200)]:box(a,8160,b,8400)
    for a,b in [(2000,4200),(9000,11200)]:
        for y in (8200,8280,8360):line((a,y),(b,y),'A-GLAZ')
    box(0,240,240,8160);box(12960,240,13200,8160)
    for a in [5040,8040]:
        box(a,240,a+160,2500);box(a,3400,a+160,8160)
        x=a+160
        line((x,2500),(x+900,2500),'A-DOOR')
        m.add_arc((x,2500),900,0,90,dxfattribs={'layer':'A-DOOR'})
    line((6000,240),(6000,1340),'A-DOOR')
    m.add_arc((6000,240),1100,0,90,dxfattribs={'layer':'A-DOOR'})
    for j in range(13):line((5500,4300+j*275),(7750,4300+j*275),'A-FLOR-STRS')
    for x in (5500,6625,7750):line((x,4300),(x,7600),'A-FLOR-STRS')
    for x in [800,9470]:
        box(x,5800,x+2500,7600,'A-FURN')
        box(x+200,6900,x+1100,7350,'A-FURN')
        box(x+1400,6900,x+2300,7350,'A-FURN')
    doc.saveas(file)

if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False,parents=True)
    fixture(out/'fixture.step')
    plan(out/'studio.dxf')
