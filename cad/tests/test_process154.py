"""Small analytic geometry, process and project alignment tests."""
from pathlib import Path
import sys,unittest,copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from route154 import directions,cover,annulus
from coord154 import compatible,measure,seam,anchorage
from fit154 import mate
from tool154 import validate,evaluate
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

def job(i,options):
    return dict(id=i,entry=options,reach_mm={c:1.+j for j,c in enumerate(options)})
def rect(k,p,q):
    return dict(key=k,shape=BRepPrimAPI_MakeBox(gp_Pnt(*p),gp_Pnt(*q)).Shape(),valid=True,box=np.array([p,q],float))
def anchor_frame():
    m=np.eye(4);n=m.copy();n[0,3]=100.
    return dict(buildings=['main'],project='sample',refs=dict(a=m.tolist(),b=n.tolist()))
class Plan(unittest.TestCase):
    def test_opposed(self):
        ob=[[10.,20.]]
        self.assertEqual(directions(0,10,ob),['-'])
        self.assertEqual(directions(20,30,ob),['+'])
        self.assertEqual(len(cover([job('a',['X-']),job('b',['X+']),job('c',['X-','X+'])])[0]),2)
    def test_internal_groove(self):
        self.assertEqual(directions(10,20,[[0,10],[20,30]]),[])
    def test_thin_membrane(self):
        self.assertEqual(directions(0,15,[[10,10.002]]),[])
    def test_setup_global(self):
        self.assertEqual(cover([job('a',['Y-','Y+']),job('b',['Y+']),job('c',[])])[0],['Y+'])
    def test_axis(self):
        with self.assertRaises(ValueError):cover([job('a',['A+'])])
    def test_empty(self):
        self.assertEqual(cover([job('a',[])]),([],{}))
    def test_shoulders(self):
        self.assertTrue(annulus(dict(lo=0,hi=3,diameter=5),dict(lo=3,hi=7,diameter=3)))
        self.assertFalse(annulus(dict(lo=0,hi=3,diameter=5),dict(lo=3.1,hi=7,diameter=3)))
    def test_assembly(self):
        a=dict(axis=[1,0,0],origin=[0,0,0],interval=[1,10],inside=True,radius_mm=5,face=1,sweep=6.2831853)
        b=dict(a,axis=[-1,0,0],inside=False,radius_mm=5.1)
        self.assertAlmostEqual(mate(a,b)['delta_mm'],-.2)
        self.assertIsNone(mate(a,dict(b,origin=[0,.03,0])))
        self.assertIsNone(mate(a,dict(b,interval=[11,12])))
    def test_tool_unit(self):
        with self.assertRaises(ValueError):validate(dict(unit='in',tools=[{}]))
    def test_holder(self):
        j=dict(id='H',axis='Z',entry=['Z+'],d_mm=5.,hi_mm=1.,lo_mm=0.,action='PILOT',sequence=1)
        tool=dict(id='A',diameter=5.,cut_length=1.,stickout=1.,holder_d=20.,clearance=.1,actions=['PILOT'],shank_d=5.)
        b=rect('b',[6.,0.,2.],[7.,2.,4.])
        hit=evaluate(j,[0.,0.],tool,'Z+',b['shape'],b['box'])
        self.assertEqual(hit['rejected'],['HOLDER'])
        clear=evaluate(j,[0.,0.],dict(tool,stickout=9.),'Z+',b['shape'],b['box'])
        self.assertFalse(clear['rejected'])

class Details(unittest.TestCase):
    def setUp(self):
        self.a=rect('left',[0.,0.,0.],[1000.,600.,4.]);self.basis=dict(axis='X',lap_mm=80.)
    def slide(self,x):
        return seam(self.a,rect('right',[x,0.,4.],[2000.,600.,8.]),self.basis)
    def test_lap(self):
        result=self.slide(900.)
        self.assertEqual(result['finding'],'SPAN MET')
        self.assertAlmostEqual(result['face_area_mm2'],60000.)
        self.assertEqual(result['watertight'],'UNASSESSED')
    def test_short(self):
        self.assertEqual(self.slide(960.)['finding'],'SHORT')
    def test_air_gap(self):
        self.assertEqual(self.slide(1002.)['finding'],'OPEN GAP')
        self.assertAlmostEqual(self.slide(1002.)['distance_mm'],2.)
    def test_butt(self):
        b=rect('end',[1000.,0.,0.],[1200.,600.,4.])
        self.assertEqual(seam(self.a,b,self.basis)['lap_span_mm'],0.)
    def test_overlap(self):
        b=rect('b',[910.,0.,0.],[1200.,600.,4.])
        self.assertEqual(seam(self.a,b,self.basis)['finding'],'INTERSECT')
    def test_unclosed(self):
        self.a['valid']=False
        self.assertEqual(self.slide(900.)['finding'],'UNKNOWN')
    def test_penetration(self):
        p=rect('p',[10.,10.,-5.],[20.,20.,25.])
        a=anchorage(p,[self.a],[])
        self.assertAlmostEqual(a['host_span_mm'],4.)
        self.assertIsNone(a['bar_gap_mm']);self.assertFalse(a['approved'])
    def test_frame(self):
        a=anchor_frame();compatible(a,a)
        b=copy.deepcopy(a);b['refs']['a'][0][-1]+=.1
        with self.assertRaisesRegex(ValueError,'FRAME'):compatible(a,b)
    def test_unrelated(self):
        a=anchor_frame()
        with self.assertRaisesRegex(ValueError,'PROJECT'):compatible(a,dict(a,project='foreign'))
        with self.assertRaisesRegex(ValueError,'MARKERS'):compatible(a,dict(a,refs={}))
if __name__=='__main__':unittest.main()
