import sys,unittest,copy
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from station160 import series
from stationcheck160 import match_rows


class StationTests(unittest.TestCase):
    def setUp(self):
        self.rows=[['01','M001-1','I','10','7','8','1','4','3'],
                   ['01','M001-2','I','10','7','5','4','9','5']]
        self.source={('Z',r[1],r[2]):np.array(list(map(float,r[3:]))) for r in self.rows}
    def check(self,rows,unit=1,key='CN-M'):
        return match_rows(rows,self.source,unit,key,'Z',set())
    def test_shared_centre(self):
        self.assertEqual(list(self.check(self.rows)),['01'])
        self.assertEqual(list(self.check(self.rows[::-1])),['01'])
    def test_counterbore_offset(self):
        self.rows[1][3]='10.147'
        with self.assertRaisesRegex(ValueError,'COORD_'):self.check(self.rows)
    def test_equal_count(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE_'):self.check([self.rows[0]]*2)
    def test_shift_ends_equal_length(self):
        self.rows[0][6:8]=['1.147','4.147']
        with self.assertRaisesRegex(ValueError,'COORD_'):self.check(self.rows)
    def test_inch_rounding(self):
        for r in self.rows:r[3:]=[f'{float(x)/25.4:.5f}' for x in r[3:]]
        self.check(self.rows,25.4,'US-M')
        with self.assertRaisesRegex(ValueError,'COORD_'):self.check(self.rows)
    def test_slot_shift(self):
        info=dict(origin_mm=[-5,8,10],features=[dict(kind='slot',axis='Y',id='M012',centres=[[1,12],[7,12]],values=[3,6,9],start=9,end=13)])
        y,rows=list(series(info))[0]
        self.assertEqual(y,'Y')
        self.assertEqual(list(rows[0][0]),[6,2])
        self.assertEqual(rows[1][1][0],('M012','SB',3,1,5))
    def test_no_split(self):
        seg=dict(dia=4,start=0,end=9)
        rows=[dict(kind='chain',axis='X',id='M'+str(i),uv=[i,0],role='I',segments=[seg]) for i in range(14)]
        rows.append(dict(kind='chain',axis='X',id='M20',uv=[17,0],role='O',segments=[seg,seg]))
        groups=list(series(dict(features=rows)))
        self.assertEqual(len(groups),2)
        self.assertEqual(len(groups[-1][1][0][1]),2)
