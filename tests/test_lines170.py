import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import numpy as np,ezdxf,shapely as sh
from model157 import single_strokes
from hidden170 import unique,support
from reading157 import select_layout

class TraceTest(unittest.TestCase):
    def test_preserve_close_and_short(self):
        pts=np.array([[.0,.0],[.003,0]])
        self.assertEqual(len(single_strokes([pts,pts[::-1],pts+[0.,.00001]])),2)

    def test_reversed_duplicate_before_union(self):
        doc=ezdxf.new();ms=doc.modelspace()
        for layer in ('V01','V02','V01-HID'):
            ms.add_line((0,0),(1,0),dxfattribs={'layer':layer})
        self.assertEqual(unique(doc),3)
        ms.add_line((1,0),(0,0),dxfattribs={'layer':'V01'})
        with self.assertRaisesRegex(ValueError,'OVERPRINT'):unique(doc)

    def test_hidden_gap(self):
        a=sh.LineString([(0,0),(5,0)])
        b=sh.LineString([(0,0),(4.853,0)])
        with self.assertRaisesRegex(ValueError,'MISSING'):support(a,b,'MISSING')
        self.assertEqual(support(b,a,'EXTRA'),0)

    def test_micro_component(self):
        self.assertEqual(select_layout([[[0,0],[2.1,.6]]],'JP-M',(0,))[0],.02)
