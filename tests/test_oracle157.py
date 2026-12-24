"""Manufactured inputs with analytic expected geometry, independent of all drafting code."""
from pathlib import Path
import math
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeTorus
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from oracle157 import check, view


def _box(x, y, z, dx, dy, dz):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


def _step(folder, name, *solids):
    output = folder/(name+'.step')
    builder = BRep_Builder()
    compound = TopoDS_Compound()
    builder.MakeCompound(compound)
    for solid in solids:
        builder.Add(compound, solid)
    writer = STEPControl_Writer()
    if (writer.Transfer(compound, STEPControl_AsIs) != IFSelect_RetDone
            or writer.Write(str(output)) != IFSelect_RetDone):
        raise RuntimeError('test STEP export')
    return output


EYE = np.eye(3)


class OffsetWitness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        # Three holes on three different rows, one with a counterbore.
        part = _box(-50,-28,0,100,56,14)
        material = sh.box(-50,-14,50,0)
        cls.bands = [[-55,-16,-10],[-16,15,8],[15,57,-6]]
        rear = []
        for x,y,r in [(-32,-10,5), (0,8,8), (33,-6,6)]:
            axis = gp_Ax2(gp_Pnt(x,y,-1),gp_Dir(0,0,1))
            part = BRepAlgoAPI_Cut(part, BRepPrimAPI_MakeCylinder(axis,r,16).Shape()).Shape()
            material = material.difference(sh.box(x-r,-14,x+r,0))
            if x==0:
                part = BRepAlgoAPI_Cut(part,BRepPrimAPI_MakeCylinder(axis,10,5).Shape()).Shape()
                material = material.difference(sh.box(x-10,-4,x+10,0))
                rear.append([(x-r,-4),(x+r,-4)])
            d=10 if x==0 else r
            rear.extend([[(x-d,0),(x+d,0)],[(x-r,-14),(x+r,-14)]])
        cls.part = _step(folder,'offset',part)
        cls.fill = material
        cls.rear = sh.MultiLineString(rear)
        cls.visible = material.boundary.union(cls.rear)
        cls.contact = _step(folder,'touch',_box(-20,-8,0,20,16,10),_box(0,-8,0,20,16,10))
        cls.overlap = _step(folder,'overlap',_box(-20,-8,0,20,16,10),_box(-3,-8,0,20,16,10))
        cls.assembly = _step(folder,'occlusion',_box(-20,-8,0,40,16,10),
                             _box(-6,-20,0,12,6,17),_box(-5,-28,0,8,4,13))
        cls.sphere = _step(folder,'sphere',BRepPrimAPI_MakeSphere(gp_Pnt(0,0,0),20.).Shape())
        cls.cone = _step(folder,'cone',BRepPrimAPI_MakeCone(7.,0.,6.).Shape())
        cls.torus = _step(folder,'torus',BRepPrimAPI_MakeTorus(12.,3.).Shape())
        cls.left = sh.box(-20,-10,0,0)
        cls.right = sh.box(0,-10,20,0)
        cls.plate = sh.box(-20,-10,20,0)
        cls.touching = cls.left.boundary.union(cls.right.boundary)
        cls.assembly_lines = cls.plate.boundary.union(
            sh.LineString([(-6,-10),(-6,-17),(6,-17),(6,-10)]))
        cls.assembly_cut = [[-30,0,-2],[0,30,3]]

    def verify(self, bands=None, fill=None, visible=None, frame=EYE):
        return check(self.part,frame,self.bands if bands is None else bands,
                     list(sh.get_parts(self.fill)) if fill is None else fill,
                     self.visible if visible is None else visible)

    def test_three_stations(self):
        z=self.verify()
        self.assertAlmostEqual(z['section_area_mm2'],852.)
        self.assertAlmostEqual(z['rear_mm'],96.,delta=.02)
        self.assertEqual(len(z['bands']),3)
        self.assertEqual(z['cut_bodies'],1)

    def test_cut_only(self):
        with self.assertRaisesRegex(ValueError,'MISSING_REAR'):
            self.verify(visible=self.fill.boundary)

    def test_omit_partial_hole_shoulder(self):
        with self.assertRaisesRegex(ValueError,'MISSING_REAR'):
            self.verify(visible=self.visible.difference(sh.box(2,-4.1,2.8,-3.9)))

    def test_gap_in_hatched_boundary(self):
        with self.assertRaisesRegex(ValueError,'MISSING_CUT'):
            self.verify(visible=self.visible.difference(sh.box(-16,-14.1,-13,-13.9)))

    def test_drop_unseen_station(self):
        with self.assertRaisesRegex(ValueError,'HATCH_ORIENTATION'):
            self.verify(bands=[[-55,-16,-10],[-16,15,7],[15,57,-6]])

    def test_turn_line_is_not_geometry(self):
        seam=sh.LineString([(-16,-14),(-16,0)])
        with self.assertRaisesRegex(ValueError,'EXTRA_INK'):
            self.verify(visible=self.visible.union(seam))

    def test_wrong_clipping_boundary(self):
        with self.assertRaisesRegex(ValueError,'HATCH_ORIENTATION'):
            self.verify(bands=[[-55,-16,-10],[-16,3,8],[3,57,-6]])

    def test_missing_strip(self):
        with self.assertRaisesRegex(ValueError,'BAND_CONTINUITY'):
            self.verify(bands=[[-55,-16,-10],[-15,15,8],[15,57,-6]])

    def test_overlap_strip(self):
        with self.assertRaisesRegex(ValueError,'BAND_CONTINUITY'):
            self.verify(bands=[[-55,-16,-10],[-17,15,8],[15,57,-6]])

    def test_short_strip(self):
        with self.assertRaisesRegex(ValueError,'BAND_EXTENT'):
            self.verify(bands=[[-40,-16,-10],[-16,15,8],[15,57,-6]])

    def test_reverse_strip(self):
        with self.assertRaisesRegex(ValueError,'BAND_WIDTH'):
            self.verify(bands=[[-55,-16,-10],[-16,-17,8],[-17,57,-6]])

    def test_reject_nan(self):
        with self.assertRaisesRegex(ValueError,'BANDS'):
            self.verify(bands=[[-55,-16,-10],[-16,15,math.nan],[15,57,-6]])

    def test_wrong_handedness(self):
        with self.assertRaisesRegex(ValueError,'FRAME'):
            self.verify(frame=np.diag([1,-1,1]))

    def test_double_fill(self):
        with self.assertRaisesRegex(ValueError,'DOUBLE_HATCH'):
            self.verify(fill=[self.fill,self.fill])

    def test_contact_line_required(self):
        z=check(self.contact,EYE,self.assembly_cut,[self.left,self.right],self.touching)
        self.assertEqual(z['solids'],2)
        self.assertEqual(z['cut_bodies'],2)
        with self.assertRaisesRegex(ValueError,'MISSING_CUT'):
            check(self.contact,EYE,self.assembly_cut,[self.left,self.right],self.plate.boundary)

    def test_contact_not_merged(self):
        with self.assertRaisesRegex(ValueError,'MISSING_HATCH_LOOP'):
            check(self.contact,EYE,self.assembly_cut,[self.plate],self.touching)

    def test_overlap_rejected_even_if_union_matches(self):
        with self.assertRaisesRegex(ValueError,'INTERFERENCE'):
            check(self.overlap,EYE,self.assembly_cut,[self.plate],self.plate.boundary)

    def test_global_occlusion(self):
        z=check(self.assembly,EYE,self.assembly_cut,[self.plate],self.assembly_lines)
        self.assertEqual(z['solids'],3)
        self.assertAlmostEqual(z['rear_mm'],26.,delta=.01)

    def test_hidden_body_edge(self):
        ghost=self.assembly_lines.union(sh.LineString([(-5,-13),(3,-13)]))
        with self.assertRaisesRegex(ValueError,'EXTRA_INK'):
            check(self.assembly,EYE,self.assembly_cut,[self.plate],ghost)

    def test_assembly_view(self):
        z=view(self.contact,EYE,sh.union_all([sh.box(-20,-8,0,8).boundary,
                                              sh.box(0,-8,20,8).boundary]))
        self.assertAlmostEqual(z['visible_mm'],128.)

    def test_wrong_view(self):
        with self.assertRaisesRegex(ValueError,'MISSING_VIEW'):
            view(self.contact,EYE,sh.box(-20,-8,20,8).boundary)

    def test_axial_cone_has_no_mesh_spokes(self):
        rim=sh.Point(0,0).buffer(7.,quad_segs=144).boundary
        z=view(self.cone,EYE,rim)
        self.assertAlmostEqual(z['visible_mm'],14*math.pi,delta=.05)
        with self.assertRaisesRegex(ValueError,'EXTRA_VIEW'):
            view(self.cone,EYE,rim.union(sh.LineString([(0,0),(.1,1.4)])))

    def test_side_view_cone_still_needs_real_generatrices(self):
        basis=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
        sides=sh.LineString([(-7,0),(0,6),(7,0),(-7,0)])
        view(self.cone,basis,sides)
        with self.assertRaisesRegex(ValueError,'MISSING_VIEW'):
            view(self.cone,basis,sh.LineString([(0,6),(7,0),(-7,0)]))

    def test_torus_inner_and_outer_silhouettes(self):
        inner=sh.Point(0,0).buffer(9,quad_segs=180).boundary
        outer=sh.Point(0,0).buffer(15,quad_segs=180).boundary
        z=view(self.torus,EYE,outer.union(inner))
        self.assertAlmostEqual(z['visible_mm'],48*math.pi,delta=.06)
        with self.assertRaisesRegex(ValueError,'MISSING_VIEW'):
            view(self.torus,EYE,outer)

    def test_spherical_view(self):
        circle=sh.Point(0,0).buffer(20,quad_segs=196)
        z=view(self.sphere,EYE,circle.boundary)
        self.assertAlmostEqual(z['visible_mm'],40*math.pi,delta=.05)

    def test_sphere_flattening_rejected(self):
        circle=sh.Point(0,0).buffer(20,quad_segs=8)
        with self.assertRaisesRegex(ValueError,'MISSING_VIEW'):
            view(self.sphere,EYE,circle.boundary)

    def test_curved_steps_and_hidden_half(self):
        # Plane cuts +-12 give equal cut circles of radius 16, but the
        # positive station retains the R20 equator. Only show its left side.
        inner=sh.Point(0,0).buffer(16,quad_segs=192)
        outer=sh.Point(0,0).buffer(20,quad_segs=192).boundary
        path=inner.boundary.union(outer.intersection(sh.box(-21,-21,0,21)))
        z=check(self.sphere,EYE,[[-21,0,12],[0,21,-12]],[inner],path)
        self.assertAlmostEqual(z['rear_mm'],20*math.pi,delta=.06)
        with self.assertRaisesRegex(ValueError,'MISSING_REAR'):
            check(self.sphere,EYE,[[-21,0,12],[0,21,-12]],[inner],inner.boundary)

if __name__=='__main__':
    unittest.main()
