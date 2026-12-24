"""Independent, model-space verification of horizontal A-A sections.

Only the original one-solid STEP, decoded arrow/frame, actual hatch loops and
visible DXF linework are inputs. No drawing recipes, HLR, cut-solid projections
or stored production predictions are consumed. The section is viewed towards
-V. World X/Y on its page are U/-N; positive depth V is closer to the reader.

The reference section is a plane intersection classified by point-in-solid.
For the exposed background we analytically depth-clip triangulated surface
edges. This is a bounded numerical check: smooth/tangent seams within 12
degrees may be suppressed, and sub-tolerance detail cannot be certified.
"""
from functools import lru_cache
from pathlib import Path
import hashlib
import math

import numpy as np
import shapely as sh
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import (TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_OUT,
                       TopAbs_REVERSED, TopAbs_SOLID)
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt


def _require(ok, msg):
    if not ok:
        raise ValueError('SECTION156_' + msg)


def _shapes(body, kind):
    iterator = TopExp_Explorer(body, kind)
    while iterator.More():
        yield iterator.Current()
        iterator.Next()


def _solid(path):
    reader = STEPControl_Reader()
    _require(reader.ReadFile(str(path)) == IFSelect_RetDone, 'STEP_FORMAT')
    _require(reader.TransferRoots() > 0, 'STEP_EMPTY')
    solids = list(_shapes(reader.OneShape(), TopAbs_SOLID))
    _require(len(solids) == 1 and BRepCheck_Analyzer(solids[0]).IsValid(),
             'REQUIRE_ONE_VALID_SOLID')
    return solids[0]


def _material(body, matrix, y, sag):
    # Columns of matrix are the local axes in world coordinates.
    eye = matrix[:, 2]
    op = BRepAlgoAPI_Section(body, gp_Pln(gp_Pnt(*(eye*y)), gp_Dir(*eye)))
    _require(op.IsDone(), 'INTERSECTION')
    paths = []
    max_join = 0.
    for e in _shapes(op.Shape(), TopAbs_EDGE):
        edge = TopoDS.Edge(e)
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(edge), sag)
        _require(curve.IsDone() and curve.NbPoints() >= 2, 'BAD_CURVE')
        pts = np.array([curve.Value(i+1).Coord() for i in range(curve.NbPoints())])
        # Unlike unrelated curves, endpoints shared by the intersection's
        # native topological vertices refer to one and the same point. Evaluate
        # that point directly instead of independently rounding both curves.
        for idx, vertex in ((0, TopExp.FirstVertex_s(edge)), (-1, TopExp.LastVertex_s(edge))):
            if vertex.IsNull():
                continue
            exact = np.asarray(BRep_Tool.Pnt_s(vertex).Coord())
            # Each point must lie inside the vertex's own STEP tolerance,
            # with a strict additional ceiling of one quarter of the audit band.
            eps = min(5*sag, 1.e-7 + BRep_Tool.Tolerance_s(vertex))
            error = float(np.linalg.norm(exact-pts[idx]))
            _require(error <= eps, 'EDGE_ENDPOINT')
            max_join = max(max_join, error)
            pts[idx] = exact
        paths.append(sh.LineString(pts @ matrix[:, :2]))
    _require(paths, 'NO_CUT')
    net = sh.union_all(paths, grid_size=1.e-5)
    cells, cuts, dangles, invalid = sh.polygonize_full(sh.get_parts(net))
    _require(cuts.length + dangles.length + invalid.length <= 1.e-4, 'OPEN_CUT')
    classifier = BRepClass3d_SolidClassifier(body)
    pieces = []
    for cell in sh.get_parts(cells):
        mid = cell.representative_point()
        pt = matrix @ [mid.x, mid.y, y]
        classifier.Perform(gp_Pnt(*pt), 1.e-7)
        _require(classifier.State() in (TopAbs_IN, TopAbs_OUT), 'COPLANAR_CUT')
        if classifier.State() == TopAbs_IN:
            pieces.append(cell)
    area = sh.union_all(pieces)
    _require(area.area > 0 and area.is_valid, 'EMPTY_MATERIAL')
    return area, max_join


