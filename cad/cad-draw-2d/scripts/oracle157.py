"""Independent geometric witness for stepped sections and orthographic views.

All lengths are model mm. Only the original STEP, sheet geometry and decoded
cut are consumed. This module does not import a drawing generator or HLR.
"""
from functools import lru_cache
import hashlib
import math
from pathlib import Path

import numpy as np
import shapely as sh
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_REVERSED, TopAbs_EDGE
from OCP.TopoDS import TopoDS
from OCP.TopLoc import TopLoc_Location
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRep import BRep_Tool
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cone, GeomAbs_Cylinder

import oracle156 as independent


def _need(ok, msg):
    if not ok:
        raise ValueError('SECTION157_' + msg)


def _bounds(solid):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(solid, box, False, False)
    return np.array([box.CornerMin().Coord(), box.CornerMax().Coord()])


@lru_cache(maxsize=5)
def _scene(path, sha):
    reader = STEPControl_Reader()
    _need(reader.ReadFile(path) == IFSelect_RetDone, 'STEP_FORMAT')
    _need(reader.TransferRoots() > 0, 'STEP_EMPTY')
    root = reader.OneShape()
    solids = list(independent._shapes(root, TopAbs_SOLID))
    def count(obj, kind):
        return sum(1 for _ in independent._shapes(obj,kind))
    for kind in (TopAbs_FACE,TopAbs_EDGE):
        _need(count(root,kind)==sum(count(part,kind) for part in solids),'FREE_SURFACE_OR_EDGE')
    _need(solids and all(BRepCheck_Analyzer(s).IsValid() for s in solids),
          'INVALID_OR_MISSING_SOLID')
    bounds = np.array([_bounds(s) for s in solids])
    tested = 0
    for i, solid in enumerate(solids):
        for j in range(i):
            # Reject positive-volume penetration before combining the meshes.
            # A point, edge or common contact face is not shared material.
            spans = np.minimum(bounds[i, 1], bounds[j, 1])-np.maximum(bounds[i, 0], bounds[j, 0])
            if np.min(spans) <= 1.e-7:
                continue
            op = BRepAlgoAPI_Common(solid, solids[j])
            _need(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),
                  'INTERFERENCE_UNRESOLVED')
            tested += 1
            volume = 0.
            for piece in independent._shapes(op.Shape(), TopAbs_SOLID):
                p = GProp_GProps()
                BRepGProp.VolumeProperties_s(piece, p, 1.e-9, True, False)
                volume += abs(p.Mass())
            _need(volume <= 1.e-6,
                  f'INTERFERENCE bodies={j+1},{i+1} volume_mm3={volume:.8g}')
    _need(hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, 'STEP_CHANGED')
    return solids, bounds, tested


def _setup(step, frame, tol):
    f = np.array(frame, dtype=float)
    tol = float(tol)
    _need(0.0005 <= tol <= .10, 'TOLERANCE')
    _need(f.shape == (3, 3) and np.isfinite(f).all() and
          np.max(np.abs(f @ f.T - np.eye(3))) <= 1.e-7 and
          np.linalg.det(f) > 0., 'FRAME')
    path = Path(step).resolve(strict=True)
    source = str(path), hashlib.sha256(path.read_bytes()).hexdigest()
    solids, bounds, tested = _scene(*source)
    return source, f, tol, dict(source_sha256=source[1], tolerance_mm=tol,
                               solids=len(solids), exact_overlap_pairs=tested,
                               mesh_deflection_mm=tol/16, cut_deflection_mm=tol/24)


def _ext(bounds, basis):
    mid = bounds.mean(axis=1) @ basis
    half = (bounds[:, 1]-bounds[:, 0]) @ np.abs(basis) / 2
    return mid-half, mid+half


def _geometry(lines):
    _need(lines.geom_type in ('LineString', 'MultiLineString', 'LinearRing')
          and lines.is_valid and math.isfinite(lines.length) and lines.length > 0., 'LINES')
    return lines


def _linear(geometry):
    # Clipping a point contact with the strip must not generate a line.
    segments = []
    def add(g):
        if g.is_empty:
            return
        if g.geom_type in ('LineString', 'LinearRing'):
            segments.append(g)
        elif hasattr(g, 'geoms'):
            for child in g.geoms:
                add(child)
    add(geometry)
    return sh.union_all(segments, grid_size=1.e-5) if segments else sh.LineString()


def _polygons(geometry):
    parts = [q for q in sh.get_parts(geometry) if q.geom_type in ('Polygon','MultiPolygon')]
    return sh.union_all(parts, grid_size=1.e-5) if parts else sh.Polygon()


