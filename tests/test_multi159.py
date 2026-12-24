import unittest,sys
from pathlib import Path
import numpy as np
import shapely as sh
from itertools import combinations
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import multi159 as planner
from tiles159 import divide
from layout158 import dimensions


class Joint(unittest.TestCase):
    def test_no_shared_ink(self):
        a=dict(window=[0,0,5,3],width=5,height=3)
        for shift,expected in [(2,False),(5,False),(5.1,True)]:
            self.assertEqual(planner.separate(a,dict(a,window=[shift,0,shift+5,3])),expected)
    def test_distinct_panels(self):
        for slots in planner.paper_slots():
            cells=[sh.box(x,y,x+w,y+h) for x,y,w,h in slots]
            self.assertTrue(all(a.intersection(b).area==0 for a,b in combinations(cells,2)))
    def test_sparse(self):
        v=dict(paths=[[[0.,0.],[160.,0.]]],hidden=[],exact_box=[[0.,0.],[160.,80.]])
        self.assertFalse(planner.exterior(dict(views=[v,v]))[0])
    def test_no_break_endpoint(self):
        class Model:
            s=1
            def number(self,x):return str(x)
            def add(self,*args,**kwargs):raise AssertionError('placed')
        v=dict(origin=np.array([0,0]),paths=[[[12,7],[42,7]]],hidden=[])
        r=dimensions(Model(),v,[0,0,60,40],[],forbidden=sh.LineString([(12,0),(12,10)]))
        self.assertEqual(r['placed'],0)
        self.assertGreater(r['interferences'],0)
    def test_global_selection(self):
        def zone(x,w,d):
            return dict(model_center=[x+w/2,35],window=[x,20,x+w,50],width=w,height=30,density=d,mode='EXTERIOR')
        v=dict(paths=[[[0,0],[160,0],[160,70]]],exact_box=[[0,0],[160,70]],hidden=[])
        m=dict(views=[v,v,v],scale=2,profile='CN-M',source='x')
        pool=[zone(10,35,20),zone(55,95,18),zone(54,37,12),zone(105,40,13)]
        with patch.object(planner,'exterior',return_value=(pool,4)):
            a=planner.trial(m,None,0)
        self.assertEqual([v['letter'] for v in a['zones']],list('BCD'))
        self.assertFalse(any(t['width']==95 for t in a['zones']))
        self.assertGreater(a['locator_scale'],a['scale'])
    def test_continuous_strip(self):
        for wh in [[776,32.87],[6,345.2]]:
            b=np.array([[0,0],wh],float)
            scale,k,plans=divide(b)
            windows=[sh.box(*r['bounds'].flatten()) for r in plans]
            self.assertTrue(sh.union_all(windows).covers(sh.box(0,0,*wh)))
            for a,c in zip(windows,windows[1:]):
                span=np.ptp(np.array(a.intersection(c).bounds).reshape(2,2),axis=0)[k]
                self.assertAlmostEqual(span/scale,8.)
