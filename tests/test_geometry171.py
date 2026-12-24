"""No generator used. Projection coordinates for this control are hand-defined."""
import sys,tempfile,unittest
from pathlib import Path
import ezdxf
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopoDS import TopoDS_Compound
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from geometry171check import verify


ORIGINS=[[153,205],[153,124],[102,205]]


def step_model(target):
    # Base, repeated hollow bushes and headed pins. The R5 edge under each head
    # is physically present but hidden, coincident with both bore and pin.
    def cyl(x,r,z,t):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,30,z),gp_Dir(0,0,1)),r,t).Shape()
    plate=BRepPrimAPI_MakeBox(100,60,10).Shape()
    compound=TopoDS_Compound();b=BRep_Builder();b.MakeCompound(compound)
    for x in (20,80):
        plate=BRepAlgoAPI_Cut(plate,cyl(x,5,-1,12)).Shape()
        b.Add(compound,BRepAlgoAPI_Cut(cyl(x,11,10,12),cyl(x,5,9,14)).Shape())
        b.Add(compound,BRepAlgoAPI_Fuse(cyl(x,5,0,22),cyl(x,7,22,4)).Shape())
    b.Add(compound,plate)
    writer=STEPControl_Writer()
    assert writer.Transfer(compound,STEPControl_AsIs)==IFSelect_RetDone
    assert writer.Write(str(target))==IFSelect_RetDone


def control(factor=1):
    doc=ezdxf.new('R2013',units=4 if factor==1 else 1);m=doc.modelspace()
    for j in (1,2,3):
        for end in ('','-HID'):doc.layers.add('V0'+str(j)+end)
    def xy(i,a,b):
        ox,oy=ORIGINS[i]
        return ((a+ox)/factor,(b+oy)/factor)
    m.add_lwpolyline([xy(0,x,y) for x,y in ((0,0),(100,0),(100,60),(0,60))],
                     close=True,dxfattribs={'layer':'V01'})
    for x in (20,80):
        for r in (11,7,5):
            m.add_circle(xy(0,x,30),r/factor,dxfattribs={'layer':'V01-HID' if r==5 else 'V01'})
    for i,span,points in ((1,100,[20,80]),(2,60,[30])):
        def q(u,z):return xy(i,u,-z) if i==1 else xy(i,-z,u)
        def line(a,b,hidden=False):
            m.add_line(q(*a),q(*b),dxfattribs={'layer':'V0'+str(i+1)+('-HID' if hidden else '')})
        for z in (0,10):line((0,z),(span,z))
        for u in (0,span):line((u,0),(u,10))
        for u in points:
            for r,z,w in [(11,10,22),(7,22,26)]:
                line((u-r,w),(u+r,w))
                for x in (u-r,u+r):line((x,z),(x,w))
            for x in (u-5,u+5):line((x,0),(x,22),True)
    return doc


class Geometry171(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.step=Path(cls.tmp.name)/'control.step';step_model(cls.step)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_control(self):
        for f in (1,25.4):
            row=verify(self.step,control(f),ORIGINS,f)
            self.assertEqual((row['solids'],row['rounds'],row['hidden_rounds']),(5,4,2))
            self.assertFalse(row['approved'])

    def test_duplicate_hidden_round(self):
        doc=control();m=doc.modelspace()
        m.add_entity(m.query('CIRCLE[layer=="V01-HID"]')[0].copy())
        with self.assertRaisesRegex(ValueError,'DUPLICATE_ROUND'):verify(self.step,doc,ORIGINS,1)

    def test_hidden_gap(self):
        doc=control();e=doc.modelspace().query('LINE[layer=="V02-HID"]')[0]
        e.dxf.end=e.dxf.end+(e.dxf.start-e.dxf.end).normalize(.147)
        with self.assertRaisesRegex(ValueError,'V02 missing_mm'):verify(self.step,doc,ORIGINS,1)

    def test_visible_gap(self):
        doc=control();m=doc.modelspace()
        m.delete_entity(m.query('LINE[layer=="V03"]')[1])
        with self.assertRaisesRegex(ValueError,'V03 missing_mm'):verify(self.step,doc,ORIGINS,1)

    def test_reversed_equivalent_and_partial_duplicate(self):
        doc=control();m=doc.modelspace();e=m.query('LINE[layer=="V03-HID"]')[0]
        e.dxf.start,e.dxf.end=e.dxf.end,e.dxf.start
        self.assertEqual(verify(self.step,doc,ORIGINS,1)['status'],'REVIEW')
        m.add_line(e.dxf.start,(e.dxf.start+e.dxf.end)/2,dxfattribs={'layer':'V03-HID'})
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):verify(self.step,doc,ORIGINS,1)

    def test_split_hidden_round_and_wrong_sweep(self):
        doc=control();m=doc.modelspace();e=m.query('CIRCLE[layer=="V01-HID"]')[0]
        for start in (90,270):arc=m.add_arc(e.dxf.center,5,start,(start+180)%360,dxfattribs={'layer':'V01-HID'})
        m.delete_entity(e)
        self.assertEqual(verify(self.step,doc,ORIGINS,1)['hidden_rounds'],3)
        arc.dxf.start_angle,arc.dxf.end_angle=arc.dxf.end_angle,arc.dxf.start_angle
        with self.assertRaisesRegex(ValueError,'DUPLICATE_ROUND'):verify(self.step,doc,ORIGINS,1)

    def test_bulged_polyline(self):
        doc=control();m=doc.modelspace();e=m.query('CIRCLE[layer=="V01-HID"]')[0]
        x,y=e.dxf.center.x,e.dxf.center.y
        m.add_lwpolyline([(x-5,y,-1),(x+5,y,-1)],format='xyb',close=True,dxfattribs={'layer':'V01-HID'})
        m.delete_entity(e)
        self.assertEqual(verify(self.step,doc,ORIGINS,1)['hidden_rounds'],3)

    def test_subtolerance_overprint(self):
        doc=control();m=doc.modelspace();e=m.query('LINE[layer=="V03-HID"]')[0].copy()
        e.translate(0.,.000001,0.);m.add_entity(e)
        with self.assertRaisesRegex(ValueError,'OVERPRINT'):verify(self.step,doc,ORIGINS,1)

    def test_hidden_as_visible(self):
        doc=control();e=doc.modelspace().query('CIRCLE[layer=="V01-HID"]')[1]
        e.dxf.layer='V01'
        with self.assertRaisesRegex(ValueError,'EXTRA_VIEW'):verify(self.step,doc,ORIGINS,1)

    def test_shifted_layout(self):
        origins=[list(q) for q in ORIGINS];origins[2][0]+=.01
        with self.assertRaisesRegex(ValueError,'V03 missing_mm'):verify(self.step,control(),origins,1)

    def test_disabled_hidden_layer(self):
        doc=control();doc.layers.get('V03-HID').off()
        with self.assertRaisesRegex(ValueError,'OVERRIDE'):verify(self.step,doc,ORIGINS,1)

    def test_hidden_equivalent_count_substitution(self):
        doc=control();m=doc.modelspace();lines=m.query('LINE[layer=="V02-HID"]')
        m.delete_entity(lines[0]);m.add_entity(lines[1].copy())
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):verify(self.step,doc,ORIGINS,1)

    def test_unavailable_source(self):
        with self.assertRaisesRegex(ValueError,'UNREADABLE'):verify(self.step.with_suffix('.absent'),control(),ORIGINS,1)

    def test_unit_mismatch(self):
        with self.assertRaisesRegex(ValueError,'UNITS'):verify(self.step,control(25.4),ORIGINS,1)


if __name__=='__main__':unittest.main()