def _coverage(a, b, tol, reason):
    if a.is_empty:
        return 0.
    gap = a.difference(b.buffer(tol, quad_segs=12))
    _need(gap.length <= tol, reason+' gap_mm='+str(round(gap.length, 6))+
          ' bounds='+str(tuple(round(x, 5) for x in gap.bounds)))
    return float(gap.length)


def _mesh_components(solids, matrix, sag, end):
    # Candidate edges are constructed per solid: adjacent coplanar assembly
    # faces must not be mistaken for triangles inside one smooth surface.
    return [independent._mesh(s, matrix, sag, end, sh.Polygon()) for s in solids]



def _pair(row):
    return tuple(sorted((tuple(row[0]),tuple(row[1]))))


def _pole_limit(sf, point):
    """Check a collapsed periodic boundary by two rings of interior normals.

    At a regular pole D1 is singular. An arbitrary normal returned at the
    pole must not create a folded silhouette if the entire rim contracts to
    one point and the one-sided analytic limit is unique. Do not extend this
    test to a cone tip, trimmed edge with partial turn, or non-smooth pole.
    """
    first=np.array([sf.FirstUParameter(),sf.FirstVParameter()])
    last=np.array([sf.LastUParameter(),sf.LastVParameter()])
    for k,periodic in enumerate([sf.IsUPeriodic(),sf.IsVPeriodic()]):
        if not periodic:continue
        period=sf.UPeriod() if k==0 else sf.VPeriod()
        if abs((last-first)[k]-period)>1e-8:continue
        j=1-k
        for bound,other in [(first[j],last[j]),(last[j],first[j])]:
            if abs(point[j]-bound)>1.e-10:continue
            center=np.array(sf.Value(*point).Coord());ns=[]
            for t in np.linspace(first[k],last[k],17)[:-1]:
                uv=np.array(point,dtype=float);uv[k]=t;uv[j]=bound
                if np.linalg.norm(np.array(sf.Value(*uv).Coord())-center)>1.e-8:return None
                for ratio in [1.e-4,1.e-5]:
                    uv[j]=bound+ratio*(other-bound)
                    prop=BRepLProp_SLProps(sf,*uv,1,1.e-10)
                    if not prop.IsNormalDefined():return None
                    ns.append(prop.Normal().Coord())
            avg=np.mean(ns,axis=0);norm=np.linalg.norm(avg)
            if norm>.99999999 and min(np.array(ns)@(avg/norm))>.9999999:return avg/norm
    return None

