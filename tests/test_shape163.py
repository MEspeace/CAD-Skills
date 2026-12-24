"""Independent fixture inputs exercise arbitrary faces, tilted axes and stop cases."""
from pathlib import Path
import sys,unittest,tempfile,copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from shape163 import recognize
from shape163draw import select
from shape163samples import fixture
from shape163check import support,cross_section


class ShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.data={}
        for name,idx,opt in [('normal',0,None),('clockwise',0,'reverse'),('through',2,None),('annular',0,'annular'),('inch',5,None)]:
            path=Path(cls.temp.name)/(name+'.step')
            expected=fixture(path,idx,opt)
            cls.data[name]=(path,expected,recognize(path))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_tilt(self):
        f,e,rec=self.data['normal'];slot,boss=select(rec)
        self.assertAlmostEqual(slot['in_plane_deg'],22.,places=5)
        self.assertAlmostEqual(boss['tilt_deg'],14.,places=5)
        self.assertTrue(np.allclose(slot['uv'],[48.,32.],atol=1.e-6))
        self.assertTrue(np.allclose(boss['uv'],[118.,47.],atol=1.e-6))

    def test_signed_axis(self):
        f,e,rec=self.data['clockwise'];slot,_=select(rec)
        self.assertAlmostEqual(slot['in_plane_deg'],-28.,places=5)

    def test_true_size(self):
        f,e,rec=self.data['inch'];slot,boss=select(rec)
        self.assertAlmostEqual(slot['length']/25.4,2.5)
        self.assertAlmostEqual(slot['diameter']/25.4,.75)
        self.assertAlmostEqual(boss['diameter']/25.4,1.25)
        self.assertAlmostEqual(boss['depth']/25.4,.75)

    def test_termination(self):
        f,e,rec=self.data['through'];slot,boss=select(rec)
        self.assertEqual(slot['termination'],'through')
        self.assertEqual(len(rec['features']),2)
        self.assertAlmostEqual(slot['depth'],18.)

    def test_annular_boss_is_not_solid(self):
        f,e,rec=self.data['annular']
        self.assertEqual([t['kind'] for t in rec['features']],['slot'])
        self.assertTrue(any('CAP_OR_FLOOR' in t['reason'] for t in rec['holds']))
        with self.assertRaisesRegex(ValueError,'UNAMBIGUOUS'):select(rec)

    def test_independent_anchors(self):
        for p,e,rec in self.data.values():
            for f in rec['features']:
                ref=e[f['kind']]
                self.assertTrue(np.allclose(ref['center'],f['center'],atol=.000001,rtol=0))
                self.assertAlmostEqual(ref['depth'],f['depth'],places=5)

    def test_solid_section(self):
        p,e,rec=self.data['normal'];slot,boss=select(rec)
        body,slot,boss,M,samples=support(p,rec,slot['plane'])
        target,area,axis=cross_section(body,slot,boss)
        self.assertGreater(target.length,300)
        self.assertGreater(area,2000)
        self.assertEqual(samples,60)

    def test_negative_registration(self):
        p,e,rec=self.data['normal']
        for field in ['diameter','length','depth','tilt_deg','in_plane_deg']:
            copy0=copy.deepcopy(rec)
            slot,boss=select(copy0)
            slot[field]+=.25
            with self.subTest(field=field),self.assertRaises(ValueError):support(p,copy0,slot['plane'])

    def test_wrong_file(self):
        p,e,rec=self.data['normal']
        q=self.data['through'][0]
        with self.assertRaisesRegex(ValueError,'SOURCE'):support(q,rec,1)
