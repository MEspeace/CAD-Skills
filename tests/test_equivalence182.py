"""Local geometric certificates. No CAD process, contract geometry or external files required."""
from pathlib import Path
import math
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
from OCP.TopAbs import TopAbs_FACE

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from geom190model import refs
from geom190 import _complete_revolution
from equivalence182 import bound_mode,normalize_curves
from equivalence182lines import line_proof,circle_proof
from equivalence182curves import _conic


def line(a,b,y=0.):
    return sh.LineString([(a,y),(b,y)])


class Proofs(unittest.TestCase):
    def test_coincident_components_on_every_subspan(self):
        geom={'a':line(0,10),'b':line(10,6),'c':line(0,6)}
        source=[('B1.E1',1,line(0,10),'REQUIRED'),('B2.F1',2,line(0,6),'REQUIRED'),
                ('B3.F1',3,line(10,6),'REQUIRED')]
        proof=line_proof('a',geom,source,False,.025)
        self.assertEqual(len(proof['occupancy']),2)
        self.assertIsNone(line_proof('a',geom,source[:-1],False,.025))
        self.assertIsNone(line_proof('a',dict(geom,d=line(4,8)),source,False,.025))
        self.assertIsNone(line_proof('a',geom,source[:-1]+[('B3.F1',3,line(10,6.147),'REQUIRED')],False,.025))

    def test_g1_needs_active_policy_and_its_own_source(self):
        geom={'a':line(0,10),'b':line(10,0)}
        source=[('B1.E1',1,line(0,10),'G1'),('B1.E2',2,line(0,10),'G1')]
        self.assertIsNone(line_proof('a',geom,source,False,.025))
        self.assertEqual(len(line_proof('b',geom,source,True,.025)['tangent_edges']),2)
        self.assertIsNone(line_proof('a',geom,[source[0]]*2,True,.025))
        self.assertIsNone(line_proof('a',dict(geom,a=line(0,10,.001)),source,True,.025))

    def test_circle_full_span_and_distinct_owners(self):
        def ring(a,b):
            t=np.linspace(a,b,513)
            return sh.LineString(np.c_[np.cos(t),np.sin(t)]*8)
        q=ring(0,math.tau)
        actual={'A':q,'B':q.reverse()}
        expected=[('B1.E1',1,ring(0,math.pi),'REQUIRED'),('B1.E2',2,ring(math.pi,math.tau),'REQUIRED'),
                  ('B2.E5',3,q,'REQUIRED')]
        self.assertTrue(circle_proof('A',actual,expected,.025))
        self.assertIsNone(circle_proof('A',actual,expected[1:],.025))
        self.assertIsNone(circle_proof('A',dict(actual,C=q),expected,.025))

    def test_wrong_branch_missing_vertex_displacement_and_wrong_occlusion(self):
        mat=np.diag([8.,4.]);center=np.zeros(2)
        def project(angles):
            return np.c_[np.cos(angles),np.sin(angles)]@mat
        ring=[(center,mat,['B1.E3'])]
        t=np.linspace(.03,2,15);observed=project(t)
        expected=project(np.linspace(.03,2,512))
        source=[('B1.E3',sh.LineString(expected))]
        fn=lambda raw,kind='LWPOLYLINE',live=source:_conic(observed,raw,kind,ring,live,.025)
        self.assertIsNotNone(fn(observed[::-1]))
        self.assertIsNone(fn(np.delete(observed,5,axis=0)))
        moved=observed.copy();moved[8,1]+=.001
        self.assertIsNone(fn(moved))
        self.assertIsNone(fn(project(np.linspace(.03,2-math.tau,64)),'ARC'))
        self.assertIsNone(fn(observed,live=[('B1.E3',sh.LineString(expected[:-20]))]))
        self.assertIsNone(fn(observed,live=[('B1.E2',sh.LineString(expected))]))

    def test_native_pose_and_mode_mismatch(self):
        frame=np.eye(3).tolist()
        v=dict(frame=frame,scale=.5,origin_mm=[10,20],hidden_layer='hid')
        mode=dict(transform=[1,0,0,0,1,0,0,0,1,.01,.02,0,.5],display_mode=1,show_hidden=True)
        data=dict(views=[mode],sha256='a'*64)
        self.assertIs(bound_mode(v,0,data),mode)
        for field,value in [('hidden_layer',None),('scale',1.),('origin_mm',[10,21]),('frame',np.diag([-1,1,1]).tolist())]:
            with self.assertRaises(ValueError):bound_mode(dict(v,**{field:value}),0,data)

    def test_untrusted_export_never_corrected(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'source.dxf'
            target=Path(folder)/'new.dxf'
            p.write_bytes(b'not the bound export')
            r=normalize_curves(None,p,[],{'dxf_sha256':'f'*64},target)
            self.assertEqual((r['status'],target.exists()),('HOLD',False))
            self.assertEqual(p.read_bytes(),b'not the bound export')

    def test_exact_rim_support_and_trim_rejection(self):
        for turn in [math.tau,math.pi]:
            body=BRepPrimAPI_MakeCone(1.,1.95,.95,turn).Shape()
            faces=list(refs(body,TopAbs_FACE))
            if turn==math.pi:
                for f in faces:
                    with self.assertRaises(ValueError):_complete_revolution(f)
            else:
                points,report=_complete_revolution(faces[0])
                self.assertAlmostEqual(report['actual_area_mm2'],report['full_area_mm2'],places=7)
                self.assertGreater(len(points),200)


if __name__=='__main__':
    unittest.main()
