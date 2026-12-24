"""Synthetic independent traces, ambiguous joins and negative controls."""
from pathlib import Path
import sys,tempfile,unittest
import ezdxf
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
import review181
from review190.recover182 import infer,independent
from review190.ledger import read,write,load
from review190.visual import collect
from review190.run import review
from review190.patch import unchanged

class Recover(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name);self.src=self.p/'one.dxf';self.meas=self.p/'read.json'
        write(self.meas,[])
        self.doc=ezdxf.new('R2013');self.doc.units=4;self.m=self.doc.modelspace()
    def panel(self,dx=0,dy=0):
        pts=[(dx+x,dy+y) for x,y in ((0,0),(10,0),(10,4),(0,4))]
        for a,b in zip(pts,pts[1:]):self.m.add_line(a,b)
        hat=self.m.add_hatch();hat.set_pattern_fill('ANSI31',scale=.25)
        hat.paths.add_polyline_path(pts,is_closed=True)
        return hat
    def check(self):
        self.doc.saveas(self.src)
        return infer(self.src,self.meas)
    def test_curve_collision_uses_sampled_path(self):
        from hidden182 import sequence
        ev=[];a=[[0,0],[.2,0]];b=[[0,0],[.1,.0002],[.2,0]]
        points=sequence([a,b,[[.2,0],[.4,0]]],ev)
        self.assertEqual(ev[0]['merged_chords'],1)
        self.assertEqual(len(points),1)
        self.assertGreater(max(points[0][:,1]),0)
    def test_no_gap_bridging(self):
        from hidden182 import sequence
        self.assertEqual(len(sequence([[[1.,0],[2.,0]],[[2.00001,0],[3.,0]]])),2)
    def test_distinct_bulge_kept(self):
        from hidden182 import sequence
        ev=[];sequence([[[0,0],[.2,0]],[[0,0],[.1,.002],[.2,0]]],ev)
        self.assertEqual(ev[0]['merged_chords'],0)
    def test_no_authority(self):
        self.m.add_line((0,0),(12,0));self.m.add_line((12,0),(12,30))
        self.assertEqual(self.check()['status'],'HOLD')
    def test_hatch_and_two_termini(self):
        self.panel();q=self.check()
        self.assertEqual(q['status'],'PROPOSED');self.assertFalse(q['approved'])
        self.m.add_line((0,4),(0,0));self.assertFalse(self.check()['candidates'])
    def test_hidden_overlap(self):
        self.panel();self.doc.layers.new('OFF').off()
        self.m.add_line((0,0),(0,4),dxfattribs={'layer':'OFF'})
        self.assertEqual(self.check()['status'],'HOLD')
    def test_associative(self):
        h=self.panel();h.dxf.associative=1
        self.assertEqual(self.check()['status'],'HOLD')
    def test_locked_owner(self):
        self.panel();self.doc.layers.get('0').lock()
        self.assertEqual(self.check()['status'],'HOLD')
    def test_units(self):
        self.doc.units=0;self.panel()
        with self.assertRaisesRegex(ValueError,'UNKNOWN_UNIT'):self.check()
    def test_wide_obstacle(self):
        self.panel()
        self.m.add_lwpolyline([(-1,2),(1,2)],dxfattribs={'const_width':.7})
        self.assertEqual(self.check()['status'],'HOLD')
    def test_batch_with_two_distinct_proofs(self):
        self.panel();self.panel(24)
        items=self.check()['candidates'];self.assertTrue(independent(items,.001))
        self.assertFalse(independent(items[:1]*2,.001))
        changes=[c['operation'] for c in items];outfile=self.p/'out.dxf'
        for c in changes[::-1]:self.m.add_line(*c['points'])
        self.doc.saveas(outfile);unchanged(self.src,outfile,changes)
        self.m.add_line((0,1),(2,3));self.doc.saveas(outfile)
        with self.assertRaises(ValueError):unchanged(self.src,outfile,changes)
    def test_two_proofs_same_area(self):
        self.panel();self.panel(20)
        a,b=self.check()['candidates'];b['operation']['points']=[[-5,2],[5,2]]
        self.assertFalse(independent([a,b],.001))
    def test_revision_binding(self):
        self.panel();self.check()
        out=self.p/'audit';review(out,dxf=self.src)
        report,_=load(out);self.assertEqual(report['version'],'1.8.3-preview')
        target=out/'report.json';target.write_text(target.read_text('utf8').replace('1.8.3-preview','1.8.1-local'),'utf8')
        with self.assertRaisesRegex(ValueError,'REVISION'):load(out)
    def test_batch_limit(self):
        for b in (True,0,17):
            with self.assertRaisesRegex(ValueError,'TILE_BATCH'):collect(self.p,self.p/'flow','unused',batch=b)

if __name__=='__main__':unittest.main()
