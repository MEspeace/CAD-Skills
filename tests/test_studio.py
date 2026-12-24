import unittest,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from requirements155 import *
from studio import plan
from reference155 import reference,compare_solid,mass
from drawing155 import match,expected
class RequestChecks(unittest.TestCase):
    def setUp(self):
        self.j=read_jobs(ROOT/'examples/mechanical.txt')
        self.spec=self.j[0]['requirement'].split('=>')[0].strip()
    def test_regional(self):
        self.assertEqual(set(x['profile'] for x in self.j),set(PROFILES))
    def test_explicit_angle(self):
        self.assertEqual(read_jobs(ROOT/'examples/single.txt')[0]['projection'],'first')
        self.assertEqual(self.j[4]['projection'],'third')
    def test_counts(self):
        self.assertEqual(sum(len(t['states']) for t in self.j),14)
    def test_inch(self):
        x=self.j[5]['states'][0]['mm']
        self.assertAlmostEqual(x['mount'],9.525)
        self.assertAlmostEqual(x['counter'],17.4625)
    def test_override_unit(self):
        self.assertEqual(parse(self.spec.replace('长160','长6in'))['states'][0]['mm']['length'],152.4)
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):parse(self.spec+' length=150')
    def test_no_default_unit(self):
        with self.assertRaises(ValueError):parse(self.spec.replace('mm ',''))
    def test_missing_depth(self):
        with self.assertRaisesRegex(ValueError,'FIELDS'):parse(self.spec.replace('沉深6',''))
    def test_through_counter(self):
        with self.assertRaisesRegex(ValueError,'COUNTERBORE'):parse(self.spec.replace('沉深6','沉深16'))
    def test_outside(self):
        with self.assertRaisesRegex(ValueError,'OPEN_EDGE'):parse(self.spec.replace('横距124','横距150'))
    def test_hub(self):
        with self.assertRaisesRegex(ValueError,'HUB_INTERFERENCE'):parse(self.spec.replace('横距124','横距20'))
    def test_unknown(self):
        with self.assertRaises(ValueError):parse(self.spec+' 额外要求1')
    def test_no_silent_tolerance(self):
        with self.assertRaises(ValueError):parse(self.spec.replace('孔径10','孔径10±0.1'))
    def test_count_change(self):
        with self.assertRaisesRegex(ValueError,'NEW_PATTERN'):parse(self.j[1]['requirement'].split('=>')[0]+'=> 孔数8')
    def test_adjacent(self):
        with self.assertRaisesRegex(ValueError,'ADJACENT'):parse(self.j[1]['requirement'].replace('孔数6','孔数32'))
    def test_shaft(self):
        with self.assertRaisesRegex(ValueError,'SHAFT_ORDER'):parse(self.j[2]['requirement'].replace('肩长95','肩长160'))
    def test_tray(self):
        with self.assertRaisesRegex(ValueError,'POCKET_PORT'):parse(self.j[3]['requirement'].replace('腔深31','腔深44'))
    def test_traversal(self):
        with self.assertRaises(ValueError):parse(self.spec.replace('BridgeCN','../bad'))
    def test_no_replace(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'OUTPUT_EXISTS'):plan(ROOT/'examples/single.txt',Path(d))
    def test_geometry(self):
        for t in self.j:
            for state in t['states']:
                self.assertAlmostEqual(mass(reference(t['family'],state['mm'])),state['volume'],places=4)
    def test_volume_not_shape(self):
        t=self.j[0];x=t['states'][0]['mm'];v=volume(t['family'],x)
        with self.assertRaisesRegex(ValueError,'SOLID_DIFFERENCE'):
            compare_solid(reference('adapter',x),reference('adapter',dict(x,px=125.)),v)
    def test_hole_coverage(self):
        for t in self.j:
            for s in t['states']:
                rows=[dict(id=str(i),axis='Z',uv_mm=[a,b],diameter_mm=d,from_mm=l,to_mm=h) for i,(_,a,b,d,l,h) in enumerate(expected(t['family'],s['mm']))]
                r=dict(holes=rows,origins_mm=[0,0,0])
                self.assertEqual(len(match(t,s,r)),len(rows))
                rows.append(dict(rows[0]))
                with self.assertRaises(ValueError):match(t,s,r)
if __name__=='__main__':unittest.main()