def _mesh(body, matrix, sag, y, fill):
    solver = BRepMesh_IncrementalMesh(body, sag, False, .09, False)
    _require(solver.IsDone(), 'MESH')
    arrays, tags = [], []
    for fid, f in enumerate(_shapes(body, TopAbs_FACE)):
        face = TopoDS.Face(f)
        loc = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, loc)
        _require(mesh is not None and mesh.NbTriangles() > 0, 'EMPTY_FACE')
        tr = loc.Transformation()
        pts = np.array([mesh.Node(i+1).Transformed(tr).Coord()
                        for i in range(mesh.NbNodes())]) @ matrix
        if pts[:, 2].min() > y+1.e-7:
            continue
        ids = np.array([mesh.Triangle(i+1).Get() for i in range(mesh.NbTriangles())])-1
        if face.Orientation() == TopAbs_REVERSED:
            ids = ids[:, ::-1]
        tri = pts[ids]
        arrays.append(tri)
        tags.append(np.full(len(ids), fid))
    _require(arrays, 'EMPTY_REAR')
    tri, face = np.concatenate(arrays), np.concatenate(tags)
    norm = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    length = np.linalg.norm(norm, axis=1)
    keep = (norm[:, 2] > np.maximum(length*1.e-8, 1.e-13)) & (tri[:, :, 2].min(1) < y-1.e-8)
    # For a straight extrusion a cut can cover the entire retained shape.
    # Require its projected retained vertices to be in the material shadow.
    if not keep.any():
        pts = tri[tri[:, :, 2] <= y]
        shadow = fill.buffer(2*sag)
        _require(len(pts) and sh.contains_xy(shadow, pts[:, 0], pts[:, 1]).all(),
                 'NO_REAR_FACES')
    return tri[keep], face[keep], norm[keep] / length[keep, None]


