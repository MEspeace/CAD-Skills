"""Boundary cases for process advice, section retention and native hatches."""
import unittest,sys,tempfile,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from process152 import shape_code,cones_and_edges
from section152 import assign,axial_exception,section_try,check_section,proposed
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
import numpy as np
import shapely as sh

def tube(a=0.,b=10.,d=5.,access='OPEN'):
    return dict(lo=a,hi=b,kind='cylinder',diameter=d,access=access)
def check(rows,p='void',q='void',cross=False,full=True):
    e=dict(full_wall=full,end_tests=[dict(status=p),dict(status=q)])
    return shape_code(rows,[e for r in rows if r['kind']=='cylinder'],cross)
def rod(start,direction,r=1.):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start),gp_Dir(*direction)),r,25.).Shape()

class Checks(unittest.TestCase):
    def test_open(self):
        self.assertEqual(check([tube()]),(['PLAIN'],'OPEN','BORE'))
    def test_blind(self):
        self.assertEqual(check([tube(access='PLUS')],'solid')[1:],('FLOOR','DEPTH'))
    def test_split(self):
        result=check([tube(),tube(20,30,7)])
        self.assertEqual(result,(['SPLIT'],'CHECK','ALIGN'))
    def test_step(self):
        self.assertEqual(check([tube(),tube(10,15,8)])[2],'SHOULDER')
    def test_groove(self):
        self.assertEqual(check([tube(),tube(10,15,8),tube(15,20)])[2],'RECESS')
    def test_interrupted(self):
        self.assertEqual(check([tube()],full=False)[1],'CHECK')
    def test_cone(self):
        self.assertEqual(check([tube(),dict(lo=10,hi=12,kind='cone',d0=5.,d1=9.)])[2],'CONE SEAT')
    def test_shared_edges_only(self):
        stock=BRepPrimAPI_MakeBox(20.,20.,20.).Shape()
        a=BRepAlgoAPI_Cut(stock,rod((10.,10.,-1.),(0.,0.,1.),2.)).Shape()
        for y,hit in [(4.,False),(10.,True)]:
            b=BRepAlgoAPI_Cut(a,rod((-1.,y,10.),(1.,0.,0.))).Shape()
            _,edges=cones_and_edges(b)
            self.assertEqual(bool(edges),hit)
    def test_longitudinal(self):
        body=rod((0.,0.,0.),(1.,0.,0.))
        self.assertAlmostEqual(axial_exception(body,np.eye(3)[1],0.)['radius_mm'],1.)
        for v,y in [(np.eye(3)[0],5.),(np.eye(3)[1],.5)]:
            with self.assertRaises(ValueError):axial_exception(body,v,y)
    def test_graph(self):
        s,n=assign({1:sh.box(0,0,1,1),2:sh.box(1,0,2,1),3:sh.box(0,1,2,2)})
        self.assertEqual(len(set(s.values())),3)
    def test_plane(self):
        boxes=np.array([[[0.,0.,0.],[4.,4.,3.]],[[4.,0.,0.],[8.,4.,3.]]])
        self.assertFalse(proposed(boxes,dict(normal='Y',mm=9.)))
        self.assertEqual(proposed(boxes,dict(normal='Y',mm=2.))[0][2],2.)
    def test_material(self):
        boxes=np.array([[[0.,0.,0.],[4.,4.,3.]],[[4.,0.,0.],[8.,4.,3.]],[[2.,5.,3.],[6.,6.,5.]]])
        solids=[BRepPrimAPI_MakeBox(gp_Pnt(*lo),gp_Pnt(*hi)).Shape() for lo,hi in boxes]
        c=section_try(solids,boxes,[{'code':str(i)} for i in range(3)],np.eye(3),2.)['proof']
        self.assertTrue(check_section(c))
        self.assertAlmostEqual(c['area_mm2'],24.)
        self.assertGreater(c['behind_mm'],0)
        c['objects'][0]['hatch']=c['objects'][1]['hatch']
        with self.assertRaisesRegex(ValueError,'HATCH_CONFLICT'):check_section(c)
if __name__=='__main__':unittest.main()
