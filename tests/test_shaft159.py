"""Analytic controls for gap stationing and pure omitted shaft intervals."""
from pathlib import Path
import sys,tempfile,unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from shaft159 import gaps,plan
from shaft159check import gaps as observed,uniform
from shaft159samples import cylinder,fixture
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut


class BreakTests(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(list(gaps(0,100,[(67,75),(80,120),(-2,12),(35,41),(40,50)])),
                         [(12,35),(50,67),(75,80)])
    def test_virtual_section_interrupted(self):
        self.assertEqual(list(gaps(0,80,[(-1,85)])),[])
    def test_partition(self):
        a=observed([np.array([[3,0],[38,0]]),np.array([[71,0],[50,0]]),np.array([[90,1],[71,1]])])
        self.assertTrue(np.array_equal(a,[3,38,50,90]))
    def test_phantom_bridge(self):
        with self.assertRaisesRegex(ValueError,'BREAK_COUNT'):
            observed([np.array([[3,0],[38,0]]),np.array([[71,0],[50,0]]),np.array([[35,1],[53,1]])])
    def test_solid_validation(self):
        body=cylinder(0,0,0,20,1020,True)
        self.assertEqual(uniform(body,np.array([1.,0.,0.]),144,876,20),[0.,0.])
    def test_fully_enclosed_void(self):
        bar=cylinder(0,0,0,20,1020,True)
        void=cylinder(507,0,0,2,13,True)
        changed=BRepAlgoAPI_Cut(bar,void).Shape()
        with self.assertRaisesRegex(ValueError,'FEATURE_IN_BREAK'):
            uniform(changed,np.array([1.,0.,0.]),144,876,20)
    def test_preserve_middle_hole(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'mid.step';fixture(p,0,'mid_bore')
            d=plan(p,'CN-M','first')
            self.assertTrue(d['end']<507 or d['start']>513)
    def test_bore_hold(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bore.step';fixture(p,0,'bored')
            with self.assertRaisesRegex(ValueError,'NO_SAFE_INTERVAL'):
                plan(p,'CN-M','first')
    def test_inch_length(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'us.step';fixture(p,5)
            d=plan(p,'US-M','third')
            self.assertAlmostEqual(d['length']/25.4,50)
            self.assertAlmostEqual(d['length'],d['display']+(d['end']-d['start'])-d['gap'])
