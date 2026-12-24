"""Drawing-visible constraints, ambiguous evidence and material-cut regression."""
from pathlib import Path
import unittest,sys,tempfile
import ezdxf,numpy as np,shapely as sh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from intent_marks import circles_and_cut,Hold
from intent_review import placements,evaluate
from section_intent import step_cut
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir

def sheet():
    doc=ezdxf.new('R2018',setup=True,units=4);m=doc.modelspace()
    def dimension(p,q,b,axis=0):
        m.add_linear_dim(base=b,p1=p,p2=q,angle=axis,override={'dimlfac':1.,'dimdec':2,'dimdsep':46}).render()
    dimension((5,50),(21,58),(10,45));dimension((21,58),(41,50),(30,45))
    for x,y in [(5,50),(85,50),(5,5)]:
        dimension((x,y),(x+36,y),(x, y-10))
        dimension((x,y),(x,y+20),(x-3,y),90)
    def text(s,p):return m.add_text(s,height=2).set_placement(p)
    text('A',(31,58));text('DETAIL A  2X',(76,27))
    text('SECTION B-B',(1,30))
    m.add_circle((21,58),5);m.add_circle((93,12),10)
    m.add_line((26,58),(30,58))
    m.add_line((0,60),(46,60))
    for x in [0,46]:
        text('B',(x,54))
        m.add_lwpolyline([(x,60),(x-.6,57),(x+.6,57)],close=True)
    return doc

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.d=sheet();self.m=self.d.modelspace()
    def read(self):return circles_and_cut(self.d)[1]
    def test_visible_evidence(self):
        r=self.read();self.assertTrue(r['source_ring'])
        self.assertEqual(r['centre_mm'],[21,58]);self.assertEqual(r['direction'],1)
        self.assertEqual(r['parts_mm'],[16,20]);self.assertEqual(r['overall_mm'],36)
    def test_source_erased(self):
        self.m.delete_entity(self.m.query('CIRCLE')[0]);self.assertFalse(self.read()['source_ring'])
    def test_missing_dimension(self):
        self.m.delete_entity(self.m.query('DIMENSION')[0])
        with self.assertRaises(Hold):self.read()
    def test_false_override(self):
        self.m.query('DIMENSION')[0].dxf.text='0'
        with self.assertRaises(Hold):self.read()
    def test_stale_dimension(self):
        e=self.m.query('DIMENSION')[0]
        next(a for a in e.get_geometry_block() if a.dxftype() in ('TEXT','MTEXT')).dxf.text='150'
        with self.assertRaisesRegex(Hold,'STALE'):self.read()
    def test_wrong_zoom(self):
        self.m.query('TEXT')[1].dxf.text='DETAIL A 5X'
        with self.assertRaises(Hold):self.read()
    def test_shifted_centre(self):
        self.m.query('CIRCLE')[0].translate(1,0,0)
        with self.assertRaises(Hold):self.read()
    def test_conflicting_index(self):
        self.m.add_mtext('DETAIL A 3X')
        with self.assertRaises(Hold):self.read()
    def test_cut_arrow_direction(self):
        e=self.m.query('LWPOLYLINE')[0]
        e.set_points([(0,60),(-.6,63),(.6,63)])
        with self.assertRaises(Hold):self.read()
    def test_moved_cut(self):
        self.m.query('LINE')[1].translate(0,3,0)
        with self.assertRaises(Hold):self.read()
    def test_elevation_units(self):
        self.m.add_text('PLAN CUT Z = 1.2 m',height=2).set_placement((3,74))
        self.assertEqual(self.read()['level_mm'],1200.)
    def test_two_levels(self):
        for v in [1200,3800]:self.m.add_text('PLAN CUT Z = '+str(v)+' mm',height=2).set_placement((2,74))
        with self.assertRaises(Hold):self.read()
    def test_different_geometry_with_identical_bounds(self):
        box=dict(centre=np.array([5,5]),extent=np.array([10,10]),witness=np.array([[0,0],[10,10],[0,10]]))
        self.assertIsNone(placements(sh.LineString([(0,0),(10,10)]),box,.01))
    def test_no_raw_candidate(self):
        with self.assertRaises(Hold):evaluate(self.d,[])
    def test_box_with_through_hole(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'block.step';writer=STEPControl_Writer()
            a=BRepPrimAPI_MakeBox(40.,22.,16.).Shape()
            tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20,-2,8),gp_Dir(0,1,0)),3.,30.).Shape()
            body=BRepAlgoAPI_Cut(a,tool).Shape()
            writer.Transfer(body,STEPControl_AsIs);writer.Write(str(path))
            g,r=step_cut(path,'XY',11.)
            self.assertEqual(r['solids'],1);self.assertGreaterEqual(r['cells'],2)
            self.assertAlmostEqual(g.length,112+6*np.pi,delta=.01)
if __name__=='__main__':unittest.main()