def _internal_flips(solid, matrix):
    """Prove when an apparent silhouette is a folded mesh diagonal.

    Only two-neighbour interior edges of one face qualify. We never drop a
    topological edge or a crease between faces. On a cone viewed sufficiently
    close to its axis, the normal cone excludes a viewer tangent entirely.
    For other curved patches test the original surface differential at the
    two triangle centres and a barycentric lattice on both triangles. Keep a
    candidate if any sample is nearly tangent, singular or changes sign.
    """
    result=set()
    direction=matrix[:,2]
    samples=np.array([(i,j,4-i-j) for i in range(5) for j in range(5-i)])/4.
    for item in independent._shapes(solid,TopAbs_FACE):
        face=TopoDS.Face(item)
        sf=BRepAdaptor_Surface(face)
        kind=sf.GetType()
        if kind in (GeomAbs_Plane, GeomAbs_Cylinder):
            continue
        cone=False
        if kind==GeomAbs_Cone:
            shape=sf.Cone()
            z=abs(np.asarray(shape.Axis().Direction().Coord()) @ direction)
            cone=z>abs(math.cos(shape.SemiAngle()))+1e-6
        loc=TopLoc_Location()
        mesh=BRep_Tool.Triangulation_s(face,loc)
        if not mesh.HasUVNodes():
            continue
        tr=loc.Transformation()
        ids=np.array([mesh.Triangle(j+1).Get() for j in range(mesh.NbTriangles())])-1
        coords=np.array([mesh.Node(j+1).Transformed(tr).Coord() for j in range(mesh.NbNodes())])@matrix
        if face.Orientation()==TopAbs_REVERSED:
            ids=ids[:,::-1]
        tri=coords[ids]
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        front=norm[:,2]>np.maximum(np.linalg.norm(norm,axis=1)*1.e-8,1.e-13)
        if front.all() or not front.any():
            continue
        pairs=np.stack([ids,np.roll(ids,-1,axis=1)],axis=2).reshape((-1,2))
        key=pairs.min(1)*np.int64(len(coords))+pairs.max(1)
        order=np.argsort(key)
        starts,n=np.unique(key[order],return_index=True,return_counts=True)[1:]
        first,last=order[starts],order[starts+n-1]
        suspect=(n==2) & (front[first//3]!=front[last//3])
        for a,b in zip(first[suspect],last[suspect]):
            if not cone:
                def sign(uv):
                    if sf.IsUPeriodic() or sf.IsVPeriodic():
                        limit=_pole_limit(sf,uv)
                        if limit is not None:return direction @ limit
                    pp=BRepLProp_SLProps(sf,*uv,1,1.e-8)
                    if not pp.IsNormalDefined():
                        return 0.
                    return direction @ pp.Normal().Coord()
                try:
                    uv=np.array([[mesh.UVNode(int(i)+1).Coord() for i in ids[t//3]] for t in (a,b)])
                    centroids=[sign(p) for p in uv.mean(axis=1)]
                    if centroids[0]*centroids[1]<=0:
                        continue
                    parity=np.sign(centroids[0])
                    if any(sign(p)*parity < 1.e-3 for points in uv for p in samples@points):
                        continue
                except (ValueError, RuntimeError):
                    continue
            result.add(_pair(coords[pairs[a]]))
    return result


def _back(meshes, station, mask, sag, folds=None):
    triangles, edges, mandatory = [], [], []
    for index,(tri, ids, normals) in enumerate(meshes):
        keep = tri[:, :, 2].min(1) <= station
        if not keep.any():
            continue
        triangles.append(tri[keep])
        # Use full face connectivity before cutting the depth interval.
        c, must = independent._candidates(tri, ids, normals, station)
        if folds is not None and folds[index] and len(c):
            # Candidates are untouched in depth in a full orthographic view.
            # The helper computes endpoints as a+(b-a), so round-trip machine
            # precision is used only to look up native mesh edge identities.
            disallowed={_pair(np.round(x,9)) for x in folds[index]}
            keep=np.array([_pair(q) not in disallowed for q in np.round(c,9)])
            c,must=c[keep],must[keep]
        if len(c):
            edges.append(c)
            mandatory.append(must)
    if not edges:
        return sh.LineString(), sh.LineString(), 0
    tri = np.concatenate(triangles)
    # Every body can occlude the candidate edges of every other body.
    main, optional = independent._exposed(tri, np.concatenate(edges),
                                        np.concatenate(mandatory), station, mask, sag)
    return main, optional, len(tri)


def _bands(bands, low, high, tol):
    rows = np.array(bands, dtype=float, copy=True)
    _need(rows.ndim == 2 and rows.shape[1] == 3 and len(rows) > 0 and
          np.isfinite(rows).all(), 'BANDS')
    _need((rows[:, 1] - rows[:, 0] > tol).all(), 'BAND_WIDTH')
    _need((np.abs(rows[1:, 0]-rows[:-1, 1]) <= 1.e-5).all(), 'BAND_CONTINUITY')
    _need(rows[0, 0] <= low+1.e-5 and rows[-1, 1] >= high-1.e-5, 'BAND_EXTENT')
    rows[1:, 0] = rows[:-1, 1]
    return tuple(map(tuple, rows))


@lru_cache(maxsize=12)
def _projection(source, axes, tol):
    solids, bounds, _ = _scene(*source)
    basis = np.asarray(axes).reshape(3,3).T
    _, hi = _ext(bounds, basis)
    end = float(max(hi[:, 2])+1.)
    meshes=_mesh_components(solids,basis,tol/16,end)
    folds=[_internal_flips(s,basis) for s in solids]
    return _back(meshes,end,sh.Polygon(),tol/16,folds)


@lru_cache(maxsize=10)
def _section(source, axes, bands, tol):
    solids, bounds, _ = _scene(*source)
    u, v, n = np.asarray(axes).reshape(3,3)
    matrix = np.column_stack([u, -n, v])
    lo, hi = _ext(bounds, matrix)
    sag = tol/16
    meshes = _mesh_components(solids, matrix, sag, max(hi[:, 2])+1.)
    material = [[] for _ in solids]
    cut, behind, optional, stats = [], [], [], []
    max_join = 0.
    for a, b, y in bands:
        window = sh.box(a, lo[:, 1].min()-1., b, hi[:, 1].max()+1.)
        pieces = []
        for i, s in enumerate(solids):
            if hi[i, 0] <= a or lo[i, 0] >= b or hi[i, 2] < y-1.e-7 or lo[i, 2] > y+1.e-7:
                continue
            try:
                mat, join = independent._material(s, matrix, y, tol/24)
            except ValueError as exc:
                if str(exc) == 'SECTION156_NO_CUT':
                    continue
                raise ValueError(f'SECTION157_CUT_SOLID {i+1} y={y} {exc}') from exc
            max_join = max(join, max_join)
            # Clip the physical boundary before the polygon, not vice versa.
            # The vertical strip edge closes hatch cells only.
            contour = _linear(mat.boundary.intersection(window))
            if contour.length:
                cut.append(contour)
            cell = _polygons(mat.intersection(window))
            if cell.area > 0:
                material[i].append(cell)
                pieces.append(cell)
        mat = sh.union_all(pieces, grid_size=1.e-5) if pieces else sh.Polygon()
        main, allowed, count = _back(meshes, y, mat, sag)
        portion = _linear(main.intersection(window))
        behind.append(portion)
        optional.append(_linear(allowed.intersection(window)))
        stats.append(dict(u0_mm=float(a),u1_mm=float(b),cut_v_mm=float(y),
                          area_mm2=mat.area, rear_mm=portion.length,
                          front_triangles=count, cut_bodies=len(pieces)))
    merged = [sh.union_all(cells, grid_size=1.e-5) for cells in material if cells]
    _need(merged and cut, 'NO_SECTION_MATERIAL')
    return (merged, _linear(sh.union_all(cut)), _linear(sh.union_all(behind)),
            _linear(sh.union_all(optional)), stats, max_join)


def _fill(actual, material, tol):
    cells = list(actual) if isinstance(actual, (tuple, list)) else [actual]
    _need(cells and all(g.geom_type in ('Polygon','MultiPolygon') and g.is_valid
                        and g.area>0. for g in cells), 'HATCH')
    observed = sh.union_all(cells)
    _need(sum(t.area for t in cells)-observed.area <= tol*tol, 'DOUBLE_HATCH')
    expected = sh.union_all(material)
    diff = expected.symmetric_difference(observed)
    _need(diff.difference(expected.boundary.buffer(tol)).area <= tol*tol, 'HATCH_ORIENTATION')
    # Preserve interior interfaces between distinct solids. Hatch boundaries
    # created by the drafting code may not substitute for visible strokes.
    want = sh.union_all([g.boundary for g in material])
    got = sh.union_all([g.boundary for g in cells])
    _coverage(want,got,tol,'MISSING_HATCH_LOOP')
    _coverage(got,want,tol,'EXTRA_HATCH_LOOP')
    return expected.area, diff.area


def check(step, frame, bands, fill, visible, tol=.025):
    """Verify decoded parallel strips [Umin,Umax,Vcut] on the U,-N screen.

    Each visible line comes from the downstream drawing, separate from the
    actual hatch loops. The supplied frame has rows U,V,N and U x V = N.
    """
    try:
        source, f, tol, data = _setup(step, frame, tol)
        limits = _scene(*source)[1]
        lo, hi = _ext(limits, f.T)
        rows = _bands(bands, min(lo[:,0]), max(hi[:,0]), tol)
        lines = _geometry(visible)
        material, rim, rear, seams, stats, join = _section(source, tuple(f.flat), rows, tol)
        area, err = _fill(fill, material, tol)
        a = _coverage(rim, lines, tol, 'MISSING_CUT')
        b = _coverage(rear, lines, tol, 'MISSING_REAR')
        c = _coverage(lines, sh.union_all([rim, rear, seams]), tol, 'EXTRA_INK')
        data.update(screen_axes='U,-N',retained='V<=cut',bands=stats,
                    cut_bodies=len(material),max_topology_join_mm=join,
                    section_area_mm2=area,area_diff_mm2=err,rear_mm=rear.length,
                    cut_mm=rim.length,cut_gap_mm=a,rear_gap_mm=b,extra_gap_mm=c,
                    optional_seams_mm=seams.length)
        return data
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('SECTION157_UNVERIFIED '+str(exc)) from exc


def view(step, frame, visible, tol=.025):
    """Verify visible strokes in model mm on U,V, observed from +N."""
    try:
        source, f, tol, data = _setup(step, frame, tol)
        lines = _geometry(visible)
        main, seams, triangles = _projection(source,tuple(f.flat),tol)
        _need(not main.is_empty, 'EMPTY_VIEW')
        a = _coverage(main, lines, tol, 'MISSING_VIEW')
        b = _coverage(lines, sh.union_all([main, seams]), tol, 'EXTRA_VIEW')
        data.update(screen_axes='U,V',visible_mm=main.length,front_triangles=triangles,
                    optional_seams_mm=seams.length,missing_mm=a,extra_mm=b)
        return data
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('SECTION157_UNVERIFIED_VIEW '+str(exc)) from exc
