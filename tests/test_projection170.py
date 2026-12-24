"""Reread real STEP. Deliberately decouple IDs, requirements, projections and checks."""
from pathlib import Path
import copy,sys,tempfile,unittest
from unittest.mock import patch
import ezdxf
import numpy as np
import shapely as sh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from brief161parse import parse
from brief161model import model
from brief161draw import prepare
from projection170 import views
from projection170check import _model,_views,_foreign


TEXT=('Draw a plate with length 170, width 100, thickness 16. Units mm. Origin bottom left. '
      'Remove lower right corner through step width 30 height 18. '
      'Top edge centered at X=88: rectangular through notch width 34 depth 16. '
      'Center (35,48): vertical obround through slot overall length 56 width 14. '
      'Front face center (127,37): flat bottom blind hole diameter 16 depth 6. '
      'Front face center (127,71): through hole diameter 8 with counterbore diameter 16 depth 4.')


class StepFirst(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.step=cls.root/'source.step'
        cls.req=parse(TEXT,'CN-M','first')
        model(cls.req,cls.step)
        cls.plan=prepare(cls.req,cls.step,cls.root/'page','SEAT')
        cls.path=cls.root/'page/draft.dxf'
        cls.size,cls.refs,cls.rounds,cls.cuts=_model(cls.step)
        cls.origins=np.array([[85,125],[85,85],[55,125]],dtype=float)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def verify(self,doc):
        return _views(doc,1.,self.origins,self.refs,self.rounds)

    def test_rounds_and_open_edges(self):
        # HLR is not available to the audit, even when the drafting code is broken.
        with patch('projection170._projection',side_effect=AssertionError):
            _,_,_,cuts=_model(self.step)
            evidence=self.verify(ezdxf.readfile(self.path))
        self.assertEqual((evidence['circles'],evidence['arcs']),(3,2))
        self.assertCountEqual([f[0] for f in cuts],['STEP','EDGE','S-Y','BLIND','CB'])
        self.assertEqual(sum(v['hidden_missing_mm'] for v in evidence['views']),0.)
        self.assertEqual(evidence['views'][0]['hidden'],0)

    def test_right_handed_views(self):
        # A step on the lower right is hidden from +Y and seen from +X.
        self.assertTrue(sh.Point(140,-8).distance(self.refs[1][1])<1.e-7)
        self.assertTrue(sh.Point(140,-8).distance(self.refs[1][0])>1.)
        self.assertTrue(sh.Point(-8,18).distance(self.refs[2][0])<1.e-7)
        # Two different feature depths at one X station must not swallow inner shoulders.
        self.assertTrue(sh.Point(127,-10).distance(self.refs[1][1])<1.e-7)
        self.assertTrue(sh.Point(127,-12).distance(self.refs[1][1])<1.e-7)

    def test_stale_requirement_cannot_draw_a_path(self):
        for i,field in [(0,'x'),(1,'a'),(2,'b'),(3,'depth'),(4,'a')]:
            req=copy.deepcopy(self.req)
            req['features'][i][field]+=.05
            with self.subTest(i=i),self.assertRaisesRegex(ValueError,'NO_UNIQUE_VOID'):
                prepare(req,self.step,self.root/'stale','STALE')
        self.assertFalse((self.root/'stale').exists())

    def test_geometry_changes_when_step_changes(self):
        step=self.root/'shifted.step'
        req=copy.deepcopy(self.req)
        req['features'][2]['x']+=3.
        model(req,step)
        def arc_x(p):return sorted(round(pos[0],6) for pos,r,arc in views(p)[2] if arc)
        self.assertEqual(arc_x(self.step),[35.,35.])
        self.assertEqual(arc_x(step),[38.,38.])
        with self.assertRaisesRegex(ValueError,'NO_UNIQUE_VOID'):
            prepare(self.req,step,self.root/'invalid','STALE')

    def test_unlisted_feature(self):
        stale=copy.deepcopy(self.req)
        stale['features'].pop(-1)
        with self.assertRaisesRegex(ValueError,'UNREGISTERED'):
            prepare(stale,self.step,self.root/'missing','UNLISTED')

    def test_duplicate(self):
        doc=ezdxf.readfile(self.path)
        d=next(iter(doc.modelspace().query('LWPOLYLINE[layer=="V01"]')))
        doc.modelspace().add_entity(d.copy())
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):
            self.verify(doc)

    def test_misplaced_curve(self):
        doc=ezdxf.readfile(self.path)
        arc=next(iter(doc.modelspace().query('ARC')))
        arc.dxf.start_angle,arc.dxf.end_angle=arc.dxf.end_angle,arc.dxf.start_angle
        with self.assertRaisesRegex(ValueError,'WRONG_ROUND_OR_SWEEP'):
            self.verify(doc)

    def test_wrong_linetype(self):
        doc=ezdxf.readfile(self.path)
        doc.layers.get('V02-HID').dxf.linetype='Continuous'
        with self.assertRaisesRegex(ValueError,'LINETYPE'):
            self.verify(doc)

    def test_missing_wall(self):
        doc=ezdxf.readfile(self.path);m=doc.modelspace()
        m.delete_entity(next(iter(m.query('*[layer=="V03-HID"]'))))
        with self.assertRaisesRegex(ValueError,'HIDDEN_3'):
            self.verify(doc)

    def test_marker_on_an_unmanaged_layer(self):
        doc=ezdxf.readfile(self.path)
        doc.modelspace().add_line((100,150),(106,150),dxfattribs={'layer':'fine'})
        with self.assertRaisesRegex(ValueError,'UNMANAGED_STROKE'):
            _foreign(doc,1.,self.origins,self.refs)

    def test_third_angle_inches(self):
        req=copy.deepcopy(self.req)
        req.update(profile='US-M',projection='third')
        folder=self.root/'us'
        prepare(req,self.step,folder,'IMPERIAL')
        doc=ezdxf.readfile(folder/'draft.dxf')
        self.assertEqual(doc.units,1)
        _views(doc,25.4,np.array([[50,72],[50,227],[265,72]]),self.refs,self.rounds)
        with self.assertRaises(ValueError):
            _views(doc,1.,self.origins,self.refs,self.rounds)
