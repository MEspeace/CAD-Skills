import math


def verify(doc, styles, paper_factor, tol=.0001):

    """Check model-space line styles in an ezdxf doc. Read-only; not a certification.

    Raises ValueError("TAG: detail") at the first fault; only TAG is stable. tol is
    relative for scales and absolute paper mm for dashes. Also rejects no-plot layers,
    shape/text linetypes, bad code 40/73 totals and a drawing with nothing to check.
    Not covered: block/dimension contents (see unopened_refs), polyline widths, CTB/STB,
    transparency, MSLTSCALE, viewports, how paper_factor was derived, and invalid tags
    that ezdxf repaired on load.
    """
    def need(ok, tag, *detail):
        if not ok:
            raise ValueError(tag + ": " + " ".join(map(str, detail)))

    def number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    need(number(tol) and 0 <= tol < 1, "INPUT_TOL", tol)
    need(number(paper_factor) and paper_factor > 0, "INPUT_PAPER_FACTOR", paper_factor)
    need(isinstance(styles, dict) and styles, "INPUT_STYLES", "empty or not a dict")
    ltscale = doc.header.get("$LTSCALE")
    need(number(ltscale) and math.isclose(ltscale, paper_factor, rel_tol=tol),
         "HEADER_LTSCALE", ltscale, "expected", paper_factor)
    counts, ltypes = {}, set()
    for name, style in styles.items():
        need(isinstance(name, str) and name.lower() not in counts, "INPUT_LAYER", name)
        need(isinstance(style, dict), "INPUT_STYLE", name)
        weight, color, ltype, pattern = map(style.get, ("lineweight", "color", "linetype", "pattern"))
        need(type(weight) is int and weight >= 0, "INPUT_LINEWEIGHT", name, weight)
        need(type(color) is int and 0 < color < 256, "INPUT_COLOR", name, color)
        need(isinstance(ltype, str) and ltype.lower() not in ("", "bylayer", "byblock"),
             "INPUT_LINETYPE", name, ltype)
        need(isinstance(pattern, (list, tuple)) and all(map(number, pattern))
             and (not pattern or min(pattern) < 0 <= max(pattern)), "INPUT_PATTERN", name, pattern)
        need(name in doc.layers, "LAYER_MISSING", name)
        layer = doc.layers.get(name).dxf
        aci, lw = layer.get("color", 7), layer.get("lineweight", -3)
        lt = layer.get("linetype", "Continuous")
        need(aci > 0 and not layer.get("flags", 0) & 1, "LAYER_INVISIBLE", name)
        need(layer.get("plot", 1), "LAYER_NOPLOT", name)
        need(aci == color, "LAYER_COLOR", name, aci, "expected", color)
        need(layer.get("true_color") is None, "LAYER_TRUE_COLOR", name)
        need(lt.lower() == ltype.lower(), "LAYER_LINETYPE", name, lt, "expected", ltype)
        need(lw == weight, "LAYER_LINEWEIGHT", name, lw, "expected", weight)
        need(ltype in doc.linetypes, "LTYPE_MISSING", ltype)
        tags = doc.linetypes.get(ltype).pattern_tags.tags
        dashes = [t.value for t in tags if t.code == 49]
        total = {t.code: t.value for t in tags if t.code in (40, 73)}
        same = [math.isclose(a, b, rel_tol=0, abs_tol=tol) for a, b in zip(dashes, pattern)]
        need(not any(t.code == 74 and t.value for t in tags), "LTYPE_COMPLEX", ltype)
        need(len(dashes) == len(pattern) and all(same), "LTYPE_PATTERN", ltype, dashes, "expected", pattern)
        need(total.get(73, 0) == len(dashes) and math.isclose(
            total.get(40, 0), math.fsum(map(abs, dashes)), abs_tol=tol), "LTYPE_TOTAL", ltype, total)
        counts[name.lower()] = 0
        ltypes.add(ltype.lower())
    uncontrolled = unopened = 0
    for e in doc.modelspace():
        d, kind = e.dxf, e.dxftype()
        need(d.is_supported("layer"), "ENTITY_UNREADABLE", e)
        unopened += kind in ("INSERT", "ACAD_TABLE") or kind.endswith("DIMENSION")
        key = d.get("layer", "0").lower()
        if key not in counts:
            uncontrolled += 1
            continue
        counts[key] += 1
        need(not d.get("invisible", 0), "ENTITY_INVISIBLE", e)
        need(d.get("color", 256) == 256, "ENTITY_COLOR", e, d.get("color"))
        need(d.get("true_color") is None, "ENTITY_TRUE_COLOR", e)
        need(d.get("linetype", "BYLAYER").upper() == "BYLAYER", "ENTITY_LINETYPE", e, d.get("linetype"))
        need(d.get("lineweight", -1) == -1, "ENTITY_LINEWEIGHT", e, d.get("lineweight"))
        need(math.isclose(d.get("ltscale", 1), 1, rel_tol=tol), "ENTITY_LTSCALE", e, d.get("ltscale"))
    n = list(counts.values())
    need(any(n), "ENTITY_NONE", "no entity on a controlled layer")
    return {"layers": len(n), "linetypes": len(ltypes), "entities": sum(n), "empty_layers": n.count(0),
            "uncontrolled": uncontrolled, "unopened_refs": unopened}
