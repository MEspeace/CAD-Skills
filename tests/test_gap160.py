"""Local assembly support and retained false-negative controls, without AutoCAD."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh
from OCP.BRep import BRep_Builder
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from gap160 import recover
from gap160check import view


def assembly(parts):
    builder=BRep_Builder()
    result=TopoDS_Compound()
    builder.MakeCompound(result)
    for part in parts:builder.Add(result,part)
    return result


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.axis=np.array([1.,0.,0.])
        self.right=np.array([0.,0.,1.])
        self.front=sh.LineString([(0,5),(7,5)])
        self.rear=sh.LineString([(2,5),(10,5)])
        self.parts=[BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,0,0),gp_Dir(0,0,1)),5,h).Shape()
                    for x,h in ((10.,7.),(-10.,10.))]

    def recover(self):
        return recover(assembly(self.parts),self.parts,self.axis,self.right,self.front,self.rear)

    def test_partially_exposed(self):
        ink,evidence=self.recover()
        self.assertAlmostEqual(evidence['added_mm'],3.)
        self.assertEqual(evidence['segments'][0]['body'],2)
        self.assertAlmostEqual(ink.length,10.)
        self.assertGreater(evidence['rays'],0)

    def test_other_axial_station_is_irrelevant(self):
        self.parts.append(BRepPrimAPI_MakeBox(gp_Pnt(16,-9,13),gp_Pnt(19,-1,18)).Shape())
        self.assertAlmostEqual(self.recover()[1]['added_mm'],3.)

    def test_occluding_foreground_plate(self):
        self.parts.append(BRepPrimAPI_MakeBox(gp_Pnt(16,-9,7),gp_Pnt(19,-1,11)).Shape())
        self.assertEqual(self.recover()[1]['added_mm'],0.)

    def test_interior_parallel_edge(self):
        self.rear=sh.LineString([(2,4.999),(10,4.999)])
        self.assertEqual(self.recover()[1]['added_mm'],0.)

    def test_no_evidence_no_new_ink(self):
        self.rear=sh.LineString()
        self.assertEqual(self.recover()[1]['added_mm'],0.)

    def test_no_duplicate(self):
        ink,_=self.recover()
        self.front=ink
        self.assertEqual(self.recover()[1]['added_mm'],0.)

    def test_axis_swap(self):
        self.right=np.array([0.,-1.,0.])
        self.front=sh.LineString([(5,0),(5,-7)])
        self.rear=sh.LineString([(5,-2),(5,-10)])
        self.assertAlmostEqual(self.recover()[1]['added_mm'],3.)

    def test_tolerance_increase_refused(self):
        with self.assertRaisesRegex(ValueError,'GAP160_TOLERANCE'):
            view(Path('unused'),np.eye(3),self.front,tol=.025001)

    def test_missing_real_edge_cannot_be_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'box.step'
            writer=STEPControl_Writer()
            solid=BRepPrimAPI_MakeBox(10.,10.,1.).Shape()
            self.assertEqual(writer.Transfer(solid,STEPControl_AsIs),IFSelect_RetDone)
            self.assertEqual(writer.Write(str(path)),IFSelect_RetDone)
            boundary=sh.box(0.,0.,10.,10.).boundary
            self.assertAlmostEqual(view(path,np.eye(3),boundary)['missing_mm'],0.)
            missed=boundary.difference(sh.box(3.,-.5,3.4,.5))
            with self.assertRaisesRegex(ValueError,'MISSING_VIEW'):
                view(path,np.eye(3),missed)
