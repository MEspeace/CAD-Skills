"""Recover straight cylindrical silhouettes on a proven local assembly support plane.

This generator never reads the projection verifier, defects, sample coordinates,
filenames or drawing manifests. The same straight stroke can have several depth
owners. Visibility belongs to the combined envelope, not the first owner.
"""
from __future__ import annotations

import math

import numpy as np
import shapely as sh
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_FACE, TopAbs_IN, TopAbs_REVERSED
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Pnt2d

from derive14 import g
from repair_views import lines


# ifc_cut.grouped quantizes HLR coordinates to this exact drawing grid.
GRID = 1.e-5
EPS = GRID * .51


def _bounds(solid):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(solid, box, False, False)
    return np.array([box.CornerMin().Coord(), box.CornerMax().Coord()])


def _segments(geom, support):
    """Screen-axis linework only. No promotion of interior or curved traces."""
    for path in lines(geom):
        pts = np.array(path.coords)
        for a, b in zip(pts, pts[1:]):
            k = int(np.argmax(abs(b - a)))
            j = 1 - k
            if abs(b[k] - a[k]) <= 2 * GRID or abs(b[j] - a[j]) > 1.e-9:
                continue
            for side in (0, 1):
                if np.min(abs(a[j] - support[:,side,j])) <= EPS:
                    yield k, side, sh.LineString([a, b])


def _barrels(solids, basis, k, side, level):
    """Analytic tangent generators, including periodic UV coordinates."""
    along = basis[k]
    normal = basis[1-k] * (2*side - 1)
    for owner, solid in enumerate(solids, 1):
        for fid, face in enumerate(g.sub(solid, TopAbs_FACE, g.TopoDS.Face), 1):
            if face.Orientation() == TopAbs_REVERSED:
                continue
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() != GeomAbs_Cylinder:
                continue
            cyl = surface.Cylinder()
            direction = np.array(cyl.Axis().Direction().Coord())
            if np.linalg.norm(np.cross(direction, along)) > 1.e-9:
                continue
            base = np.array(cyl.Location().Coord())
            r = cyl.Radius()
            tangent = base + normal*r
            if abs(tangent @ basis[1-k] - level) > 3.e-7:
                continue
            uv = math.atan2(normal @ cyl.YAxis().Direction().Coord(), normal @ cyl.XAxis().Direction().Coord())
            first, last = surface.FirstUParameter(), surface.LastUParameter()
            uv += math.ceil((first-uv)/math.tau) * math.tau
            if not first+1.e-8 < uv < last-1.e-8:
                # A UV seam or trim edge needs separate topological proof.
                continue
            yield face, owner, fid, uv, tangent, direction, r


def recover(body, solids, axis, right, face, hidden):
    """Return augmented visible ink and a JSON-safe evidence record.

    Only an existing HLR hidden trace on the outer support of all solids
    intersecting the axial interval can qualify. Exact face membership and straddling STEP rays are additional
    safeguards. Interior occluded linework is left untouched.
    """
    info = dict(candidates=0, rays=0, added_mm=0., segments=[])
    if len(solids) < 2 or hidden.is_empty:
        return face, info
    basis = np.array([right, np.cross(axis, right), axis], dtype=float)
    if not np.allclose(abs(basis).max(1), 1., atol=1.e-12, rtol=0):
        return face, info
    support = np.sort(_bounds(body) @ basis.T, axis=0)
    boxes = np.asarray([np.sort(_bounds(s) @ basis.T,axis=0) for s in solids])
    remaining = []
    for k, side, stroke in _segments(hidden, boxes):
        # Collinear overlap is subtracted exactly. A buffer would also trim
        # genuine short runs at a near-tangent arc or a neighbouring shoulder.
        for gap in lines(sh.difference(stroke, face, grid_size=GRID)):
            if gap.length <= 2*GRID:
                continue
            lo,hi = sorted(np.array(gap.bounds)[[k,k+2]])
            local = boxes[(boxes[:,1,k]>=lo-EPS) & (boxes[:,0,k]<=hi+EPS)]
            if not len(local):
                continue
            level = local[:,side,1-k].max() if side else local[:,side,1-k].min()
            if abs(gap.coords[0][1-k]-level) <= EPS:
                remaining.append((k, side, gap, float(level)))
    if not remaining:
        return face, info
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(body, 1.e-8)
    eye = gp_Dir(*basis[2])
    barrels = {}
    accepted = []
    for k, side, gap, level in remaining:
        info['candidates'] += 1
        if (k,side,level) not in barrels:
            barrels[k,side,level] = list(_barrels(solids,basis,k,side,level))
        a,b = np.array(gap.coords)[[0,-1]]
        samples = np.linspace(.0001,.9999,min(81,max(9,int(math.ceil(gap.length/.25))+1)))
        for surface, owner, fid, uv, tangent, direction, r in barrels[k,side,level]:
            valid = True
            for frac in samples:
                pos = a + (b-a)*frac
                height = (pos[k] - tangent @ basis[k]) / (direction @ basis[k])
                if BRepClass_FaceClassifier(surface, gp_Pnt2d(uv, height), 1.e-8).State() != TopAbs_IN:
                    valid = False
                    break
                # Require exterior empty space and material on the interior
                # side. A ray exactly tangent to the cylinder is ill posed.
                offset = min(.0001, r*.001)
                for sgn,occupied in ((1,False),(-1,True)):
                    pos[1-k] = level + (2*side-1)*sgn*offset
                    line = gp_Lin(gp_Pnt(*(pos @ basis[:2])),eye)
                    rays.Perform(line, support[0,2]-1.,support[1,2]+1.)
                    info['rays'] += 1
                    if not rays.IsDone() or bool(rays.NbPnt()) != occupied:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                accepted.append(gap)
                info['segments'].append(dict(body=owner, face=fid, radius_mm=float(r),
                    a=a.tolist(), b=b.tolist(), depth_mm=float(tangent @ basis[2])))
                break
    if accepted:
        # Never renode the existing projection. Its unrelated curve chords
        # must survive byte-for-byte, including non-grid sample coordinates.
        extra = sh.union_all(accepted,grid_size=GRID)
        restored = sh.MultiLineString([*lines(face),*lines(extra)])
        info['added_mm'] = float(extra.length)
        return restored, info
    return face, info
