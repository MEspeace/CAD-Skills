"""Template-free model inventory and projected geometry obligations for STEP + model-space DXF.

Every coordinate passed in origin_mm is a drawing-space offset in millimetres.
Scale maps model mm to drawing mm. The right-handed frame includes any roll.
The DXF unit factor is read from INSUNITS, never inferred from apparent size.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import argparse
import json
import math

import ezdxf
import numpy as np
import shapely as sh

from geom190model import digest, intervals, read_model, refs, require, rounded
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopLoc import TopLoc_Location
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS

UNITS = {1: 25.4, 2: 304.8, 4: 1., 5: 10., 6: 1000.}
CURVES = {'LINE', 'LWPOLYLINE', 'POLYLINE', 'CIRCLE', 'ARC', 'ELLIPSE', 'SPLINE'}


def row(key, kind, evidence, reason='', state=None):
    return dict(id=key, kind=kind, evidence=evidence, reason=reason or 'OBSERVED',
                status=state or ('FLAG' if reason else 'OK'))


def model_rows(model):
    _, _, bodies, faces, edges, features, overlap = model
    rows = []
    for key, body in bodies.items():
        valid = body['valid'] and body['volume_mm3'] > 0 and body['faces']
        rows.append(row(key, 'solid', body, '' if valid else 'INVALID_SOLID'))
    if overlap.get('issue'):
        flag = 'INTERFERENCE bodies=' in overlap['issue']
        rows.append(row('BODY_CHECK', 'assembly', overlap, 'SOLID_INTERSECTION' if flag else 'SCENE_UNRESOLVED',
                        'FLAG' if flag else 'UNKNOWN'))
    elif len(bodies) > 1:
        rows.append(row('BODY_CHECK', 'assembly', overlap, 'NO_POSITIVE_INTERFERENCE', 'OK'))
    for key, face in faces.items():
        valid = face['edges'] and face['area_mm2'] > 0 and all(key in edges[i]['faces'] for i in face['edges'])
        rows.append(row(key, 'face', face, '' if valid else 'FACE_ADJACENCY_OR_AREA'))
    for key, edge in edges.items():
        valid = (edge['curve'] == 'Degenerate' or
                 (edge['length_mm'] > 0 and len(edge['faces']) == 2 and len(edge['vertices']) == 2))
        rows.append(row(key, 'edge', edge, '' if valid else 'NON_MANIFOLD_OR_SHORT'))
    for key, feature in features.items():
        rows.append(row(key, 'feature', feature, 'SURFACE_GROUP_ONLY', 'OK'))
    return rows


def drawing_points(entity, mm_per_unit):
    d = entity.dxf
    kind = entity.dxftype()
    if kind == 'LINE':
        points = np.asarray([d.start, d.end])
    elif kind == 'LWPOLYLINE' and not entity.has_arc:
        require(not entity.has_width and abs(d.elevation) < 1.e-8 and
                d.extrusion.isclose((0, 0, 1)), 'POLYLINE_WIDTH_OR_PLANE')
        points = np.asarray(entity.get_points('xy'))
        if entity.closed:
            points = np.vstack((points, points[0]))
    elif kind in CURVES:
        from ezdxf.path import make_path
        require(not getattr(entity, 'has_width', False), 'WIDTH')
        path = make_path(entity, segments=16)
        points = np.asarray([tuple(v) for v in path.flattening(.0005/mm_per_unit, segments=8)])
    else:
        raise ValueError('UNSUPPORTED_' + kind)
    require(2 <= len(points) <= 500000 and np.isfinite(points).all() and
            (points.shape[1] == 2 or abs(points[:, 2]).max() < 1.e-7), 'NON_PLANAR_CURVE')
    return points[:, :2]*mm_per_unit


def mapping(view, mm_per_unit):
    frame = np.asarray(view['frame'], dtype=float)
    origin = np.asarray(view['origin_mm'], dtype=float)
    scale = float(view.get('scale', 1.))
    require(frame.shape == (3, 3) and np.isfinite(frame).all() and
            np.max(abs(frame@frame.T-np.eye(3))) < 1.e-7 and np.linalg.det(frame) > 0., 'VIEW_FRAME')
    require(origin.shape == (2,) and np.isfinite(origin).all() and 0 < scale < 1.e6, 'VIEW_TRANSFORM')
    require(abs(view.get('mm_per_unit', mm_per_unit)-mm_per_unit) < 1.e-9, 'UNIT_CONFLICT')
    return frame, origin, scale


def strokes(doc, layer, factor, origin, scale):
    if not layer:
        return [], []
    defects, lines = [], []
    for e in doc.modelspace():
        if e.dxf.layer.casefold() != layer.casefold():
            continue
        try:
            style = doc.layers.get(layer)
            require(not style.is_off() and not style.is_frozen() and
                    style.dxf.plot and not e.dxf.invisible, 'NOT_PRINTABLE')
            xy = (drawing_points(e, factor)-origin)/scale
            curve = sh.remove_repeated_points(sh.LineString(xy))
            require(curve.length > 1.e-8, 'DEGENERATE')
            lines.append((e.dxf.handle, curve))
        except Exception as err:
            defects.append(dict(handle=e.dxf.handle, issue=str(err)[:100]))
    return lines, defects


class Support:
    """Local spatial index. Compare whole intervals, including their interiors."""
    def __init__(self, items, tolerance):
        self.items = items
        self.tree = sh.STRtree([q for _, q in items])
        self.tolerance = tolerance
        self.buffers = {}

    def trace(self, line):
        indexes = self.tree.query(line, predicate='dwithin', distance=self.tolerance)
        residual = line
        hits = []
        for i in sorted(indexes, key=lambda k: -self.items[k][1].length):
            key, ref = self.items[i]
            if i not in self.buffers:
                self.buffers[i] = ref.buffer(self.tolerance, quad_segs=6)
                sh.prepare(self.buffers[i])
            band = self.buffers[i]
            if sh.covers(band, residual):
                hits.append(key)
                residual = sh.LineString()
                break
            if not sh.intersects(band, residual):
                continue
            rest = residual.difference(band)
            if rest.length < residual.length-1.e-9:
                hits.append(key)
            residual = rest
            if residual.is_empty:
                break
        return residual, sorted(set(hits))


def overprints(items):
    if not items:
        return {}
    lines = sh.set_precision([g for _, g in items], 1.e-7)
    tree = sh.STRtree(lines)
    bad = defaultdict(list)
    for i, q in enumerate(lines):
        if q.length < 1.e-6:
            continue
        if not q.is_simple and q.length-sh.union_all([q]).length > 1.e-4:
            bad[items[i][0]].append('SELF')
        for j in tree.query(q):
            if i > j and q.intersection(lines[j]).length > 1.e-4:
                bad[items[i][0]].append(items[j][0])
    return bad


def _complete_revolution(raw):
    """Exact support of an untrimmed, full conical or cylindrical lateral face.

    Every directional maximum lies on one of the two circular rims, since
    the axial parameter is affine for a fixed angular parameter. Trimmed
    faces, missing seam intervals and cone apex crossings are not covered.
    """
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    face=TopoDS.Face(raw)
    sf=BRepAdaptor_Surface(face)
    kind=sf.GetType().name.removeprefix('GeomAbs_')
    require(kind in ('Cone','Cylinder') and sf.IsUPeriodic(),'MESH_EMPTY_FACE')
    u0,u1=sf.FirstUParameter(),sf.LastUParameter()
    v0,v1=sf.FirstVParameter(),sf.LastVParameter()
    require(abs(u1-u0-math.tau)<1.e-8 and v1>v0,'INCOMPLETE_REVOLUTION')
    prim=getattr(sf,kind)()
    axis=np.array(prim.Axis().Direction().Coord())
    rims=[];points=[]
    for v in [v0,v1]:
        a,b=[np.array(sf.Value(u,v).Coord()) for u in [u0,u0+math.pi]]
        r=float(np.linalg.norm(a-b)/2)
        require(r>1.e-6,'REVOLUTION_APEX')
        rims.append(dict(center=rounded((a+b)/2),radius=r))
        # The registration hull needs independent point samples in addition
        # to the exact support values used by envelope().
        n=max(32,math.ceil(math.pi*math.sqrt(r/(2*.0001))))
        require(n<=50000,'REVOLUTION_DENSITY')
        points.extend(sf.Value(float(u),v).Coord() for u in np.linspace(u0,u1,n+1)[:-1])
    mass=GProp_GProps()
    BRepGProp.SurfaceProperties_s(face,mass,1.e-10)
    target=math.pi*(rims[0]['radius']+rims[1]['radius'])*(v1-v0)
    require(abs(mass.Mass()-target)<max(1.e-8,target*1.e-9),'TRIMMED_REVOLUTION')
    return points,dict(surface=kind,axis=axis.tolist(),rims=rims,actual_area_mm2=mass.Mass(),
                       full_area_mm2=target,method='ANALYTIC_RIM_SUPPORT')


@lru_cache(maxsize=4)
def _witness(path, sha):
    # Independent reader and mesher. The witness tests outward support on
    # the actual trimmed surface. Interior occlusion is checked by the HLR ledger.
    from oracle157 import _scene
    try:
        solids = _scene(path, sha)[0]
    except ValueError as err:
        # Geometry can still be compared on interfering assemblies. The
        # physical conflict is reported separately and keeps the model on HOLD.
        if 'INTERFERENCE bodies=' not in str(err):
            raise
        from OCP.STEPControl import STEPControl_Reader
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.TopAbs import TopAbs_SOLID
        reader=STEPControl_Reader()
        require(reader.ReadFile(path)==IFSelect_RetDone and reader.TransferRoots()>0,'MESH_SOURCE')
        solids=list(refs(reader.OneShape(),TopAbs_SOLID))
    points = []
    analytic=[]
    for body_id,solid in enumerate(solids,1):
        mesher = BRepMesh_IncrementalMesh(solid, .003, False, .12, False)
        require(mesher.IsDone(), 'MESH_FAILED')
        for face_id,raw in enumerate(refs(solid, TopAbs_FACE),1):
            loc = TopLoc_Location()
            t = BRep_Tool.Triangulation_s(TopoDS.Face(raw), loc)
            if t is None or t.NbTriangles()==0:
                more,proof=_complete_revolution(raw)
                points.extend(more)
                analytic.append(dict(id=f'B{body_id}.F{face_id}',**proof))
                continue
            tr = loc.Transformation()
            points.extend(t.Node(i+1).Transformed(tr).Coord() for i in range(t.NbNodes()))
            require(len(points) <= 2000000, 'MESH_LIMIT')
    return np.asarray(points), analytic


def mesh_witness(path,sha):
    return _witness(path,sha)[0]


def envelope(path, sha, frame, ink):
    cloud,analytic = _witness(path, sha)
    surface = cloud @ frame[:2].T
    observed = np.vstack([np.asarray(g.coords) for _, g in ink])
    angles = np.arange(72)*math.pi/36
    directions = np.stack((np.cos(angles), np.sin(angles)))
    def support(pts):
        return np.max([np.max(batch@directions, axis=0) for batch in np.array_split(
            pts, 1+len(pts)//10000)], axis=0)
    expected=support(surface)
    for face in analytic:
        dot=np.asarray(face['axis'])@frame[:2].T@directions
        radial=np.sqrt(np.maximum(0.,1.-dot*dot))
        for ring in face['rims']:
            center=np.asarray(ring['center'])@frame[:2].T@directions
            expected=np.maximum(expected,center+ring['radius']*radial)
    delta = expected-support(observed)
    i = np.argmax(abs(delta))
    return dict(mesh_points=len(surface), analytic=analytic, directions=72, worst_mm=round(float(delta[i]), 7),
                direction_deg=int(i*5), bounds_mm=rounded(np.r_[surface.min(0), surface.max(0)]))


def _bbox(bounds, origin, scale, factor):
    return rounded((np.array(bounds)*scale+np.tile(origin, 2))/factor)


def check_view(path, sha, doc, view, tol):
    factor = UNITS.get(doc.units)
    require(factor, 'UNKNOWN_UNIT')
    frame, origin, scale = mapping(view, factor)
    name = view['id']
    src = intervals(path, sha, tuple(frame.flat))
    errors = []
    visible, hidden = [], []
    for group, layer in [(visible, view['layer']), (hidden, view.get('hidden_layer'))]:
        strokes_in_layer, defects = strokes(doc, layer, factor, origin, scale)
        errors.extend(defects)
        group.extend(strokes_in_layer)
    marks = visible + hidden
    counts = Counter()
    rows = []
    prefix = name + '.'
    info = dict(id=name, layer=view['layer'], hidden_layer=view.get('hidden_layer'),
                visible=len(visible), hidden=len(hidden))
    if view.get('fit'):
        info['fit'] = view['fit']
    for entry in errors:
        rows.append(row(prefix + 'X' + entry['handle'], 'entity', dict(view=name, **entry),
                        entry['issue'], 'FLAG' if entry['issue']=='NOT_PRINTABLE' else 'UNKNOWN'))
    duplicates = overprints(marks)
    for j, (kind, rows_in) in enumerate([('visible', visible), ('hidden', hidden)]):
        if j and not view.get('hidden_layer'):
            continue
        local_tol = tol if j == 0 else min(tol, .012)
        gap_tol = tol if j == 0 else min(tol, .009)
        support = Support(marks if j else visible, gap_tol)
        exact = Support(visible, min(local_tol, .00075)) if not j else None
        expected = []
        for i, (owner, token_id, xy) in enumerate(src[j], 1):
            key = prefix + ('H' if j else 'V') + str(i)
            line = sh.LineString(xy)
            expected.append((key, line))
            gap, handles = support.trace(line)
            # A near-tangent curve may mask a deliberate endpoint break.
            # Tight support is restricted to straight STEP intervals where
            # a straight, collinear segment is present and stops early.
            if (not j and np.ptp(xy,axis=0).max()>.05 and gap.length<=local_tol and
                   (len(xy)==2 or line.simplify(1.e-7,preserve_topology=False).geom_type=='LineString' and
                    len(line.simplify(1.e-7,preserve_topology=False).coords)==2)):
                detail, ids = exact.trace(line)
                if detail.length>local_tol and ids:
                    axis=(xy[-1]-xy[0])/line.length
                    for h, ref in visible:
                        if h not in ids or len(ref.coords)!=2 or ref.length<.03:
                            continue
                        points=np.array(ref.coords)
                        deviation=(points-xy[0])@np.array([-axis[1],axis[0]])
                        if np.max(abs(deviation))<.00008:
                            gap,hits=detail,ids
                            break
            obs = dict(view=name, source=owner, interval=token_id, handles=handles,
                       bbox_native=_bbox(line.bounds, origin, scale, factor),
                       length_mm=round(line.length, 7), residual_mm=round(gap.length, 7))
            counts[kind+'_intervals'] += 1
            missing = gap.length > local_tol
            if missing:
                obs['bbox_native'] = _bbox(gap.bounds, origin, scale, factor)
                counts[kind+'_missing'] += 1
            reason = 'MISSING_' + kind.upper() if missing else ('NO_PARENT' if not owner else '')
            rows.append(row(key, kind+'_interval', obs, reason, 'UNKNOWN' if not owner and not missing else None))
        source = Support(expected, gap_tol)
        for h, g in rows_in:
            gap, owners = source.trace(g)
            extra = gap.length > local_tol
            obs = dict(view=name, handle=h, witnesses=owners, length_mm=round(g.length, 7),
                       residual_mm=round(gap.length, 7),
                       bbox_native=_bbox((gap if extra else g).bounds, origin, scale, factor))
            if h in duplicates:
                obs['overlaps'] = duplicates[h]
                counts['duplicate'] += 1
            if extra:
                counts[kind+'_extra'] += 1
            reason = 'DUPLICATE' if h in duplicates else 'EXTRA_'+kind.upper() if extra else ''
            rows.append(row(prefix + 'D' + h, kind+'_entity', obs, reason))
    if visible:
        try:
            summary = envelope(path, sha, frame, visible)
            bounds = _bbox(summary['bounds_mm'], origin, scale, factor)
            info['bbox_native'] = bounds
            issue = 'SUPPORT_DISAGREES' if abs(summary['worst_mm']) > tol else ''
            rows.append(row(prefix + 'ENVELOPE', 'mesh', dict(view=name, bbox_native=bounds, **summary),
                            issue, 'UNKNOWN' if issue else 'OK'))
        except Exception as err:
            rows.append(row(prefix+'ENVELOPE', 'mesh', dict(view=name), str(err)[:150], 'UNKNOWN'))
    else:
        rows.append(row(prefix+'ENVELOPE', 'mesh', dict(view=name), 'EMPTY_VIEW'))
    counts.update(q['status'] for q in rows)
    info.update(counts)
    info['status'] = 'HOLD' if counts['FLAG'] or counts['UNKNOWN'] else 'REVIEW'
    return rows, info


def register(step, dxf, *, tol_mm=.025):
    from geom190fit import infer
    path = str(Path(step).resolve(strict=True))
    return infer(path, digest(path), ezdxf.readfile(dxf), tol_mm)


def review(step, dxf=None, views=None, *, tol_mm=.025):
    """A REVIEW outcome verifies only the stated geometric scope. Never approves."""
    result = dict(scope='MODEL' if dxf is None else 'MODEL_REGISTERED_VIEWS',
                  approved=False, views=[], counts={}, status='HOLD', rows=[])
    rows, counts = result['rows'], result['counts']
    try:
        require(0.0005 <= tol_mm <= .1, 'TOLERANCE_RANGE')
        path = str(Path(step).resolve(strict=True))
        sha = digest(path)
        result['source'] = sha
        model = read_model(path, sha)
        rows.extend(model_rows(model))
        counts.update(solids=len(model[2]), faces=len(model[3]), edges=len(model[4]),
                      features=len(model[5]), vertices=sum(b['vertices'] for b in model[2].values()))
        if dxf is not None:
            doc_path = Path(dxf).resolve(strict=True)
            result['dxf'] = digest(doc_path)
            doc = ezdxf.readfile(doc_path)
            require(doc.units in UNITS, 'UNIT_UNRESOLVED')
            if not views:
                from geom190fit import infer
                reg = infer(path, sha, doc, tol_mm)
                result['registration'] = reg
                views = reg['views']
                for i, unresolved in enumerate(reg['unresolved']):
                    rows.append(row('UNRESOLVED'+str(i+1), 'registration', unresolved,
                                    'NO_UNIQUE_PLACEMENT', 'UNKNOWN'))
            require(views, 'NO_VIEW_REGISTRATION')
            seen, layers = set(), set()
            for view in views:
                name = view['id']
                require(isinstance(name, str) and name and name not in seen, 'DUPLICATE_VIEW')
                seen.add(name)
                for layer in (view['layer'], view.get('hidden_layer')):
                    if layer:
                        require(layer.casefold() not in layers, 'LAYER_IN_MULTIPLE_VIEWS')
                        layers.add(layer.casefold())
                try:
                    findings, info = check_view(path, sha, doc, view, tol_mm)
                    rows.extend(findings)
                    result['views'].append(info)
                except Exception as err:
                    rows.append(row('VIEW.' + name, 'projection', dict(view=name),
                                    str(err)[:150] or type(err).__name__, 'UNKNOWN'))
            require(digest(doc_path)==result['dxf'], 'DXF_CHANGED')
            counts.update(views=len(result['views']), registered_layers=len(layers))
        require(digest(path)==sha, 'STEP_CHANGED')
        require(len(set(r['id'] for r in rows))==len(rows), 'DUPLICATE_CHECK_ID')
    except Exception as err:
        rows.append(row('GEOMETRY_HOLD', 'input', {}, str(err)[:150] or type(err).__name__, 'UNKNOWN'))
    counts.update(Counter(q['status'] for q in rows))
    if counts.get('OK', 0) and not (counts.get('FLAG') or counts.get('UNKNOWN')):
        result['status'] = 'REVIEW'
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('step', type=Path)
    p.add_argument('--dxf', type=Path)
    p.add_argument('--views', type=Path)
    p.add_argument('--output', type=Path)
    params = p.parse_args()
    jobs = json.loads(params.views.read_text('utf-8-sig')) if params.views else None
    report = review(params.step, params.dxf, jobs.get('views') if isinstance(jobs, dict) else jobs)
    if params.output:
        with params.output.open('x', encoding='utf8') as stream:
            json.dump(report, stream, ensure_ascii=False, allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k!='rows'}, ensure_ascii=False, allow_nan=False))
    raise SystemExit(int(report['status']=='HOLD'))
