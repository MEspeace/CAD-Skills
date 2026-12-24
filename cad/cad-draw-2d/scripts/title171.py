"""Review-only check of AutoCAD title block records; it opens no files or drawings.

A pass means the records agree with spec, not that the sheet meets any drawing standard.
Not covered: drawn border lines (the frame is derived from margin), printed text without
a record, glyphs the plot font cannot show, and live fields recorded as evaluated text.
"""
import re
import sys
import unicodedata
from itertools import combinations

MIN_INK = 1.4  # mm, vertical extent (horizontal text); a lone "-" or "一" can fall short
EPS = 1e-6  # mm, float slack so edges may touch; tol covers only ink leaving its own cell
KEYS = {"tag", "value", "box", "cell", "visible"}
HIDDEN = {"Cc", "Cf", "Cs", "Zl", "Zp"}  # control, format, surrogate, line separators
# Refused even if meant literally: %%c codes, %<fields>%, MText backslash and braces, ^J codes
MARKUP = re.compile(r"%%|%<|>%|[\\{}]|\^[@-_]")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value, name):
    _need(isinstance(value, str), f"{name} must be a string, got {type(value).__name__}")
    hidden = [f"U+{ord(c):04X}" for c in value if unicodedata.category(c) in HIDDEN]
    _need(not hidden, f"{name} has control or invisible characters {hidden}")
    _need(not MARKUP.search(value), f"{name} has an AutoCAD control or field code: {value!r}")
    return value


def _nums(values, name, size=4):
    ok = isinstance(values, (list, tuple)) and len(values) == size and all(
        isinstance(v, (int, float)) and not isinstance(v, bool)
        and abs(v) <= sys.float_info.max for v in values)
    _need(ok, f"{name} must be {size} finite numbers, got {values!r}")
    return [float(v) for v in values]


def _rect(values, name, outer, slack=EPS, blank=False):
    x0, y0, x1, y1 = rect = _nums(values, name)
    side = min(x1 - x0, y1 - y0)
    _need(side > EPS or (blank and side >= 0), f"{name} has reversed or zero extents {rect}")
    out = max(outer[0] - x0, outer[1] - y0, x1 - outer[2], y1 - outer[3])
    _need(out <= slack, f"{name} {rect} leaves {outer} by {out:.7g} mm")
    return rect


def check(spec, observations, width, height, margin, tol=0.08):
    """Return {"fields": n, "filled": n} or raise ValueError at the first problem found."""
    _need(isinstance(spec, dict) and spec, "spec must be a non-empty dict")
    for tag, expected in spec.items():
        _need(_text(tag, "spec tag"), "spec has an empty tag")
        _text(expected, f"spec {tag!r}")
    width, height, tol = _nums([width, height, tol], "width, height, tol", 3)
    _need(min(width, height) > 0 and tol >= 0, "width and height must be > 0 and tol >= 0")
    left, bottom, right, top = _nums(margin, "margin")
    frame = _rect([left, bottom, width - right, height - top], "frame", [0, 0, width, height])
    _need(isinstance(observations, (list, tuple)), "observations must be a list")
    found, cells, inks = {}, {}, {}
    for index, item in enumerate(observations):
        _need(isinstance(item, dict) and KEYS <= item.keys(),
              f"observation {index} must be a dict with keys {sorted(KEYS)}")
        tag = _text(item["tag"], f"observation {index} tag")
        _need(tag not in found, f"duplicate tag {tag!r}")
        found[tag] = item
    missing, extra = sorted(spec.keys() - found.keys()), sorted(found.keys() - spec.keys())
    _need(not missing and not extra, f"missing tags {missing}, extra tags {extra}")
    for tag, item in found.items():
        value, box = _text(item["value"], f"{tag} value"), item["box"]
        _need(value == spec[tag], f"{tag} value is {value!r}, expected {spec[tag]!r}")
        _need(item["visible"] is True, f"{tag} visible must be True, got {item['visible']!r}")
        cell = cells[tag] = _rect(item["cell"], f"{tag} cell", frame)
        _need(box is not None or not value, f"{tag} value {value!r} has no measured box")
        if box is not None:
            box = inks[tag] = _rect(box, f"{tag} box", cell, tol + EPS, blank=not value)
            h = box[3] - box[1]
            _need(not value or h >= MIN_INK - EPS, f"{tag} ink height {h:.7g} mm < {MIN_INK}")
    for kind, rects in (("cells", cells), ("ink", inks)):
        for (tag_a, a), (tag_b, b) in combinations(rects.items(), 2):
            depth = min(min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]))
            _need(depth <= EPS, f"{kind} of {tag_a!r} and {tag_b!r} overlap by {depth:.7g} mm")
    return {"fields": len(found), "filled": sum(map(bool, spec.values()))}
