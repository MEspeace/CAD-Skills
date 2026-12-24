"""Geometry and obligation tests without a SolidWorks installation."""
import json, unittest, sys, tempfile
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sw/solidworks-automation/scripts/tree190'),str(ROOT.parent/'EngineeringTokens')]
from plan190 import plan,cyl
from solid190 import compare
from et190 import expected,dimensions
from hierarchy190 import branches,validate_tree
from sample import fixture,export

class TreeReconstruction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.file=Path(cls.tmp.name)/'fixture.step'
        export(cls.file,fixture())
        cls.plan=plan(cls.file,'Probe')
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_dynamic(self):
        p=self.plan['parts'][0]
        self.assertEqual(len(self.plan['parts']),7)
        self.assertEqual(len(p['operations']),9)
        self.assertEqual(len(branches(p)),16)
        self.assertEqual(len(expected(p)),54)
        self.assertEqual(expected(p)['PosX@P08_slot_x_StartSketch'],51)
        self.assertEqual(expected(p)['SpanY@P09_slot_y_WebSketch'],20)
        self.assertEqual(expected(p)['PocketDepth@P05_blind'],9)
        self.assertEqual(sum(len(expected(x)) for x in self.plan['parts']),75)
        self.assertEqual(expected(p,1)['Thickness@PlateBase'],14)
        self.assertEqual([p['anchor'] for p in self.plan['parts'][1:]],['P01','P07','P04']*2)
    def test_interference(self):
        dup=Path(self.tmp.name)/'dup.step'
        export(dup,[cyl(0,0,0,20,5),cyl(0,0,3,10,5)])
        with self.assertRaisesRegex(ValueError,'interference'):plan(dup,'Invalid')
    def test_shape_shift(self):
        left=cyl(0,0,0,10,10);right=cyl(0.1,0,0,10,10)
        value=compare(left,right)
        self.assertTrue(value['metrics']['checks']['volume_rel']['ok'])
        self.assertFalse(value['metrics']['checks']['residual_mm3']['ok'])
        self.assertFalse(value['match'])
        self.assertTrue(compare(left,left)['match'])
    def test_missing_units(self):
        nodes={'Q':dict(kind='quantity',data=dict(unit='m',base='mm',raw='0.001',value='1')),
               'M':dict(kind='measurement',data=dict(id='d@b@a',unit='m',feature='b'),deps=['Q'])}
        self.assertEqual(dimensions(nodes,{'d@b':1})[0]['status'],'OK')
        self.assertEqual(dimensions(nodes,{'d@b':2})[0]['status'],'FLAG')
        self.assertEqual(dimensions({}, {'d@b':1})[0]['status'],'FLAG')
        nodes['Q']['data']['value']='25.4'
        with self.assertRaisesRegex(ValueError,'units mismatch'):dimensions(nodes,{'d@b':25.4})
    def test_tree_order(self):
        p=self.plan['parts'][1]
        ops=[dict(name=key+tail,type=kind,constraint=3,error=0,warn=False)
             for _,key in branches(p) for tail,kind in [('Sketch','ProfileFeature'),('','Extrusion')]]
        native=dict(features=ops,under=0,sketchCount=2)
        nodes={'tree':dict(kind='tree',data=dict(features=ops))}
        self.assertEqual(validate_tree(p,native,nodes)['flagged'],4)
        ops[2]['name']='Removed'
        with self.assertRaisesRegex(ValueError,'operation order'):validate_tree(p,native,nodes)
        ops[2]['type']='Imported'
        with self.assertRaisesRegex(ValueError,'imported body'):validate_tree(p,native,nodes)

if __name__=='__main__':unittest.main()