def _candidates(tri, face, normal, y):
    # A single incidence borders the silhouette. Adjacent front-facing triangles
    # from the same original face are internal tessellation, never drawing edges.
    points = tri.reshape((-1, 3))
    _, indices = np.unique(np.round(points, 6), axis=0, return_inverse=True)
    ids = indices.reshape((-1, 3))
    pairs = np.stack([ids, np.roll(ids, -1, axis=1)], axis=2).reshape((-1, 2))
    key = pairs.min(1) * np.int64(len(points)) + pairs.max(1)
    order = np.argsort(key)
    starts, n = np.unique(key[order], return_index=True, return_counts=True)[1:]
    first, last = order[starts], order[starts+n-1]
    single = n == 1
    keep = single | (face[first//3] != face[last//3])
    single, first, last = single[keep], first[keep], last[keep]
    crease = np.sum(normal[first//3]*normal[last//3], axis=1)
    mandatory = single | (crease < math.cos(math.radians(12)))
    a = points[first]
    b = tri[first//3, (first+1) % 3]
    # Keep the rear half space including the cutting plane.
    delta = b[:, 2]-a[:, 2]
    cross = (y-a[:, 2])/np.where(delta == 0., 1., delta)
    lo = np.where(a[:, 2] > y, cross, 0.)
    hi = np.where(b[:, 2] > y, cross, 1.)
    keep = ((a[:, 2] <= y) | (b[:, 2] <= y)) & (hi > lo)
    keep &= (hi-lo)*np.linalg.norm((b-a)[:, :2], axis=1) > 1.e-6
    e = a[:, None]+np.stack([lo, hi], axis=1)[:, :, None]*(b-a)[:, None]
    return e[keep], mandatory[keep]


def _cross(x, y):
    return x[..., 0]*y[..., 1] - x[..., 1]*y[..., 0]


def _blocked(edge, tri, y):
    """For each candidate/triangle pair find the hidden interval along the edge.

    All five clipping tests are affine in the edge parameter: three barycentric
    half-planes, depth vs. retained half-space, depth vs. candidate edge.
    """
    a, b, c = tri.transpose(1, 0, 2)
    p = edge[:, :, :2]-a[:, None, :2]
    r = b[:, :2]-a[:, :2]
    s = c[:, :2]-a[:, :2]
    den = _cross(r, s)[:, None]
    w1 = _cross(p, s[:, None])/den
    w2 = _cross(r[:, None], p)/den
    w0 = 1.-w1-w2
    z = a[:, 2, None]+w1*(b-a)[:, 2, None]+w2*(c-a)[:, 2, None]
    tests = np.stack([w0+1.e-10, w1+1.e-10, w2+1.e-10, y-z, z-edge[:, :, 2]-1.e-6], axis=2)
    start, end = tests[:, 0], tests[:, 1]
    delta = end-start
    at = -start/np.where(abs(delta) > 1.e-12, delta, 1.)
    lower = np.where((start < 0) & (delta > 1.e-12), at, 0.).max(1)
    upper = np.where((end < 0) & (delta < -1.e-12), at, 1.).min(1)
    valid = (lower+1.e-10 < upper) & (np.maximum(start, end).min(1) >= 0.)
    return valid, lower[valid], upper[valid]


def _exposed(tri, edges, required, y, mask, sag):
    # Spatial pruning before exact interval clipping. A projected patch can
    # occlude a contour even when both ends of the contour remain visible.
    if not len(edges):
        return sh.LineString(), sh.LineString()
    index = sh.STRtree(sh.polygons(tri[:, :, :2]))
    queue = {}
    for k in range(0, len(edges), 512):
        a, b = index.query(sh.linestrings(edges[k:k+512, :, :2]), predicate='intersects')
        for i in range(0, len(a), 50000):
            j, t = k+a[i:i+50000], b[i:i+50000]
            good, lo, hi = _blocked(edges[j], tri[t], y)
            for m, x, z in zip(j[good], lo, hi):
                queue.setdefault(m, []).append((x, z))
    groups = [[], []]
    for k, (a, b) in enumerate(edges):
        a, b = a[:2], b[:2]
        span = b-a
        start = 0.
        for lo, hi in sorted(queue.get(k, []))+[(1., 1.)]:
            if lo-start > 1.e-8:
                groups[int(required[k])].append([a+span*start, a+span*lo])
            start = max(hi, start)
    # A mesh edge coincident with a cut edge is only counted once.
    # The mesh approximation of a tangent cylinder can sit a small
    # deflection inside the hole. Drop only complete segments inside this
    # envelope, preserving exact end points of the bridges across the hole.
    cap = mask.buffer(2*sag)
    sh.prepare(cap)
    def combine(items):
        if not items:
            return sh.LineString()
        paths = sh.linestrings(items)
        paths = paths[~(sh.covers(cap, paths) & (sh.length(paths) > 4*sag))]
        if not len(paths):
            return sh.LineString()
        return sh.difference(sh.union_all(paths, grid_size=1.e-5), mask, grid_size=1.e-5)
    return combine(groups[1]), combine(groups[0])

@lru_cache(maxsize=16)
def _reference(path, sha, axes, y, tol):
    frame = np.array(axes).reshape(3, 3)
    matrix = np.column_stack((frame[0], -frame[2], frame[1]))
    solid = _solid(path)
    fill, max_join = _material(solid, matrix, y, tol/20)
    tri, ids, normals = _mesh(solid, matrix, tol/8, y, fill)
    if not len(tri):
        return fill, sh.LineString(), sh.LineString(), 0, max_join
    edges, forced = _candidates(tri, ids, normals, y)
    main, optional = _exposed(tri, edges, forced, y, fill, tol/8)
    return fill, main, optional, len(tri), max_join


def _check_cover(src, target, tol, label):
    if src.is_empty:
        return 0.
    gaps = src.difference(target.buffer(tol, quad_segs=12))
    if gaps.length > tol:
        raise ValueError('SECTION156_'+label+' gap_mm='+str(round(gaps.length, 5))+
                         ' at '+str(tuple(round(x, 5) for x in gaps.bounds)))
    return float(gaps.length)


def check(step, frame, y, fill, visible, tol=.025):
    """Check actual model-mm hatch and visible geometry. Fail closed on bad evidence.

    Frame rows U, V, N are a right-handed orthonormal front view. The decoded
    downward arrow selects material with V coordinate <= y. Coordinates of both
    inputs use the original STEP origin in the section's U, -N plane.
    """
    try:
        frame = np.asarray(frame, dtype=float)
        tol, y = float(tol), float(y)
        _require(0. < tol <= .1 and math.isfinite(y), 'INPUT_RANGE')
        _require(frame.shape == (3, 3) and np.isfinite(frame).all() and
                 np.max(np.abs(frame@frame.T-np.eye(3))) < 1.e-7 and
                 np.linalg.det(frame) > 0., 'NOT_RIGHT_HANDED')
        _require(fill.geom_type in ('Polygon', 'MultiPolygon') and fill.is_valid and
                 fill.area > 0., 'BAD_FILL')
        _require(visible.geom_type in ('LineString', 'MultiLineString') and
                 visible.is_valid and visible.length > 0., 'BAD_LINES')
        path = Path(step).resolve(strict=True)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        mat, rear, allowed, n, join = _reference(str(path), sha, tuple(frame.flat), y, tol)
        d = mat.symmetric_difference(fill)
        _require(d.difference(mat.boundary.buffer(tol)).area <= tol*tol, 'FILL_OR_ORIENTATION')
        _check_cover(mat.boundary, fill.boundary, tol, 'MISSING_HATCH_LOOP')
        _check_cover(fill.boundary, mat.boundary, tol, 'EXTRA_HATCH_LOOP')
        rim_gap = _check_cover(mat.boundary, visible, tol, 'MISSING_CUT')
        rear_gap = _check_cover(rear, visible, tol, 'MISSING_REAR')
        extra_gap = _check_cover(visible, sh.union_all([mat.boundary, rear, allowed]), tol, 'EXTRA_INK')
        return dict(source_sha256=sha, cut_v_mm=y, screen_axes='U,-N', retained='V<=cut',
                    method='STEP intersection, classified cells and depth-clipped surface triangles',
                    tolerance_mm=tol, section_area_mm2=mat.area, area_diff_mm2=d.area,
                    rear_mm=rear.length, optional_seams_mm=allowed.length,
                    cut_gap_mm=rim_gap, rear_gap_mm=rear_gap, extra_gap_mm=extra_gap,
                    front_triangles=n, max_topology_join_mm=join)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('SECTION156_UNVERIFIED '+str(exc)) from exc
