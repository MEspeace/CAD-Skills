"""Analytic STEP fixtures for face identity, oblique axes, cones, seams and evidence tampering."""
import copy,json,math,sys,tempfile,unittest
from pathlib import Path
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeCone
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs,STEPControl_Writer
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import face160,face160check,size159
from draft_check import check_page

def export(path,body):
    w=STEPControl_Writer()
    if w.Transfer(body,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(path))!=IFSelect_RetDone:
        raise ValueError('STEP export failed')
    return path

class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work=tempfile.TemporaryDirectory();cls.addClassCleanup(work.cleanup)
        cls.h=Path(work.name);axis=gp_Ax2(gp_Pnt(9,8,7),gp_Dir(3,0,4))
        cls.cyl=export(cls.h/'tilted.step',BRepPrimAPI_MakeCylinder(axis,8.,24.).Shape())
        cls.cone=export(cls.h/'frustum.step',BRepPrimAPI_MakeCone(axis,11.,5.,16.).Shape())
        cls.box=export(cls.h/'box.step',BRepPrimAPI_MakeBox(80.,45.,24.).Shape())
        tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0.,23.,-1.),gp_Dir(0,0,1)),6.,28.).Shape()
        cls.notch=export(cls.h/'notch.step',BRepAlgoAPI_Cut(BRepPrimAPI_MakeBox(80.,45.,24.).Shape(),tool).Shape())
        cls.prior=size159.register(cls.cyl)
        cls.raw=face160.pages(cls.cyl,'CN-M','CYLINDER',prior=cls.prior)[1]
        cls.poly=face160.pages(cls.cone,'US-M','CONE')[1]

    def changed(self,code,mut):
        x=copy.deepcopy(self.raw)
        mut(x)
        with self.assertRaisesRegex(ValueError,code):face160check.inspect(self.cyl,self.prior,x)

    def test_oblique_cylinder(self):
        c=next(x for x in self.raw['faces'] if x['kind']=='OBLIQUE')
        self.assertAlmostEqual(c['size_mm'],16.,places=6)
        self.assertAlmostEqual(c['run_mm'],24.,places=6)
        self.assertAlmostEqual(c['angle_deg'],math.degrees(math.atan2(3.,4.)),places=6)
        self.assertAlmostEqual(c['area_fraction'],1.,places=5)
        self.assertTrue(np.allclose(c['axis'],[.6,0,.8]))
        self.assertAlmostEqual(c['perimeter_mm'],2*math.pi*16.,places=5)
        self.assertFalse(c['design_approval'])

    def test_seed_and_order(self):
        self.assertEqual(self.raw['original_ids'],self.prior['review_faces'])
        evidence=face160check.inspect(self.cyl,self.prior,self.raw)
        self.assertEqual([q['face'] for q in evidence],self.prior['review_faces'])
        self.assertEqual({t['evidence'] for t in evidence},{'analytic'})

    def test_axial_cone(self):
        q=next(x for x in self.poly['faces'] if x['kind']=='CONE')
        self.assertAlmostEqual(q['angle_deg'],2*math.degrees(math.atan2(6,16)),places=6)
        self.assertAlmostEqual(q['run_mm'],16.,places=6)
        self.assertAlmostEqual(q['size_mm'],22.,places=6)
        face160check.inspect(self.cone,None,self.poly)

    def test_notch_is_not_a_bore(self):
        pages,r=face160.pages(self.notch,'CN-M','NOTCH')
        x=next(t for t in r['faces'] if t['type']=='Cylinder')
        self.assertAlmostEqual(x['size_mm'],12.)
        # A STEP writer can split the same half-round notch at the periodic seam.
        arcs=[q for q in r['faces'] if q['type']=='Cylinder']
        self.assertTrue(all(q['area_fraction']<1. for q in arcs))
        self.assertAlmostEqual(sum(q['area_fraction'] for q in arcs),.5,places=5)
        self.assertFalse(x['design_approval'])
        face160check.inspect(self.notch,None,r)

    def test_no_unnecessary_page(self):
        p,r=face160.pages(self.box,'EN-M','BOX')
        self.assertEqual((p,r['pages']),([],0))
        self.assertEqual(face160.check(self.box,'EN-M',[])['faces'],0)
        with self.assertRaisesRegex(ValueError,'MISSING_PAGE'):face160.check(self.cyl,'EN-M',[])

    def test_native_plan_in_both_units(self):
        for key,unit in [('CN-M','mm'),('US-M','in')]:
            pp,r=face160.pages(self.cyl,key,'TILTED',3,prior=self.prior)
            dest=self.h/key;plan=pp[0].build(dest)
            self.assertEqual(plan['unit'],unit)
            self.assertEqual(check_page(dest,plan,False)['dimensions'],2)
            self.assertEqual(json.loads((dest/'face160.json').read_text('utf8')),r)

    def test_duplicate_face(self):
        self.changed('ID_COVERAGE',lambda x:x['faces'].__setitem__(1,x['faces'][0]))

    def test_moved_axis(self):
        def change(x):
            c=next(q for q in x['faces'] if q['type']=='Cylinder')
            c['line_origin_mm'][2]+=.2
        self.changed('AXIS_LOCATION',change)

    def test_wrong_radius(self):
        self.changed('DIA',lambda x:next(q for q in x['faces'] if q['type']=='Cylinder').update(size_mm=16.2))

    def test_wrong_inclination(self):
        self.changed('PLANE_ANGLE',lambda x:next(q for q in x['faces'] if q['type']=='Plane').update(angle_deg=30.))

    def test_missing_edge(self):
        self.changed('MISSING_BOUNDARY',lambda x:x['faces'][0]['wires'][0]['edges'].pop())

    def test_off_surface_site(self):
        self.changed('SITE_XYZ_NORMAL',lambda x:x['faces'][0]['samples'][0].update(xyz_mm=[0.,0.,0.]))

    def test_wrong_baseline(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_MISMATCH'):
            face160.pages(self.cone,'DE-M','PROBE',prior=self.prior)

    def test_wrong_approval(self):
        self.changed('BOUNDS_OR_STATUS',lambda x:x['faces'][0].update(design_approval=True))
