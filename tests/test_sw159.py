"""Synthetic native assembly oracle checks, independent of any running SolidWorks instance."""
from pathlib import Path
import math
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sw/v159'))
from sw_geometry159 import reference,interference,measure
from sw_prepare159 import jobs

class Assembly159(unittest.TestCase):
    def test_seven_profiles(self):
        batch=jobs()
        self.assertEqual(len(set(s['profile'] for s in batch)),7)
        self.assertEqual(sum(len(s['design']['x_pitch_mm']) for s in batch),11)
        self.assertEqual(len(set(s['hash'] for s in batch)),7)

    def test_adjacent_contacts(self):
        rows=reference(jobs()[0],90)
        self.assertEqual(len(rows),13)
        self.assertEqual(interference([r[1] for r in rows]),[])

    def test_interference_volume(self):
        members=reference(jobs()[0],90,7.2)
        hits=interference([r[1] for r in members])
        self.assertEqual(len(hits),16)
        analytic=math.pi*(36*(7.2**2-7**2)+2*(7.2**2-6.6**2))
        self.assertAlmostEqual(sum(t[2] for t in hits),analytic,places=5)

    def test_repeat_pattern_and_edit(self):
        a=reference(jobs()[0],90)
        b=reference(jobs()[0],96)
        self.assertEqual({xyz[0] for name,_,xyz,_ in b if name=='Pin'},{-48,48})
        self.assertGreater(sum(measure(v[1]) for v in b)-sum(measure(v[1]) for v in a),1000)
        self.assertFalse(interference([r[1] for r in b]))
