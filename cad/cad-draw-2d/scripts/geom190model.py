"""Independent STEP inventory and hidden-line intervals with source B-Rep ownership.

Input IDs are local to one source hash and body occurrence. No CAD producer or
generated view geometry is imported. Unit of length is model millimetres.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
import math
from pathlib import Path

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.HLRAlgo import HLRAlgo_EdgeIterator, HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_FaceIterator
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from oracle157 import _bounds, _scene


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def refs(shape, kind):
    walk = TopExp_Explorer(shape, kind)
    while walk.More():
        yield walk.Current()
        walk.Next()


def rounded(values):
    return np.asarray(values).round(8).tolist()


def feature_groups(faces):
    """Group coaxial trims per occurrence, never merge unrelated bodies by name."""
    walls = defaultdict(list)
    for key, v in faces.items():
        if v['surface'] != 'Cylinder':
            yield v['surface'] + '_patch', [key], {}
            continue
        n = np.array(v['axis'])
        p = np.array(v['location_mm'])
        n *= 1 if n[np.argmax(np.abs(n))] > 0 else -1
        root = p - (p @ n) * n
        a, b = sorted((v['end_centres_mm'] @ n).tolist())
        bucket = (key.split('.')[0], tuple(n.round(6)), tuple(root.round(5)), v['inward'])
        walls[bucket].append((a, b, key))
    for (_, axis, base, inner), spans in walls.items():
        chains = []
        for a, b, key in sorted(spans):
            if not chains or a > chains[-1][1] + 1.e-5:
                chains.append([a, b, [key]])
            else:
                chains[-1][1] = max(chains[-1][1], b)
                chains[-1][2].append(key)
        for a, b, keys in chains:
            sizes = sorted({faces[k]['diameter_mm'] for k in keys})
            # A full periodic parameter range need not imply an uninterrupted wall.
            # Keep the evidence and label it a candidate, not a production decision.
            role = 'internal' if inner else 'external'
            yield role + '_cylindrical_group', keys, dict(
                axis=rounded(axis), axis_foot_mm=rounded(base), axial_range_mm=rounded([a, b]),
                diameters_mm=sizes, design_intent='UNSPECIFIED')


def same_key(index, obj):
    result = [k for previous, k in index.get(hash(obj), ()) if obj.IsSame(previous)]
    return result[0] if len(result) == 1 else None


@lru_cache(maxsize=4)
def read_model(path, sha):
    reader = STEPControl_Reader()
    require(reader.ReadFile(path) == IFSelect_RetDone and reader.TransferRoots() > 0, 'STEP_READ')
    root = reader.OneShape()
    faces, edges, bodies = {}, {}, {}
    reverse = defaultdict(list)
    for i, raw in enumerate(refs(root, TopAbs_SOLID), 1):
        body = TopoDS.Solid(raw)
        prefix = f'B{i}'
        mass = GProp_GProps()
        BRepGProp.VolumeProperties_s(body, mass)
        local = defaultdict(list)
        vertices = defaultdict(list)
        ne = nv = 0
        own = []
        for j, raw_face in enumerate(refs(body, TopAbs_FACE), 1):
            face = TopoDS.Face(raw_face)
            fid = prefix + '.F' + str(j)
            own.append(fid)
            reverse[hash(face)].append((face, fid))
            surface = BRepAdaptor_Surface(face)
            kind = surface.GetType().name.removeprefix('GeomAbs_')
            measure = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, measure)
            detail = dict(body=prefix, surface=kind, edges=[], area_mm2=measure.Mass(),
                          center_mm=rounded(measure.CentreOfMass().Coord()),
                          bounds_mm=rounded(_bounds(face).ravel()))
            if kind in ('Cylinder', 'Plane', 'Cone', 'Torus', 'Sphere'):
                primitive = getattr(surface, kind)()
                detail['axis'] = list(primitive.Position().Direction().Coord())
                detail['location_mm'] = list(primitive.Location().Coord())
                if kind == 'Cylinder':
                    n, p = np.array(detail['axis']), np.array(detail['location_mm'])
                    ends = np.array([surface.FirstVParameter(), surface.LastVParameter()])
                    detail.update(inward=face.Orientation() == TopAbs_REVERSED,
                                  diameter_mm=round(2 * primitive.Radius(), 8),
                                  end_centres_mm=rounded(p + ends[:, None] * n),
                                  parameter_span_rad=round(surface.LastUParameter()-surface.FirstUParameter(), 8))
                if kind == 'Cone':
                    detail['semi_angle_rad'] = primitive.SemiAngle()
                if kind == 'Torus':
                    detail.update(major_mm=primitive.MajorRadius(), minor_mm=primitive.MinorRadius())
                if kind == 'Sphere':
                    detail['radius_mm'] = primitive.Radius()
            faces[fid] = detail
            for raw_edge in refs(face, TopAbs_EDGE):
                edge = TopoDS.Edge(raw_edge)
                eid = same_key(local, edge)
                if not eid:
                    ne += 1
                    eid = prefix + '.E' + str(ne)
                    local[hash(edge)].append((edge, eid))
                    reverse[hash(edge)].append((edge, eid))
                    degenerate = BRep_Tool.Degenerated_s(edge)
                    prop = GProp_GProps()
                    if not degenerate:
                        BRepGProp.LinearProperties_s(edge, prop)
                    curve = ('Degenerate' if degenerate else
                             BRepAdaptor_Curve(edge).GetType().name.removeprefix('GeomAbs_'))
                    ends = []
                    for point in refs(edge, TopAbs_VERTEX):
                        vid = same_key(vertices, point)
                        if not vid:
                            nv += 1
                            vid = prefix + '.P' + str(nv)
                            vertices[hash(point)].append((point, vid))
                        ends.append([vid, rounded(BRep_Tool.Pnt_s(TopoDS.Vertex(point)).Coord())])
                    edges[eid] = dict(body=prefix, curve=curve, length_mm=prop.Mass(), vertices=ends, faces=[])
                edges[eid]['faces'].append(fid)
                detail['edges'].append(eid)
        # Second walk catches orphan edges/vertices, including malformed shell imports.
        for shape_class, index, count in [(TopAbs_EDGE, local, ne), (TopAbs_VERTEX, vertices, nv)]:
            visited = {same_key(index, r) for r in refs(body, shape_class)}
            require(None not in visited and len(visited) == count, 'ORPHAN_TOPOLOGY')
        bodies[prefix] = dict(volume_mm3=mass.Mass(), bounds_mm=rounded(_bounds(body).ravel()),
                              valid=BRepCheck_Analyzer(body).IsValid(), faces=own, edges=ne, vertices=nv)
    require(bodies and faces and edges, 'NO_CLOSED_GEOMETRY')
    features = {f'G{i}': dict(role=role, faces=keys, **data)
                for i, (role, keys, data) in enumerate(feature_groups(faces), 1)}
    require(sorted(f for feature in features.values() for f in feature['faces']) == sorted(faces),
            'GROUP_COVERAGE')
    overlap = {}
    try:
        overlap['tested_pairs'] = _scene(path, sha)[2]
    except Exception as err:
        overlap['issue'] = str(err)[:200]
    require(digest(path) == sha, 'STEP_CHANGED')
    return root, reverse, bodies, faces, edges, features, overlap


@lru_cache(maxsize=36)
def intervals(path, sha, axes):
    body,parents,bodies,*_ = read_model(path,sha)
    frame=np.array(axes).reshape(3,3)
    bounds=np.array([q['bounds_mm'] for q in bodies.values()]).reshape((-1,2,3))
    centre=(bounds[:,0].min(0)+bounds[:,1].max(0))/2
    left=(bounds[:,0]+bounds[:,1])/2 @ frame[:2].T
    half=(bounds[:,1]-bounds[:,0])/2 @ np.abs(frame[:2].T)
    low=(left-half).min(0)-.001
    high=(left+half).max(0)+.001
    def safe(lines):
        return all(np.all((low<=pts)&(pts<=high)) for _,_,pts in lines)
    out = _extract(body,parents,frame)
    if not all(safe(lines) for lines in out):
        # A numerically unstable OCC outline can project thousands of mm off
        # the part. Retry in a *different* coordinate system and map every
        # interval back to the original unmodified STEP topology.
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Trsf,gp_Vec
        factor=8.
        xf=gp_Trsf()
        xf.SetScale(gp_Pnt(),factor)
        xf.SetTranslationPart(gp_Vec(*(-centre*factor)))
        operation=BRepBuilderAPI_Transform(body,xf,True)
        require(operation.IsDone(),'RESCALE_FAILURE')
        trace=defaultdict(list)
        for entries in parents.values():
            for old,key in entries:
                new=operation.ModifiedShape(old)
                trace[hash(new)].append((new,key))
        retry=_extract(operation.Shape(),trace,frame,factor,centre)
        for j in (0,1):
            if not safe(out[j]):
                require(safe(retry[j]),'PHANTOM_HLR')
                out[j]=retry[j]
    return out


def _extract(body, parents, frame, factor=1., centre=None, *, transitions=None):
    """Read 3D visibility intervals straight from OCC and trace them to originals.

    OCC creates split edges and new silhouettes. NewSOldS points to an original
    edge or generating surface, never infer source identity from rounded XY.
    """
    algo = HLRBRep_Algo()
    algo.Add(body)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*frame[2]), gp_Dir(*frame[0]))))
    algo.Update()
    algo.Hide()
    data = algo.DataStructure()
    original = algo.ShapeBounds(1).Shape().DataStructure()
    edge_map = data.EdgeMap()
    records = data.EDataArray()
    contour = set()
    walk = HLRBRep_FaceIterator()
    for j in range(1, data.NbFaces()+1):
        walk.InitEdge(data.FDataArray().Value(j))
        while walk.MoreEdge():
            if walk.OutLine() or walk.Internal():
                contour.add(walk.Edge())
            walk.NextEdge()
    lines = [[], []]
    for i in range(1, data.NbEdges()+1):
        entity = records.Value(i)
        regular = (entity.Rg1Line() or entity.RgNLine()) and i not in contour
        if entity.Vertical() or (regular and transitions is None):
            continue
        edge = edge_map.FindKey(i)
        owner = same_key(parents, original.NewSOldS(edge))
        curve = entity.Geometry().GetCurve()
        for j, name in enumerate(('Visible', 'Hidden')):
            walk = HLRAlgo_EdgeIterator()
            getattr(walk, 'Init' + name)(entity.Status())
            while getattr(walk, 'More' + name)():
                low, _, high, _ = getattr(walk, name)()
                getattr(walk, 'Next' + name)()
                if high-low <= 1.e-13:
                    continue
                if curve.GetType().name == 'GeomAbs_Line':
                    xyz = np.array([curve.Value(u).Coord() for u in (low, high)])
                else:
                    sample = GCPnts_QuasiUniformDeflection(curve, .0002, low, high)
                    require(sample.IsDone() and 1 <= sample.NbPoints() <= 100000, 'CURVE_SAMPLING')
                    xyz = np.array([sample.Value(k).Coord() for k in range(1, sample.NbPoints()+1)])
                if centre is not None:
                    xyz = xyz/factor + centre
                xy = xyz @ frame[:2].T
                if len(xy) > 1 and np.ptp(xy, axis=0).max() > 1.e-6:
                    if regular:
                        # Keep seams separate. A regular edge shared with a
                        # silhouette is already a required visible interval.
                        transitions[j].append((owner, i, xy, entity.RgNLine()))
                    else:
                        lines[j].append((owner, i, xy))
    require(lines[0], 'NO_HLR_GEOMETRY')
    return lines
