"""Two-sided independent geometric checks. Units mm. Warnings invalidate equivalence."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BOPAlgo import BOPAlgo_BOP,BOPAlgo_CUT
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Shape

LINEAR_TOL = 1e-4  # mm, for bounding box corners and centroid
RELATIVE_TOL = 1e-6  # for volume, area, inertia and overlap
RESIDUAL_TOL = 1e-6  # mm3, for the total volume left by both cuts


def _number(value):
    """Return a float, refusing NaN, infinity and the 1e100 scale OCCT uses for infinity."""
    value = float(value)
    if not math.isfinite(value) or abs(value) >= 1e90:
        raise ValueError("non-finite measurement")
    return value


def _xyz(point):
    return [_number(v) for v in (point.X(), point.Y(), point.Z())]


def _bodies(shape):
    """Return volume properties per solid, refusing geometry that lies outside a solid."""
    for kind in (TopAbs_SHELL, TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX):
        if TopExp_Explorer(shape, kind, TopAbs_SOLID).More():
            raise ValueError("contains geometry that is not part of a solid")
    bodies, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(explorer.Current(), props, 1e-8, True, False)
        bodies.append(props)
        explorer.Next()
    return bodies


def _inspect(shape):
    """Return metrics for one valid, finite solid of positive volume; refuse anything else."""
    if not isinstance(shape, TopoDS_Shape) or shape.IsNull():
        raise ValueError("null or not a TopoDS_Shape")
    if not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError("BRepCheck_Analyzer reports invalid geometry")
    bodies = _bodies(shape)
    if len(bodies) != 1:
        raise ValueError(f"expected 1 solid, found {len(bodies)}")
    volume = _number(bodies[0].Mass())
    if volume <= RESIDUAL_TOL:
        raise ValueError(f"volume is zero, negative or negligible: {volume} mm3")
    surface, box = GProp_GProps(), Bnd_Box()
    BRepGProp.SurfaceProperties_s(shape, surface, 1e-8)
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    area = _number(surface.Mass())
    if area <= 0 or box.IsVoid():
        raise ValueError("zero surface area or void bounding box")
    tensor = bodies[0].MatrixOfInertia()
    cells = ((1, 1), (2, 2), (3, 3), (1, 2), (1, 3), (2, 3))
    return {
        "bodies": len(bodies),
        "volume_mm3": volume,
        "area_mm2": area,
        "centroid_mm": _xyz(bodies[0].CentreOfMass()),
        "bbox_mm": _xyz(box.CornerMin()) + _xyz(box.CornerMax()),
        "inertia_mm5": [_number(tensor.Value(row, col)) for row, col in cells],
    }


def _residual(keep, remove):
    """Measure keep minus remove on deep copies, so the two cuts share nothing.
    An empty compound is a normal result and measures 0."""
    cut = BOPAlgo_BOP()
    cut.SetOperation(BOPAlgo_CUT)
    cut.AddArgument(BRepBuilderAPI_Copy(keep).Shape())
    cut.AddTool(BRepBuilderAPI_Copy(remove).Shape())
    cut.Perform()
    if cut.HasErrors() or cut.Shape().IsNull():
        raise RuntimeError("boolean cut failed or returned a null shape")
    shape = cut.Shape()
    volumes = [abs(_number(body.Mass())) for body in _bodies(shape)]
    valid = not volumes or BRepCheck_Analyzer(shape).IsValid()
    return {
        "solids": len(volumes),
        "volume_mm3": math.fsum(volumes),
        "clean": valid and not cut.HasWarnings(),
    }


def compare(src, actual):
    """Return a JSON-ready dict with the keys approved, match and metrics."""
    metrics = {"reasons": []}
    result = {"approved": False, "match": False, "metrics": metrics}
    stages = (
        ("source", lambda: _inspect(src)),
        ("actual", lambda: _inspect(actual)),
        ("missing", lambda: _residual(src, actual)),
        ("extra", lambda: _residual(actual, src)),
    )
    for name, run in stages:
        try:
            metrics[name] = run()
        except Exception as exc:
            metrics["reasons"].append(f"{name}: {type(exc).__name__}: {exc}")
            return result
    a, b, missing, extra = (metrics[name] for name, run in stages)
    volume, lost, added = a["volume_mm3"], missing["volume_mm3"], extra["volume_mm3"]
    gap = {
        key: max(abs(p - q) for p, q in zip(a[key], b[key]))
        for key in ("bbox_mm", "centroid_mm", "inertia_mm5")
    }
    # Both cuts must imply the same overlap: V(src) - V(missing) == V(actual) - V(extra).
    overlap_gap = abs((volume - lost) - (b["volume_mm3"] - added))
    measured = {
        "volume_rel": (abs(volume - b["volume_mm3"]) / volume, RELATIVE_TOL),
        "area_rel": (abs(a["area_mm2"] - b["area_mm2"]) / a["area_mm2"], RELATIVE_TOL),
        "inertia_rel": (gap["inertia_mm5"] / max(map(abs, a["inertia_mm5"])), RELATIVE_TOL),
        "bbox_mm": (gap["bbox_mm"], LINEAR_TOL),
        "centroid_mm": (gap["centroid_mm"], LINEAR_TOL),
        "residual_mm3": (lost + added, min(RESIDUAL_TOL, RELATIVE_TOL * volume)),
        "overlap_rel": (overlap_gap / volume, RELATIVE_TOL),
        "unclean_cuts": (2 - missing["clean"] - extra["clean"], 0),
    }
    metrics["checks"] = {
        name: {"value": value, "limit": limit, "ok": value <= limit}
        for name, (value, limit) in measured.items()
    }
    metrics["reasons"] = [name for name, check in metrics["checks"].items() if not check["ok"]]
    result["match"] = not metrics["reasons"]
    return result
