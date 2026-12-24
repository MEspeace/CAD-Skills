"""Negative controls for plot size, hidden line interference and SW leader routing."""
import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import ezdxf
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'cad/cad-draw-2d/scripts'),str(root/'sw/v157')]
from legibility157 import analyze
from reading157 import select_layout,ratio,groups
from leader157 import conflicts

class Paper(unittest.TestCase):
    def check_sheet(self,height=2.5,short=16,strike=False,factor=1.):
        with TemporaryDirectory() as tmp:
            p=Path(tmp);n=p/'native';n.mkdir()
            scale=1/factor
            v=dict(paths=[],layers=[],bounds=[[0,0],[62,short]])
            (p/'proof.json').write_text(json.dumps(dict(scale=1,views=[v],mode='VIEW DETAIL',native=dict(scale=scale))))
            sheet=ezdxf.new();sheet.header['$LTSCALE']=scale
            sheet.modelspace().add_text('T',height=height*scale,dxfattribs={'insert':(40*scale,40*scale)})
            if strike:
                sheet.layers.new('V01-HID')
                sheet.modelspace().add_line((30*scale,41*scale),(50*scale,41*scale),dxfattribs={'layer':'V01-HID'})
            sheet.saveas(n/'readback.dxf')
            box=(np.array([40,40,42,40+height])*scale).tolist()
            (n/'measured.json').write_text(json.dumps([dict(kind='TEXT',text='T',box=box)]))
            return analyze(p)['flags']
    def test_inches(self):
        self.assertEqual(self.check_sheet(factor=25.4),[])
        self.assertIn('SMALL_TEXT',self.check_sheet(2.4,factor=25.4))
    def test_hidden_crossing(self):
        self.assertEqual(self.check_sheet(strike=True),['TEXT_OR_STROKE'])
    def test_narrow(self):
        self.assertEqual(self.check_sheet(short=14),['ENLARGE'])
    def test_slender_scale(self):
        sizes=[[[0,0],[384.8,20]],[[0,0],[384.8,165]]]
        self.assertEqual(ratio(select_layout(sizes,'EN-M',(0,1))[0]),'4:5')
    def test_end_gets_own_sheet(self):
        boxes=[[[0,0],v] for v in [[190,30],[190,28.5],[28.5,30],[190,28.5]]]
        self.assertEqual(groups(boxes,'DE-M'),[(0,3),(1,),(2,)])

class Leader(unittest.TestCase):
    def rows(self,paths):
        def dim(span):
            seg=SimpleNamespace(dxftype=lambda:'LINE',dxf=SimpleNamespace(start=span[0],end=span[1]))
            return SimpleNamespace(dxf=SimpleNamespace(dimtype=163),virtual_entities=lambda:[seg])
        ms=SimpleNamespace(query=lambda kind:[dim(s) for s in paths])
        doc=SimpleNamespace(modelspace=lambda:ms)
        row=dict(unit='mm',views=[dict(dimensions=paths),{},{},{},dict(section=dict(arrows=[0,0,0,0,.01,0]))])
        return conflicts(row,doc)
    def test_diameter_cross(self):
        self.assertEqual(self.rows([[(1,0),(9,9)],[(9,0),(1,9)]]),['CROSSING_LEADERS'])
    def test_arrow(self):
        self.assertEqual(self.rows([[(-2,5),(2,5)]]),['LEADER_CUT_ARROW'])
    def test_clear(self):
        self.assertEqual(self.rows([[(1,0),(2,9)],[(9,0),(8,9)]]),[])
