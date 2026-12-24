"""Negative controls for registered-view repair. Uses no external model or AutoCAD."""
import unittest,tempfile,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
import ezdxf,shapely as sh
from repair_views import LAYERS,restore,merged,views
from native14 import digest

class Guard(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/'in.dxf';self.dest=self.src.with_name('out.dxf')
        self.doc=ezdxf.new(units=ezdxf.units.MM)
        self.m=self.doc.modelspace();self.rows=[]
        self.view=dict(source_sha256='a'*64,source_revision='SRC-'+'a'*12,unit='mm')
        self.mark=self.m.add_text('MODEL   /   '+self.view['source_revision'])
        for layer in LAYERS:
            self.doc.layers.add(layer)
            self.rows.append([self.m.add_line((0,5*i),(100,5*i),dxfattribs=dict(layer=layer)) for i in range(20)])
        self.m.add_line((1,2),(12,2))
        self.capture()
    def capture(self):
        self.ref={l:merged([g for _,g in rows]) for l,rows in views(self.doc,self.view)[0].items()}
    def audit(self,hold=True,allow=True):
        self.doc.saveas(self.src)
        original=digest(self.src)
        report=restore(self.src,self.dest,self.view,self.ref,.05,allow,lambda:self.ref)
        self.assertEqual(original,digest(self.src))
        if hold:
            self.assertEqual(report['status'],'HOLD',report['pending'])
            self.assertFalse(self.dest.exists())
        return report
    def remove(self):
        self.m.delete_entity(self.rows[0][0])
    def add(self,a,b):
        return self.m.add_line(a,b,dxfattribs=dict(layer=LAYERS[0]))
    def test_match(self):
        self.assertEqual(self.audit(False)['status'],'MATCHED_SCOPE')
        self.assertFalse(self.dest.exists())
    def test_readonly(self):
        self.remove()
        self.assertEqual(len(self.audit(allow=False)['proposed']),1)
    def test_split(self):
        self.remove();self.add((0,0),(55,0));self.add((100,0),(55,0))
        self.assertEqual(self.audit(False)['status'],'MATCHED_SCOPE')
    def test_no_stamp(self):
        self.remove();self.m.delete_entity(self.mark)
        self.assertIn('UNCONFIRMED_SOURCE_REVISION',self.audit()['pending'])
    def test_colour(self):
        self.add((0,3),(7,3)).dxf.color=1
        self.assertIn('MIXED_OR_PROTECTED',self.audit()['pending'][0])
    def test_units(self):
        self.doc.units=ezdxf.units.IN
        with self.assertRaisesRegex(ValueError,'unit mismatch'):self.audit()
    def test_quarter_shift(self):
        for r in self.rows[0][:5]:r.translate(300,0,0)
        self.audit()
    def test_nearby_shift(self):
        self.rows[0][0].translate(0,.15,0)
        self.assertIn('CHECK_TRANSLATED_RUN',self.audit()['pending'][0])
    def test_rotation(self):
        for r in self.rows[0]:r.rotate_z(math.radians(.3))
        self.audit()
    def test_door_gap(self):
        self.remove();a=self.add((0,0),(23,0));self.add((23.075,0),(100,0))
        self.capture();self.m.delete_entity(a)
        self.add((23.01,1),(35,1))
        report=self.audit(False)
        self.assertEqual(report['status'],'REPAIRED_REVIEW')
        new=next(x for x in report['applied'] if x['op']=='add')
        self.assertAlmostEqual(new['length_mm'],23,places=5)
        geom=views(ezdxf.readfile(self.dest),self.view)[0][LAYERS[0]]
        self.assertTrue(all(g.distance(sh.Point(23.0375,0))>.03 for _,g in geom))
    def test_lock(self):
        self.doc.layers.get(LAYERS[0]).lock()
        with self.assertRaisesRegex(ValueError,'ineligible layer'):self.audit()
    def test_mixed_run(self):
        self.rows[0][0].dxf.end=(126,0)
        self.audit()
if __name__=='__main__':unittest.main()
