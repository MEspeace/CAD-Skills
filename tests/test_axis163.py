"""Independent regression of oblique and cardinal features on the same solid."""
from pathlib import Path
import sys,tempfile,unittest,math,copy
import numpy as np
project=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(project/'cad/cad-draw-2d/scripts'),str(project/'tools')]
import fixture163,axisview163,axischeck163,coverage163,draft163,size159
from incline163 import inventory,choose,load
from native14 import read

class Mixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=tempfile.TemporaryDirectory();cls.addClassCleanup(temp.cleanup)
        cls.h=Path(temp.name);cls.f=cls.h/'mixed.step'
        fixture163.create(cls.f)
        cls.info=draft163.inspect(cls.f)
        cls.obj=cls.info['queue'][0];cls.body=load(cls.f)[1][0]
    def test_split(self):
        queue=self.info['queue']
        self.assertEqual(len(queue),2);self.assertTrue(queue[0]['inclined']);self.assertFalse(queue[1]['inclined'])
        self.assertAlmostEqual(queue[0]['radius']*2,10.)
        self.assertAlmostEqual(queue[1]['radius']*2,8.)
    def test_mixed_old_rejected(self):
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED'):
            coverage163.legacy_guard(self.f,size159.register(self.f))
    def test_endpoints_not_box(self):
        a=self.obj
        self.assertAlmostEqual(a['length'],20/math.cos(math.radians(30)),places=5)
        self.assertAlmostEqual(a['tilt'],30.)
        self.assertFalse(abs(a['length']-28.9871)<.01)
        self.assertTrue(np.allclose(np.subtract(a['end'],a['centre']),np.array(a['direction'])*a['length']))
    def test_mirror(self):
        v=copy.deepcopy(self.obj);v['cutframe'][0]=[-x for x in v['cutframe'][0]]
        with self.assertRaisesRegex(ValueError,'FRAME'):axischeck163.support(v,self.body)
    def test_oversize(self):
        v=dict(self.obj,radius=5.02)
        with self.assertRaisesRegex(ValueError,'CYLINDER'):axischeck163.support(v,self.body)
    def test_false_entry(self):
        v=copy.deepcopy(self.obj);v['centre'][0]+=1
        with self.assertRaisesRegex(ValueError,'AXIS_ORIGIN'):axischeck163.support(v,self.body)
    def test_bad_tilt(self):
        with self.assertRaisesRegex(ValueError,'TILT'):axischeck163.support(dict(self.obj,tilt=29.),self.body)
    def test_false_blind(self):
        with self.assertRaisesRegex(ValueError,'CAP'):axischeck163.support(dict(self.obj,kind='BLIND'),self.body)
    def test_no_unverified_credit(self):
        x=draft163.ledger(self.f,self.info,[])
        self.assertEqual(x['status'],'PARTIAL');self.assertFalse(x['complete_design'])
        self.assertEqual(x['counts']['DRAWN'],0);self.assertEqual(x['total'],8)
    def test_sheet_units(self):
        for key in ['CN','JP','ISO','UK','DE','EN','US']:
            page,info=axisview163.make(self.f,key+'-M','TEST',self.obj)
            self.assertEqual(page.factor,25.4 if key=='US' else 1.)
            values=[q['mm'] for q in page.expected_dims if q['diameter']]
            self.assertEqual(len(values),1);self.assertAlmostEqual(values[0],10.)
            self.assertTrue(page.views[1]['rings'])
    def test_compound_tilt(self):
        f=self.h/'compound.step';v=fixture163.create(f,26.,32.)
        t=choose(inventory(f))[0]
        self.assertAlmostEqual(abs(t['direction']@np.array(v)),1.,places=7)
        self.assertAlmostEqual(t['tilt'],26.,places=6)
        axischeck163.support(t,load(f)[1][0])
    def test_targets(self):
        self.assertEqual(len(draft163.select(self.info,limit=1)),1)
        with self.assertRaises(ValueError):draft163.select(self.info,['wrong-id'])
        with self.assertRaises(ValueError):draft163.select(self.info,[t['id'] for t in self.info['queue']],1)
        with self.assertRaises(ValueError):draft163.select(self.info,limit=0)
    def test_plan(self):
        dest=self.h/'plan'
        self.assertEqual(draft163.run(self.f,'CN-M','MIX',dest,plan_only=True)['status'],'PLAN_ONLY')
        self.assertEqual(read(dest/'inventory.json')['total'],8)
        self.assertFalse(list(dest.rglob('*.dwg')))

if __name__=='__main__':unittest.main()
