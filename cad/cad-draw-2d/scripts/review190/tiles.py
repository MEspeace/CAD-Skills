"""Split a printed drawing into overlapping review tiles, and verify a split.

Rectangles are half-open integer pixels [x0, y0, x1, y1], origin at the top left.
Cores partition the whole sheet, blank areas included. Each box contains its core
and extends at least overlap pixels past every interior core edge, so adjacent
boxes share at least 2 * overlap pixels. verify() is not given max_tile or overlap
and does not check them.
"""

MAX_REGIONS = 5000


def _check_int(name, value, minimum):
    if type(value) is not int or value < minimum:  # exact type also rejects bool
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")


def _count(length, max_tile, overlap):
    """Fewest boxes of at most max_tile when neighbours share 2 * overlap."""
    return max(1, -((2 * overlap - length) // (max_tile - 2 * overlap)))


def _spans(length, count, overlap):
    """Return (box_start, box_end, core_start, core_end) for each box on one axis."""
    size = -(-(length + 2 * overlap * (count - 1)) // count)
    starts = [i * (length - size) // max(count - 1, 1) for i in range(count)]
    # Cutting each shared band at its middle leaves >= overlap on both sides.
    cuts = [0] + [(a + size + b) // 2 for a, b in zip(starts, starts[1:])] + [length]
    return [(s, s + size, lo, hi) for s, lo, hi in zip(starts, cuts, cuts[1:])]


def layout(width_px, height_px, max_tile=880, overlap=56):
    """Return [{id, box, core}] top-down, then left to right; ids sort that way too."""
    _check_int("width_px", width_px, 1)
    _check_int("height_px", height_px, 1)
    _check_int("overlap", overlap, 0)
    _check_int("max_tile", max_tile, 2 * overlap + 1)  # room for a 1 px core
    rows = _count(height_px, max_tile, overlap)
    columns = _count(width_px, max_tile, overlap)
    if rows * columns > MAX_REGIONS:
        raise ValueError(f"{rows * columns} regions exceed the limit of {MAX_REGIONS}")
    down = _spans(height_px, rows, overlap)
    across = _spans(width_px, columns, overlap)
    return [
        {
            "id": f"r{row:04d}c{column:04d}",
            "box": [bx0, by0, bx1, by1],
            "core": [cx0, cy0, cx1, cy1],
        }
        for row, (by0, by1, cy0, cy1) in enumerate(down, 1)
        for column, (bx0, bx1, cx0, cx1) in enumerate(across, 1)
    ]


def _rect(tile, key, width_px, height_px):
    rect = tile.get(key)
    if not isinstance(rect, (list, tuple)) or [type(v) for v in rect] != [int] * 4:
        raise ValueError(f"{tile['id']}: {key} must be four integers")
    x0, y0, x1, y1 = rect
    if not (0 <= x0 < x1 <= width_px and 0 <= y0 < y1 <= height_px):
        raise ValueError(f"{tile['id']}: {key} {rect} is empty or out of bounds")
    return x0, y0, x1, y1


def verify(width_px, height_px, tiles):
    """Return True if the tiles are a valid split, else raise ValueError."""
    _check_int("width_px", width_px, 1)
    _check_int("height_px", height_px, 1)
    if not isinstance(tiles, (list, tuple)) or len(tiles) > MAX_REGIONS:
        raise ValueError(f"tiles must be a list of at most {MAX_REGIONS} regions")
    ids, cores = set(), []
    for tile in tiles:
        name = tile.get("id") if isinstance(tile, dict) else None
        if not isinstance(name, str) or not name or not name.isascii():
            raise ValueError("each tile must be a dict with a non-empty ASCII id")
        if name in ids:
            raise ValueError(f"duplicate id {name}")
        ids.add(name)
        box = _rect(tile, "box", width_px, height_px)
        core = _rect(tile, "core", width_px, height_px)
        if core[0] < box[0] or core[1] < box[1] or core[2] > box[2] or core[3] > box[3]:
            raise ValueError(f"{name}: core is not contained in its box")
        cores.append(core)
    # Coverage changes only at core edges, so one check settles every row in a strip.
    edges = sorted({0, height_px} | {y for c in cores for y in (c[1], c[3])})
    for top in edges[:-1]:
        strip = sorted((c[0], c[2]) for c in cores if c[1] <= top < c[3])
        x = 0
        for x0, x1 in strip + [(width_px, width_px)]:
            if x0 != x:
                fault = "missing" if x0 > x else "duplicate"
                raise ValueError(f"{fault} pixels starting at x={min(x, x0)}, y={top}")
            x = x1
    return True
