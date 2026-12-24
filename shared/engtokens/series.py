"""Lossless codec for 1D CAD coordinate lists of raw decimal strings; it never adds absent members.

n: member count; s: decimal places; i: 0-based position; a, d, t: signed integers in 10**-s units.
{"k":"lit","n":n,"v":[...]}                            raw strings, verbatim
{"k":"step","n":n,"s":s,"a":a,"d":d,"x":[[i,t],...]}   p[0]=a, p[i]=p[i-1]+d (t replaces d at i)
{"k":"point","n":n,"s":s,"a":a,"d":d,"x":[[i,t],...]}  p[i]=a+i*d (t replaces p[i])
"""
import json
import re
from collections import Counter
from itertools import accumulate

MAX_POINTS, MAX_SCALE = 100_000, 18
MAX_INT = 2**53 - 1  # still exact in JSON parsers that use doubles; beyond this, stay literal
# Canonical: no '+', exponent, '-0' or surplus zeros; at most 16 integer digits and 18 decimals.
CANONICAL = re.compile(r"(?!-0\Z)(-?)(0|[1-9][0-9]{0,15})(?:\.([0-9]{0,17}[1-9]))?")


def _strings(value):
    if type(value) is not list or len(value) > MAX_POINTS or any(type(p) is not str for p in value):
        raise ValueError(f"expected a list of at most {MAX_POINTS} strings")
    return list(value)


def _int(name, value, low=-MAX_INT, high=MAX_INT):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name}: expected an integer from {low} to {high}")
    return value


def _format(value, scale):
    whole, fraction = divmod(abs(value), 10**scale)
    return "-" * (value < 0) + f"{whole}.{str(fraction).zfill(scale)}".rstrip("0").rstrip(".")


def encode_series(points):
    """Return the smallest candidate code, in compact JSON bytes, that reproduces points exactly."""
    raw = _strings(points)
    codes = [dict(k="lit", n=len(raw), v=raw)]  # the fallback; listed first, so it wins ties
    parts = [CANONICAL.fullmatch(text) for text in raw]
    if len(raw) < 2 or not all(parts):
        return codes[0]
    scale = max(len(m[3] or "") for m in parts)
    values = [int(m[1] + m[2] + (m[3] or "").ljust(scale, "0")) for m in parts]
    steps = [b - a for a, b in zip(values, values[1:])]
    if max(map(abs, values + steps)) > MAX_INT:
        return codes[0]
    for pitch, _ in Counter(steps).most_common(4):
        exceptions = [[i, t] for i, t in enumerate(steps, 1) if t != pitch]  # gap = longer step
        codes.append(dict(k="step", n=len(raw), s=scale, a=values[0], d=pitch, x=exceptions))
        start = Counter(v - i * pitch for i, v in enumerate(values)).most_common(1)[0][0]
        if abs(start) <= MAX_INT:
            exceptions = [[i, v] for i, v in enumerate(values) if v != start + i * pitch]
            codes.append(dict(k="point", n=len(raw), s=scale, a=start, d=pitch, x=exceptions))
    best = min(codes, key=lambda code: len(json.dumps(code, separators=(",", ":")).encode()))
    return best if decode_series(best) == raw else codes[0]


def decode_series(obj):
    """Return the original strings; raise ValueError unless obj is exactly one well-formed code."""
    kind = obj.get("k") if type(obj) is dict else None
    if kind == "lit" and set(obj) == set("knv"):
        raw = _strings(obj["v"])
        _int("n", obj["n"], len(raw), len(raw))
        return raw
    if kind not in ("step", "point") or set(obj) != set("knsadx") or type(obj["x"]) is not list:
        raise ValueError("unknown kind, wrong fields, or x is not a list")
    count, scale = _int("n", obj["n"], 2, MAX_POINTS), _int("s", obj["s"], 0, MAX_SCALE)
    start, pitch = _int("a", obj["a"]), _int("d", obj["d"])
    exceptions, last = {}, 0 if kind == "step" else -1
    for pair in obj["x"]:
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("each exception must be [position, integer]")
        last = _int("position", pair[0], last + 1, count - 1)  # increasing, so no duplicates
        exceptions[last] = _int("exception", pair[1])
        if exceptions[last] == (pitch if kind == "step" else start + last * pitch):
            raise ValueError(f"exception at {last} equals the nominal value")
    if kind == "step":
        values = accumulate((exceptions.get(i, pitch) for i in range(1, count)), initial=start)
    else:
        values = (exceptions.get(i, start + i * pitch) for i in range(count))
    return [_format(_int("value", value), scale) for value in values]
