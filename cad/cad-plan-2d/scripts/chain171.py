"""Independent consistency check for an explicitly given 1D dimension chain (normalized mm).

Stations are the two part ends (0 and length) plus every span endpoint; endpoints within tol
of each other are one station. Control spans must form a spanning tree over all stations, so
a part end or feature that no control span reaches is rejected as underdetermined. Reference
spans may close loops but must still measure correctly. Successive, datum and mixed schemes
are accepted, and partly overlapping spans are allowed on different tiers.
"""
import math
from itertools import combinations


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _real(value, reason):
    _require(isinstance(value, (int, float)) and not isinstance(value, bool), reason)
    try:
        value = float(value)
    except OverflowError:  # integer beyond float range
        value = math.inf
    _require(math.isfinite(value), reason)
    return value


def _rows(items, numeric, what):
    """Return validated copies of the records, keyed by id."""
    _require(isinstance(items, list), f"malformed {what} list")
    keys, rows = {"id", "tier", "role", *numeric}, {}
    for item in items:
        _require(isinstance(item, dict) and set(item) == keys, f"malformed {what}")
        name, tier = item["id"], item["tier"]
        _require(isinstance(name, str) and name.strip(), f"invalid {what} id")
        _require(name not in rows, f"duplicate {what} id")
        _require(isinstance(tier, int) and not isinstance(tier, bool) and tier >= 0,
                 f"invalid {what} tier")
        _require(item["role"] in ("control", "reference"), f"invalid {what} role")
        rows[name] = item | {key: _real(item[key], f"invalid {what} {key}") for key in numeric}
    return rows


def verify(length, spans, observations, tol=0.0001):
    """Return summary counts for a consistent chain, else raise ValueError with a fixed reason."""
    length, tol = _real(length, "invalid length"), _real(tol, "invalid tolerance")
    _require(length > 0, "invalid length")
    eps = 4 * math.ulp(length)  # float rounding allowance, so a deviation of exactly tol passes
    limit = tol + eps
    _require(tol >= 0 and limit < length, "invalid tolerance")
    declared = _rows(spans, ("lo", "hi"), "span")
    observed = _rows(observations, ("lo", "hi", "value"), "observation")
    _require(declared, "empty chain")
    _require(declared.keys() <= observed.keys(), "missing observation")
    _require(observed.keys() <= declared.keys(), "extra observation")

    worst = 0.0
    for name, span in declared.items():
        lo, hi, seen = span["lo"], span["hi"], observed[name]
        _require(lo >= -eps and hi <= length + eps, "span outside length")
        _require(hi - lo > limit, "reversed or degenerate span")
        _require(max(abs(seen["lo"] - lo), abs(seen["hi"] - hi)) <= limit, "endpoint mismatch")
        _require(seen["tier"] == span["tier"], "tier mismatch")
        _require(seen["role"] == span["role"], "role mismatch")
        error = abs(seen["value"] - (hi - lo))
        _require(error <= limit, "value mismatch")
        worst = max(worst, error)

    ends = [span[key] for span in declared.values() for key in ("lo", "hi")]
    index, stations, first, last = {}, 0, 0.0, -math.inf
    for point in sorted([0.0, length, *ends]):
        if point - last > limit:
            stations, first = stations + 1, point
        _require(point - first <= limit, "ambiguous stations")  # near-equal run wider than tol
        index[point], last = stations - 1, point

    links = [(index[s["lo"]], index[s["hi"]], s["tier"], s["role"]) for s in declared.values()]
    _require(len({link[:2] for link in links}) == len(links), "duplicate span endpoints")
    controls = [link for link in links if link[3] == "control"]
    group = list(range(stations))
    for start, end, *_ in controls:
        old, new = group[start], group[end]
        _require(old != new, "control loop")
        group = [new if label == old else label for label in group]
    reached = {station for link in controls for station in link[:2]}
    _require(len(reached) == stations, "underdetermined station")
    _require(len(set(group)) == 1, "disconnected chain")

    for pair in combinations(links, 2):
        near, far = sorted(pair, key=lambda link: link[2])
        if max(near[0], far[0]) < min(near[1], far[1]):  # interiors overlap, not just touch
            _require(near[2] < far[2], "same-tier overlap")
            _require(far[0] < near[0] or far[1] > near[1], "nested span outside its container")
    return {"controls": len(controls), "references": len(links) - len(controls),
            "stations": stations, "tiers": len({link[2] for link in links}), "max_error_mm": worst}
