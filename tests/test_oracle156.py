"""Analytic, deliberately asymmetric fixture. No drafting module is imported."""
import sys
from pathlib import Path
import tempfile
import unittest

import numpy as np
import shapely as sh
from shapely.affinity import scale
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from oracle156 import check


def _fixture(path):
    def post(x, y, r, top):
        axis = gp_Ax2(gp_Pnt(x, y, -1), gp_Dir(0, 0, 1))
        return BRepPrimAPI_MakeCylinder(axis, r, top+1).Shape()

    body = BRepPrimAPI_MakeBox(gp_Pnt(-50, -32, 0), 100, 64, 14).Shape()
    body = BRepAlgoAPI_Cut(body, post(7, 0, 4, 17)).Shape()
    body = BRepAlgoAPI_Cut(body, post(7, 0, 8, 5)).Shape()
    # The retained boss at y=-15 is partly covered by the plate in front of
    # it. The second boss, on the near side at y=16, must be entirely absent.
    # An additional small boss lies inside the tall one's projected silhouette.
    # Its entire projected top edge must be suppressed by depth clipping.
    for x, y, radius, height in [(-24, -15, 8, 22), (29, 16, 5, 17), (-24, -27, 3, 20)]:
        axis = gp_Ax2(gp_Pnt(x, y, 12), gp_Dir(0, 0, 1))
        boss = BRepPrimAPI_MakeCylinder(axis, radius, height-12).Shape()
        body = BRepAlgoAPI_Fuse(body, boss).Shape()
    writer = STEPControl_Writer()
    if (writer.Transfer(body, STEPControl_AsIs) != IFSelect_RetDone or
            writer.Write(str(path)) != IFSelect_RetDone):
        raise RuntimeError('test STEP export')


class SectionOracle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.step = Path(tmp.name)/'asymmetric.step'
        _fixture(cls.step)
        void = sh.box(-1, -5, 15, 0).union(sh.box(3, -14, 11, 0))
        cls.mat = sh.box(-50, -14, 50, 0).difference(void)
        cls.rear = sh.MultiLineString([[(-1, 0), (15, 0)], [(3, -5), (11, -5)],
                                       [(3, -14), (11, -14)],
                                       [(-32, -14), (-32, -22), (-16, -22), (-16, -14)]])
        cls.outline = cls.mat.boundary.union(cls.rear)

    def verify(self, mat=None, visible=None, frame=None, y=0):
        return check(self.step, np.eye(3) if frame is None else frame, y,
                     self.mat if mat is None else mat, self.outline if visible is None else visible)

    def test_counterbore_with_rear_boss(self):
        reading = self.verify()
        self.assertAlmostEqual(reading['section_area_mm2'], 1248.)
        self.assertAlmostEqual(reading['rear_mm'], 64., delta=.02)

    def test_mirrored_hatch_and_all_edges(self):
        with self.assertRaisesRegex(ValueError, 'FILL_OR_ORIENTATION'):
            self.verify(scale(self.mat, 1, -1, origin=(0, -7)),
                        scale(self.outline, 1, -1, origin=(0, -7)))

    def test_material_only_not_full_section(self):
        with self.assertRaisesRegex(ValueError, 'MISSING_REAR'):
            self.verify(visible=self.mat.boundary)

    def test_bridge_lost(self):
        with self.assertRaisesRegex(ValueError, 'MISSING_REAR'):
            self.verify(visible=self.outline.difference(sh.box(5, -6, 9, -4)))

    def test_cut_rim_lost(self):
        with self.assertRaisesRegex(ValueError, 'MISSING_CUT'):
            self.verify(visible=self.outline.difference(sh.box(24, -1, 25, 1)))

    def test_wrong_side_boss(self):
        moved = self.outline.difference(sh.box(-33, -23, -15, -14.01))
        moved = moved.union(sh.LineString([(24, -14), (24, -17), (34, -17), (34, -14)]))
        with self.assertRaisesRegex(ValueError, 'MISSING_REAR'):
            self.verify(visible=moved)

    def test_hidden_line_present(self):
        with self.assertRaisesRegex(ValueError, 'EXTRA_INK'):
            self.verify(visible=self.outline.union(sh.LineString([(-16, -14), (-16, -12)])))

    def test_fill_spills_into_hole(self):
        with self.assertRaisesRegex(ValueError, 'FILL_OR_ORIENTATION'):
            self.verify(mat=self.mat.union(sh.box(0, -3, 4, -2)))

    def test_wrong_station(self):
        with self.assertRaisesRegex(ValueError, 'FILL_OR_ORIENTATION'):
            self.verify(y=2)

    def test_reversed_direction_with_correct_handedness(self):
        # V=-Y means the original positive-Y half remains. Its offset boss
        # has a different size and position, although the cut shape matches.
        frame = np.diag([1., -1., -1.])
        material = scale(self.mat, 1, -1, origin=(0, 0))
        bridges = sh.MultiLineString([[(-1, 0), (15, 0)], [(3, 5), (11, 5)], [(3, 14), (11, 14)]])
        boss = sh.LineString([(24, 14), (24, 17), (34, 17), (34, 14)])
        self.verify(material, material.boundary.union(bridges).union(boss), frame)
        with self.assertRaisesRegex(ValueError, 'MISSING_REAR'):
            self.verify(material, scale(self.outline, 1, -1, origin=(0, 0)), frame)

    def test_occluded_boss(self):
        with self.assertRaisesRegex(ValueError, 'EXTRA_INK'):
            self.verify(visible=self.outline.union(sh.LineString([(-27, -20), (-21, -20)])))

    def test_through_hole_depth_axis(self):
        base = BRepPrimAPI_MakeBox(gp_Pnt(-20, -8, -12), 40, 16, 24).Shape()
        axis = gp_Ax2(gp_Pnt(0, -9, 0), gp_Dir(0, 1, 0))
        bore = BRepPrimAPI_MakeCylinder(axis, 6, 18).Shape()
        part = BRepAlgoAPI_Cut(base, bore).Shape()
        path = self.step.with_name('straight.step')
        writer = STEPControl_Writer()
        self.assertEqual(writer.Transfer(part, STEPControl_AsIs), IFSelect_RetDone)
        self.assertEqual(writer.Write(str(path)), IFSelect_RetDone)
        outer = sh.box(-20, -12, 20, 12)
        fill = outer.difference(sh.Point(0, 0).buffer(6, quad_segs=64))
        observed = check(path, np.eye(3), 0., fill, fill.boundary)
        self.assertAlmostEqual(observed['rear_mm'], 0., delta=.002)
        with self.assertRaisesRegex(ValueError, 'FILL_OR_ORIENTATION'):
            check(path, np.eye(3), 0., outer, fill.boundary)

    def test_left_handed_basis(self):
        with self.assertRaisesRegex(ValueError, 'NOT_RIGHT_HANDED'):
            self.verify(frame=np.diag([1., 1., -1.]))


if __name__ == '__main__':
    unittest.main()
