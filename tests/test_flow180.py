"""Core scope, unit, planning, and conditional-edge guards. No CAD installation required."""
import unittest, tempfile, sys, os, json
from unittest.mock import patch
from pathlib import Path
S=Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'
sys.path.insert(0,str(S))
from gate180 import coverage
from dims180 import inspect_dimension
from continuity180 import interrupted
import engine180,drafting180
from mcp180 import Server

class Guards(unittest.TestCase):
    def test_ledger(self):
        a={'ID':['a'],'SIZE':['b']};e={k:dict(scope=s,revision='v1') for s,[k] in a.items()}
        rows=[dict(scope=s,evidence=[k],status='OK',reason='verified native text') for s,[k] in a.items()]
        self.assertEqual(coverage(a,rows,e)['status'],'REVIEW')
        for broken in [rows[:1],rows+rows[:1],rows[:1]+[dict(rows[1],evidence=['a'])],
                [dict(rows[0],status='UNKNOWN')]+rows[1:],rows+[{}],rows[:1]+[dict(rows[1],evidence=['old'])]]:
            self.assertEqual(coverage(a,broken,e)['status'],'HOLD')
        e['b']['revision']='v2'
        self.assertEqual(coverage(a,rows,e)['status'],'HOLD')
    def test_rounding(self):
        for args in [('0.5','.5','<>','in',4,'1','12.7'),('10.445','10.44',None,'mm',2,1,None),('1.25','1,25','','in',4,1,'31.75')]:
            self.assertEqual(inspect_dimension(*args)['status'],'REVIEW')
        for args in [(1,'1.0000','1.0000','in',4),(1,'25.4','','in',4),(1,'1','','in',4,25.4),(1,'1','','in',4,1,1),(2,'2','<>','inch',2),(True,'1','','in',1)]:
            self.assertEqual(inspect_dimension(*args)['status'],'HOLD')
    def test_continuity(self):
        from shapely import LineString
        model=LineString([(0,0),(10,0)])
        side=('b',LineString([(10,0),(10,2)]))
        tip=('a',LineString([(0,0),(9.853,0)]))
        self.assertEqual(interrupted(model,[tip,side])[0]['gap_mm'],.147)
        self.assertFalse(interrupted(model,[side]))
        self.assertFalse(interrupted(model,[('a',model),side]))
        self.assertFalse(interrupted(tip[1],[tip,side]))
        self.assertFalse(interrupted(model,[tip]))
    def test_modes_and_invalid_inputs(self):
        s=Server(S,engine180.catalog(),engine180.dispatch,blind=True)
        self.assertEqual(len(s.visible),3)
        self.assertFalse(any(n in s.catalogue.tools for n in ['repair_apply','repair_preview','program_findings']))
        self.assertTrue(s.invoke('call_tool',dict(name='entity_page',arguments={'cursor':-1}))['isError'])
        with patch.dict(os.environ,{'CAD180_BLIND':'1'}):
            self.assertFalse(any('repair' in t['name'] for t in engine180.catalog()))
    def test_flat_bound(self):
        with tempfile.TemporaryDirectory() as home:
            root=Path(home).resolve()/'frozen'
            x=drafting180.bind(root,portable=S.parent/'assets/plan.json')
            a=Server(root,drafting180.catalog(),drafting180.dispatch)
            self.assertEqual(a.call('call_tool',dict(name='plan_portable',arguments={}))['binding'],x['binding'])
            self.assertNotIn('draw_portable',a.catalogue.tools)
            for r in 'CN ISO EN DE UK US JP'.split():
                for d in 'MA':
                    q=a.call('call_tool',dict(name='plan_profile',arguments=dict(profile=r+'-'+d)))
                    self.assertEqual(q['card']['discipline'],d)
            b=Server(root,drafting180.catalog(),drafting180.dispatch,allow_repair=True)
            bad=dict(name='draw_portable',arguments=dict(binding='a'*64,dwg=False))
            self.assertTrue(b.invoke('call_tool',bad)['isError'])
            bad['arguments']['binding']=x['binding']
            drawn=b.invoke('call_tool',bad)
            self.assertFalse(drawn['isError'])
            self.assertEqual(drawn['structuredContent']['status'],'HOLD')
            self.assertEqual(drawn['structuredContent']['engineering_review']['human_review'],'NOT_REQUESTED')
            self.assertTrue((root/'output/review181/visual.json').is_file())
            self.assertTrue(b.invoke('call_tool',bad)['isError'])
            (root/'portable.json').write_text('{}')
            self.assertTrue(a.invoke('call_tool',dict(name='plan_portable',arguments={}))['isError'])
if __name__=='__main__':unittest.main()
