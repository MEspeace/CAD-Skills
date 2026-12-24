"""Regression cases independent of the local sample bundle."""
from pathlib import Path
import unittest,sys,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
import numpy as np
import shapely as sh
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepClass3d import BRepClass3d_SolidClassifier as Classify
from probe153 import gauge,outcome,intersection,volume
from clash153 import traits,audit
from secondary153 import inscribed,circle_check
from node153 import crop
from layer153 import split

def drill(r,z,h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0.,0.,z),gp_Dir(0,0,1)),r,h).Shape()
def blank(x=-10.):
    return BRepPrimAPI_MakeBox(gp_Pnt(x,-10.,0.),20.,20.,10.).Shape()
def minus(a,b):return BRepAlgoAPI_Cut(a,b).Shape()
def passage(part,lo=0.,hi=10.,d=3.998):
    return outcome(dict(sweep=gauge(part,2,[0.,0.],d,-.5,10.5),zone_mm=[lo,hi]))

class Checks(unittest.TestCase):
    def test_breakthrough(self):
        self.assertEqual(passage(minus(blank(),drill(2.,-1.,12.))),'PASS')
    def test_thin_web(self):
        part=minus(minus(blank(),drill(2.,-1.,5.999)),drill(2.,5.001,6.))
        self.assertEqual(passage(part),'RESTRICTED')
    def test_two_sides(self):
        self.assertEqual(passage(minus(blank(),drill(2.,-1.,5.)),0.,4.),'FROM -')
        self.assertEqual(passage(minus(blank(),drill(2.,6.,5.)),6.,10.),'FROM +')
    def test_large_end_blocked(self):
        part=minus(minus(blank(),drill(2.,-1.,12.)),drill(3.,6.,6.))
        self.assertEqual(passage(part),'PASS')
        self.assertEqual(passage(part,d=5.998),'RESTRICTED')
    def test_slot(self):
        part=minus(blank(-.1),drill(2.,-1.,12.))
        self.assertEqual(passage(part),'PASS')
        result=circle_check(Classify(part),2,np.array([0.,0.]),dict(lo=0.,hi=10.,diameter=4.,id='S'))
        self.assertFalse(result['full_at_sample'])
    def test_radial_common(self):
        shaft=drill(2.,0.,10.);sleeve=minus(blank(),drill(1.65,-1.,12.))
        shared=intersection(shaft,sleeve);category,_,info=traits(shared)
        self.assertEqual(category,'COAXIAL')
        self.assertAlmostEqual(info[0]['radial_mm'],.35)
        self.assertAlmostEqual(volume(shared),np.pi*(4.-1.65**2)*10,5)
    def test_internal_points(self):
        a=Classify(blank());b=Classify(blank(9.98))
        w=inscribed(a,b,[[9.98,0.,3.],[10.,1.,4.]])
        self.assertEqual(w['inside_count'],7)
    def test_contact_only(self):
        self.assertAlmostEqual(volume(intersection(blank(),blank(10.))),0.)
    def test_partial_overlap_record(self):
        with self.assertRaisesRegex(ValueError,'UNLISTED'):
            audit(dict(pairs=[dict(relation='overlap')],intrusions=[]))
    def test_missing_cut(self):
        g={5:[np.array([[0.,0.],[5.,5.]])]}
        with self.assertRaises(ValueError):crop(g,{},[0.,0.,6.,6.],'CUT',[5])
    def test_crop_id_swap(self):
        g=[np.array([[0.,0.],[5.,5.]])]
        with self.assertRaises(ValueError):crop({1:g},{2:g},[0,0,6,6],'CUT',[1])
    def test_reversed_stack(self):
        m=sh.box(0,0,200,300)
        self.assertEqual([q.area for q in split(m,[200,120,0],[0,0,200,300])],[24000,36000])
    def test_shift_stack(self):
        with self.assertRaisesRegex(ValueError,'LAYER_COVERAGE'):
            split(sh.box(0,0,200,300),[1,101,201],[0,0,200,300])
    def test_leave_air_unhatched(self):
        from layer153 import air_layer
        self.assertTrue(air_layer({'material':' Air Space '}))
        self.assertTrue(air_layer({'material':'空气层'}))
        self.assertFalse(air_layer({'material':'air entrained concrete'}))
    def test_dont_fill_notch(self):
        wall=sh.box(0,0,200,300).difference(sh.box(0,0,50,20))
        self.assertEqual(sum(p.area for p in split(wall,[0,30,50,200],[0,0,200,300])),59000)
if __name__=='__main__':unittest.main()
