import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sw/v160'))
from sw_plan160 import plan

class Mating(unittest.TestCase):
    def rows(self):
        return [dict(planes=[0,4],cylinders=[dict(radius=r,inside=inside,xy=[0,0],span=[0,4]) for r,inside in edges]) for edges in
            [[(2,True),(3,False)],[(3,True),(4,False)],[(4,True),(5,False)]]]

    def test_order(self):
        rows=self.rows()
        for ordered in (rows,rows[::-1],rows[1:]+rows[:1]):
            base,pairs=plan(ordered)
            self.assertEqual(ordered[base],rows[-1])
            self.assertEqual([e['ra'] for e in pairs],[4,3])
    def test_wrong_axis(self):
        rows=self.rows()
        rows[0]['cylinders'][1]['xy']=[0,1]
        with self.assertRaisesRegex(ValueError,'unconnected'):plan(rows)
    def test_ambiguity(self):
        rows=self.rows()
        rows[0]['cylinders'].append(rows[0]['cylinders'][1])
        with self.assertRaisesRegex(ValueError,'ambiguous'):plan(rows)
    def test_overlap(self):
        rows=self.rows()
        rows[0]['cylinders'][1]['radius']=3.2
        with self.assertRaisesRegex(ValueError,'unconnected'):plan(rows)
