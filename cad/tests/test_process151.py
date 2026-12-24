"""Source-level safeguards using synthetic stock, instances and cut geometry."""
import sys,tempfile,unittest,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
import numpy as np
import ezdxf
import shapely as sh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from machining151 import material_test,check_register
from assembly151 import interfaces
from construction151 import transect,register,check_building
from draft_sources import floorplan
from draft_sheet import Page
from witness151 import check_links
from detail151 import placement
from draft151 import run
from native14 import read

def stock(z):
    b=BRepPrimAPI_MakeBox(40.,40.,30.).Shape()
    tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(15.,16.,z),gp_Dir(0,0,1)),5.,35.).Shape()
    return BRepAlgoAPI_Cut(b,tool).Shape()

class Checks(unittest.TestCase):
    def test_ray_open(self):
        a,b=material_test(stock(-1.),np.array([15.,16.,0.]),2)
        self.assertFalse(a or b)
    def test_ray_floor(self):
        a,b=material_test(stock(19.),np.array([15.,16.,0.]),2)
        self.assertEqual(len(a),1)
        self.assertAlmostEqual(a[0][1]-a[0][0],19.)
    def test_close_through_not_clear(self):
        a,b=material_test(stock(-1.),np.array([20.05,16.,0.]),2)
        self.assertTrue(a)
    def test_seat_gap_and_volume(self):
        a=BRepPrimAPI_MakeBox(10.,10.,10.).Shape()
        def second(x):return BRepPrimAPI_MakeBox(gp_Pnt(x,0.,0.),3.,3.,3.).Shape()
        self.assertEqual(interfaces([a,second(10.)])[0]['relation'],'touch candidate')
        self.assertAlmostEqual(interfaces([a,second(10.2)])[0]['gap_mm'],.2)
        self.assertAlmostEqual(interfaces([a,second(9.)])[0]['common_mm3'],9.)
    def test_grouped_by_definition(self):
        r=dict(occurrences=[dict(item=i,code='P1',subsolid=1,product='A',path=[dict(label=str(i))]) for i in (1,2)],
          quantities={'P1':2},pairs=[dict(a=1,b=2,relation='separated',gap_mm=3.,points_mm=[[0,0,0],[3,0,0]])],contacts={'separated':1})
        check_links(r)
        r['occurrences'][1]['product']='B'
        with self.assertRaisesRegex(ValueError,'ALIAS'):check_links(r)
    def test_explode(self):
        parts=[dict(paths=[np.array([[0.,0.],[18.,12.]])]) for i in range(7)]
        c,s=placement(parts)
        for i,p in enumerate(c):
            for j,q in enumerate(c[:i]):
                self.assertTrue(np.any(abs(p-q)>(s[i]+s[j])/2))
    def test_transfer_chain(self):
        wall=sh.MultiLineString([[(i,0),(i,10)] for i in (0,1,17,18,33.3333,36)])
        chain=transect(wall,0)
        self.assertAlmostEqual(sum(chain['intervals_mm']),36.)
        chain['intervals_mm'][1]-=.2
        with self.assertRaisesRegex(ValueError,'CHAIN'):check_building(dict(chains=[chain],openings=[]))
    def test_source_handles_after_reorder(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'input.dxf'
            d=ezdxf.new('R2018',units=4);m=d.modelspace()
            for l in ['A-WALL','A-GLAZ','A-DOOR']:d.layers.add(l)
            for i in range(2):
                q=100+i*1400
                m.add_lwpolyline([(0,q),(4100,q),(4100,q+150),(0,q+150)],close=True,dxfattribs={'layer':'A-WALL'})
                for y in [q,q+75,q+150]:
                    m.add_line((200,y),(1000+i*200,y),dxfattribs={'layer':'A-GLAZ'})
                m.add_arc((3000,q),820,0,90,dxfattribs={'layer':'A-DOOR'})
            for x in (0,3850):
                m.add_lwpolyline([(x,0),(x+110,0),(x+110,2300),(x,2300)],close=True,dxfattribs={'layer':'A-WALL'})
            d.saveas(path)
            views,meta=floorplan(path)
            r=register(path,meta,views)
            windows=[q for q in r['openings'] if q['kind']=='W']
            self.assertEqual(sorted(q['width_mm'] for q in windows),[800.,1000.])
            for t in windows:
                for h in t['source'].split(','):
                    e=d.entitydb[h]
                    self.assertEqual(t['width_mm'],e.dxf.start.distance(e.dxf.end))
    def test_metric_and_inch_rounding(self):
        p=Page('US-M','T',2.,dict(sha256='D'),'TEST',1)
        self.assertEqual(p.number(-.00001),'0')
        self.assertEqual(p.number(25.4),'1')
        self.assertEqual(p.number(25.4/8),'0.125')
    def test_no_fake_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'bad'
            r=run('test.ifc',p,'CN-M')
            self.assertFalse(r['certified'])
            self.assertEqual(read(p/'status.json')['status'],'HOLD')
if __name__=='__main__':unittest.main()
