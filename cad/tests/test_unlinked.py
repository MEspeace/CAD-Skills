"""Synthetic references with no CAD installation or network dependency."""
import sys,unittest,tempfile,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
import ezdxf,numpy as np,shapely as sh
from native14 import digest
from unlinked import evaluate,redundant,inspected
from native_curves import replay
from ezdxf.math import Matrix44

class Anonymous(unittest.TestCase):
    def setUp(self):
        self.doc=ezdxf.new('R2018',units=4)
        self.m=self.doc.modelspace()
        self.doc.layers.add('NEW')
        self.edges=[]
        for i in range(23):
            a=[i*6.,(i*i)%17];b=[i*6.+1,i*1.1+9]
            self.edges.append([a,b])
            self.m.add_line(a,b,dxfattribs={'layer':'NEW'})
        self.entry=dict(paths=self.edges,source_sha256='a'*64,id='alpha',tol=.01)
        self.extra=dict(paths=[[[9*i,i],[i+2,92.]] for i in range(9)],source_sha256='b'*64,id='other',tol=.01)
        self.bank=[self.extra,self.entry]
    def check(self):
        return evaluate(self.doc,self.bank,True,'NEW')
    def test_control(self):
        self.assertEqual(self.check()['status'],'MATCHED_SCOPE')
    def test_absent(self):
        self.assertEqual(evaluate(self.doc,[self.extra])['status'],'HOLD')
    def test_read_only(self):
        self.m.delete_entity(self.m[0]);r=evaluate(self.doc,self.bank)
        self.assertEqual(r['status'],'HOLD')
        self.assertEqual(len(r['proposed']),1)
        self.assertFalse(r['applied'])
    def test_wrong_layer(self):
        self.m.delete_entity(self.m[0])
        self.assertFalse(evaluate(self.doc,self.bank,True,'OTHER')['applied'])
    def test_tie(self):
        self.bank.append(dict(self.entry,id='same'))
        self.assertIn('AMBIGUOUS',self.check()['pending'])
    def test_mirror(self):
        for e in self.m:e.transform(Matrix44.scale(-1,1,1))
        self.assertEqual(self.check()['status'],'HOLD')
    def test_rotate(self):
        self.m.delete_entity(self.m[2])
        for e in self.m:e.transform(Matrix44.z_rotate(math.pi/2)@Matrix44.translate(812.125,94.32,0))
        self.assertEqual(self.check()['status'],'REPAIRED_REVIEW')
        self.assertEqual(self.check()['status'],'MATCHED_SCOPE')
    def test_native_extra(self):
        self.m.add_ellipse((12,2),major_axis=(1,1),ratio=.6,dxfattribs={'layer':'NEW'})
        r=self.check()
        self.assertEqual(r['applied'][0]['entity'],'ELLIPSE')
    def test_duplicate(self):
        a,b=self.edges[3]
        self.m.add_line(b,a,dxfattribs={'layer':'NEW'})
        self.assertEqual(self.check()['applied'][0]['op'],'redundant')
    def test_close(self):
        a,b=np.array(self.edges[3])
        self.m.add_line(a+[.003,0],b+[.003,0],dxfattribs={'layer':'NEW'})
        self.assertIn('NEAR_DUPLICATE',self.check()['pending'])
    def test_mixed_style(self):
        a,b=self.edges[3]
        self.m.add_line(a,b,dxfattribs={'layer':'NEW','color':2})
        self.assertIn('PROTECTED_COINCIDENCE',self.check()['pending'])
    def test_other_layer(self):
        self.m.add_line(*self.edges[5])
        self.assertEqual(self.check()['status'],'MATCHED_SCOPE')
    def test_overhang(self):
        a,b=np.array(self.edges[0]);self.m.add_line(a+.5*(b-a),a+1.5*(b-a),dxfattribs={'layer':'NEW'})
        self.assertEqual(self.check()['status'],'HOLD')
    def test_units(self):
        self.doc.units=0
        with self.assertRaisesRegex(ValueError,'units'):self.check()
    def test_curve_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);e=self.m.add_spline([(4,0),(7,1),(12,5),(15,-2)],dxfattribs={'layer':'NEW'})
            self.doc.saveas(p/'a.dxf');self.m.delete_entity(e);self.doc.saveas(p/'b.dxf')
            self.assertEqual(replay(p/'a.dxf','0'*64,p/'b.dxf','NEW',p/'blocked',True)['status'],'HOLD')
            res=replay(p/'a.dxf',digest(p/'a.dxf'),p/'b.dxf','NEW',p/'out',True)
            self.assertEqual(res['applied'][0]['entity'],'SPLINE')
if __name__=='__main__':unittest.main()
