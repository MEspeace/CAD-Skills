"""Adversarial receipt, coordinate, feature, visibility and ledger tests."""
from pathlib import Path
import sys,unittest,tempfile,json,os
import ezdxf
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'cad/cad-draw-2d/scripts'))
import review181
from review190.ledger import Ledger,read,load,write
from review190.tiles import layout,verify
from review190.join import reconcile
from review190.visual import packets
from review190.delta import duplicate_ops,baseline_ops
from review190.drawing import dim
from review190.run import review

class Dynamic(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.p=Path(d.name);self.f=self.p/'d.dxf';self.out=self.p/'out'
        self.doc=ezdxf.new('R2013');self.doc.units=4
        self.m=self.doc.modelspace();self.m.add_line((3,4),(30,40))
        self.doc.saveas(self.f)
    def test_strip(self):
        for w,h in [(1,1),(856,1974),(2100,700),(4300,1009),(743,3333),(100,100)]:
            a=layout(w,h);self.assertTrue(verify(w,h,a))
            for t in a:
                x,y,X,Y=t['box'];self.assertLessEqual(max(X-x,Y-y),880)
            with self.assertRaises(ValueError):verify(w,h,a[:-1])
            with self.assertRaises(ValueError):verify(w,h,a+a[:1])
    def test_bounds(self):
        for arg in [(True,1),(0,1),(27000000,4000000)]:
            with self.assertRaises(ValueError):layout(*arg)
        x=layout(1000,500);x[0]['core'][2]+=2
        with self.assertRaises(ValueError):verify(1000,500,x)
    def test_join(self):
        tasks=[dict(id='P1T1',token='t1',kind='tile'),dict(id='DH',token='t2',kind='dim')]
        a=['P1T1','t1','OK','Observed 3 lines'];b=['DH','t2','OK','27 vs 27']
        self.assertEqual(reconcile(tasks,[b,a])['status'],'REVIEW')
        for reply in ([a],[a,b,b],[b,a[:1]+['stale']+a[2:]],[a,b[:2]+['FLAG','mismatch']],[b,a[:3]+['\u200b']],[b,a[:2]+['UNKNOWN','reason']]):
            self.assertEqual(reconcile(tasks,reply)['status'],'HOLD')
    def test_missing(self):
        l=Ledger({'dxf':self.f},self.out)
        l.expect('DIMENSION',['x','y']);l.put('DIMENSION','x','OK',{})
        with self.assertRaises(ValueError):l.seal()
    def test_stale(self):
        l=Ledger({'dxf':self.f},self.out)
        l.put('ENTITY','a','OK',{})
        self.f.write_text('changed')
        with self.assertRaises(ValueError):l.seal()
    def test_delta(self):
        self.m.add_line((30,40),(3,4));q=self.p/'other.dxf';self.doc.saveas(q)
        self.assertEqual(len(duplicate_ops(q)),1)
        self.doc.layers.get('0').lock();self.doc.saveas(q)
        self.assertFalse(duplicate_ops(q))
    def test_separate_reference(self):
        old=self.p/'old.dxf';self.m.add_line((3,7),(1,1));self.doc.saveas(old)
        self.assertEqual(baseline_ops(self.f,old)[0]['action'],'add')
        with self.assertRaises(ValueError):baseline_ops(old,self.f)
    def test_unproven(self):
        r=review(self.out,dxf=self.f)
        self.assertEqual(r['status'],'HOLD');self.assertNotEqual(r['notes'],[])
        with self.assertRaises(ValueError):packets(self.out)
        f=self.out/'report.json';r=read(f);r['flags']=[];r['unknown']=[];r['status']='REVIEW';f.write_text(json.dumps(r))
        with self.assertRaises(ValueError):load(self.out)
    def test_changed_witness(self):
        d=self.m.add_linear_dim(base=(0,-8),p1=(2,2),p2=(27,2)).dimension
        target=dict(mm=25,id='Equal',p1_mm=[2,0],p2_mm=[27,0],factor=1,axis_deg=0)
        obs=dict(measure=25,values=['25'],precision=2,linearFactor=1)
        data,issues,unknown=dim(d,obs,target,4,None,{},set())
        self.assertIn('WITNESS_POINTS',issues)
        d.dxf.text='25';obs['linearFactor']=25.4
        issues=dim(d,obs,target,4,None,{},set())[1]
        self.assertTrue({'DISPLAY_FACTOR','LITERAL_OVERRIDE'}<=set(issues))
    def test_paging(self):
        from review190 import browse
        from mcp180 import Server
        l=Ledger({'dxf':self.f},self.out)
        for i in range(73):l.put('FACE',i,'OK',dict(face=i))
        l.seal()
        engine=Server(self.out,browse.catalog(),browse.dispatch)
        def call(name,**args):return engine.call('call_tool',dict(name=name,arguments=args))
        first=call('ledger_page',kind='FACE',limit=50)
        second=call('ledger_page',kind='FACE',cursor=first['next'],limit=50)
        self.assertEqual(first['total'],73);self.assertIsNone(second['next'])
        self.assertEqual(len({x['id'] for x in first['items']+second['items']}),73)
        self.assertEqual(call('ledger_detail',id='FACE/72')['evidence']['face'],72)
        self.assertTrue(engine.invoke('call_tool',dict(name='ledger_tile',arguments={'id':'../test'}))['isError'])
    def test_full_native_schema(self):
        s=HERE/'cad/cad-draw-2d/scripts'
        for p in ['cad.py','native14.py']:self.assertIn('review181',(s/p).read_text('utf8'))
        for p in ['engineering-tokens/capture.py','tree190/RunTree.ps1']:
            self.assertIn('review181',(HERE/'sw/solidworks-automation/scripts'/p).read_text('utf8'))

if __name__=='__main__':unittest.main()
