"""Self-contained 1.5.0 fixtures, with no project geometry or native CAD launch."""
from pathlib import Path
import sys,tempfile,unittest
import ezdxf,numpy as np
import shapely as sh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from draft_sources import compare,floorplan,features,projected,wire_cut,bores
from draft_sheet import scale_for,Page,architectural
from draft_check import pair_paths,check_geometry,collision_report
from draft150 import run
from native14 import read
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeSphere
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir

def plate():
    p=BRepPrimAPI_MakeBox(65.,40.,10.).Shape()
    tube=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(23,20,-1),gp_Dir(0,0,1)),4.,12.).Shape()
    return BRepAlgoAPI_Cut(p,tube).Shape()

class SourceTests(unittest.TestCase):
    def test_hole(self):
        rows=features(bores(plate()),np.eye(3))
        self.assertEqual(len(rows),1)
        t=rows[0]
        self.assertEqual(t['diameter'],8.)
        self.assertEqual(t['uv'],[23.,20.])
        self.assertEqual(t['axial_span'],10.)
    def test_wire_section(self):
        rings,r=wire_cut(plate(),np.eye(3),20.)
        self.assertAlmostEqual(r['drawn_mm2'],570.,places=4)
        self.assertEqual(len(rings),2)
    def test_ball_without_sharp_edges(self):
        s=BRepPrimAPI_MakeSphere(12.).Shape()
        result=projected(s,np.eye(3)[2],np.eye(3)[0],'sphere')
        self.assertAlmostEqual(result['proof']['actual_mm'],24*np.pi,places=1)
        self.assertGreater(result['proof']['section_samples']['endpoints'],15)
    def test_missing_arc(self):
        ref=sh.LineString([(0,0),(10,0),(10,12)])
        with self.assertRaisesRegex(ValueError,'OUTLINE'):
            compare(ref,sh.LineString([(0,0),(10,0)]),.01,'gap')
    def test_replacement_not_count(self):
        a=np.array([[0.,0.],[1.,0.]])
        b=a+[0,.001]
        self.assertEqual(pair_paths([a,b],[b[::-1],a],'test'),0)
        with self.assertRaisesRegex(ValueError,'UNMATCHED'):
            pair_paths([a,b],[a,a],'test')
    def test_dimension_text_collisions(self):
        m=[dict(kind='TEXT',box=[40,50,55,53],text='A'),dict(kind='DIM',boxes=[[54,50,60,53]],values=['6'])]
        p=dict(native=dict(scale=1),views=[])
        self.assertTrue(collision_report(m,p)['intersections'])
    def test_scale(self):
        p=Page('US-M','T',1.5,dict(sha256='abc'),'TEST',1)
        p.schedule('B',['ITEM','QTY'],[['1','1']],[60,36])
        self.assertTrue(np.allclose(p.native['table'],np.array([312,251])*1.5/25.4))
        self.assertEqual(p.number(19.05),'0.75')
        self.assertEqual(scale_for(83,'US-A'),96)
    def test_unsupported_or_unknown(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'a.dxf'
            doc=ezdxf.new(units=0);doc.modelspace().add_line((1,1),(4,2));doc.saveas(path)
            with self.assertRaisesRegex(ValueError,'units'):floorplan(path)
            doc.units=4
            doc.layers.add('HIDDEN-PLAN')
            doc.layers.get('HIDDEN-PLAN').off()
            doc.modelspace().add_line((1,2),(4,2),dxfattribs={'layer':'HIDDEN-PLAN'})
            doc.saveas(path)
            with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):floorplan(path)
    def test_dxf_pipeline(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'plan.dxf';out=Path(t)/'new'
            d=ezdxf.new('R2018',units=4);d.layers.add('A-WALL')
            for i in range(4):
                d.modelspace().add_lwpolyline([(0,i*3000),(16000,i*3000),(16000,i*3000+180),(0,i*3000+180)],close=True,dxfattribs={'layer':'A-WALL'})
            d.saveas(path)
            r=run(path,out,'US-A')
            self.assertEqual(r['status'],'DXF_REVIEW',r.get('reason'))
            q=read(out/'1/proof.json')
            doc=ezdxf.readfile(out/'1/draft.dxf')
            self.assertEqual(check_geometry(q,doc)['total'],4)
            doc.layers.get('V01-A-WALL').off()
            with self.assertRaisesRegex(ValueError,'HIDDEN'):check_geometry(q,doc)
            with self.assertRaises(FileExistsError):run(path,out,'US-A')
    def test_profile(self):
        with tempfile.TemporaryDirectory() as d:
            r=run('a.step',Path(d)/'out','JP-A')
            self.assertEqual(r['status'],'HOLD')
            self.assertEqual(r['reason'],'PROFILE_SOURCE_MISMATCH')

if __name__=='__main__':unittest.main()
