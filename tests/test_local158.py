"""Analytic local view controls. No native applications or project files needed."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import shapely as sh
import numpy as np
from focus158 import wave,clip
from audit158 import check_window,same
from layout158 import choose

class DetailTests(unittest.TestCase):
    def setUp(self):
        self.ctx=dict(bands=[[0,5,1],[5,10,3]],levels=[1,3],ext=np.array([[0,0],[10,10]]))
        self.d=dict(window=[1,1,4,4],width=3,height=3,leg=1,level=1,model_center=[2.5,2.5],mode='LOCAL CUT',
                    wave=list(wave(2.5,2.5,1.,1.).exterior.coords))

    def test_local(self):
        box,g=check_window(self.ctx,self.d)
        self.assertTrue(box.contains(g))
    def test_wrong_depth_even_when_aligned(self):
        with self.assertRaisesRegex(ValueError,'DEPTH'):check_window(self.ctx,dict(self.d,level=3))
    def test_straddle(self):
        with self.assertRaisesRegex(ValueError,'DEPTH'):check_window(self.ctx,dict(self.d,window=[1,1,5.02,4]))
    def test_break_outside(self):
        with self.assertRaisesRegex(ValueError,'MASK'):check_window(self.ctx,dict(self.d,wave=list(wave(4,2,1,1).exterior.coords)))
    def test_equivalent_segmentation(self):
        line=sh.LineString([(0,0),(3,0)])
        same([line],[sh.LineString([(3,0),(1,0)]),sh.LineString([(0,0),(1,0)])],'TRACE')
    def test_duplicate(self):
        line=sh.LineString([(0,0),(3,0)])
        with self.assertRaisesRegex(ValueError,'LENGTH'):same([line],[line,line],'TRACE')
    def test_moved_same_length(self):
        line=sh.LineString([(0,0),(3,0)])
        with self.assertRaisesRegex(ValueError,'GAP'):same([line],[sh.LineString([(0,.03),(3,.03)])],'TRACE')
    def test_no_crop_wall(self):
        v=dict(name='plane',paths=[[[-2,1],[5,1]]],hidden=[],tags=['CUT'],rings=[])
        a=clip(v,sh.box(0,0,2,2))
        self.assertEqual(len(a['paths']),1)
        self.assertTrue(np.allclose(a['paths'][0],[[0,1],[2,1]]))
    def test_ring_and_void(self):
        v=dict(name='bore',paths=[],tags=[],rings=[dict(outer=list(sh.box(-2,-2,4,4).exterior.coords),
          holes=[list(sh.box(1,1,2,2).exterior.coords)],item=1,hatch=[45,2])])
        a=clip(v,sh.box(0,0,3,3))
        self.assertFalse(a['paths'])
        self.assertAlmostEqual(sh.Polygon(a['rings'][0]['outer'],a['rings'][0]['holes']).area,8)
    def test_dense_window_scale(self):
        self.assertEqual(choose(.019,'US-M'),.02)
        self.assertEqual(choose(.046,'CN-M'),.05)
