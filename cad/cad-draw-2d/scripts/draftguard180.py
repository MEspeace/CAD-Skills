"""Read-only observations for arbitrary DXF snapshots, independent of the 1.8 project index.

Illustrative use: observe(next_dxf, phase='draft', baseline=last_dxf). Drawing names
are untrusted data. Never expose a filesystem path or accept one in an MCP call.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import stat

_PHASES = ('preflight', 'draft', 'final')
_TEXT = {'TEXT', 'MTEXT', 'ATTRIB', 'ATTDEF'}
_DIMS = {'DIMENSION', 'ARC_DIMENSION', 'LARGE_RADIAL_DIMENSION'}
_SIMPLE = {'LINE', 'CIRCLE', 'ARC', 'POINT', 'ELLIPSE', 'SOLID', 'TRACE',
           'LWPOLYLINE', 'POLYLINE', 'SPLINE', 'HATCH', '3DFACE', 'LEADER'} | _TEXT
_MAX_FILE = 48 * 1024 * 1024
_MAX_COUNT = 150000
_MAX_DEPTH = 12


class _Stop(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise _Stop(reason)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    path = Path(path)
    _require(path.suffix.lower() == '.dxf' and '..' not in path.parts, 'DXF_REQUIRED')
    path = path.absolute()
    for item in (*reversed(path.parents), path):
        s = item.lstat()
        _require(not stat.S_ISLNK(s.st_mode) and not (
            getattr(s, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT), 'LINK')
    _require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'UNSAFE_INPUT')
    _require(0 < s.st_size <= _MAX_FILE, 'INPUT_SIZE')
    with path.open('rb') as stream:
        raw = stream.read(_MAX_FILE + 1)
    _require(len(raw) == s.st_size, 'INPUT_CHANGED')
    return raw


def _load(raw):
    import io
    import ezdxf
    if raw.startswith(b'AutoCAD Binary DXF'):
        from ezdxf.lldxf.tagger import binary_tags_loader
        return ezdxf.document.Drawing.load(binary_tags_loader(raw, errors='strict'))
    info = ezdxf.filemanagement.dxf_stream_info(io.StringIO(raw.decode('latin1'), newline=None))
    return ezdxf.read(io.StringIO(raw.decode(info.encoding, errors='strict'), newline=None))


def _label(value):
    text = str(value).upper()
    if len(text) > 72 or not text.isprintable() or any(x in text for x in ('/', '\\', ':')):
        return '#' + _sha(text.encode())[:16]
    return text


def _number(x):
    value = float(x)
    _require(math.isfinite(value), 'NONFINITE')
    # Native units. Suppress serialization noise in the observation, never in the file hash.
    return round(value, 10) or 0.0


def _value(x):
    if isinstance(x, (float, int)):
        return _number(x)
    if isinstance(x, str) or x is None:
        return x
    return [_value(v) for v in x]


def _signature(e, visible):
    """A changed signature means removed OR edited. Never identify objects by handle alone."""
    d = e.dxf
    typ = e.dxftype()
    fields = ('start end center radius start_angle end_angle thickness extrusion '
              'major_axis ratio start_param end_param insert align_point rotation align_mode '
              'xscale yscale zscale height char_height width oblique halign valign '
              'text_direction attachment_point flags elevation const_width location '
              'invisible ltscale color true_color lineweight transparency '
              'defpoint defpoint2 defpoint3 defpoint4 defpoint5 text_midpoint '
              'angle oblique_angle horizontal_direction').split()
    data = {key: _value(getattr(d, key)) for key in fields if d.is_supported(key)}
    data['visible'] = visible
    for key in ('style', 'dimstyle', 'linetype', 'name'):
        if d.is_supported(key):
            data[key] = _label(getattr(d, key))
    if typ in {'TEXT', 'ATTDEF', 'ATTRIB'}:
        if not d.halign and not d.valign:
            data.pop('align_point', None)  # baseline-left alignment ignores DXF group 11
        elif d.halign not in (3, 5) and d.hasattr('align_point'):
            data.pop('insert', None)  # centered/right text uses group 11. FIT/ALIGNED require both.
        if typ != 'TEXT':
            data['tag'] = d.tag
    if typ in _TEXT | _DIMS:
        data['text'] = e.text if typ == 'MTEXT' else d.text
        if typ in _DIMS:
            data['kind'] = d.dimtype
            if e.has_xdata('ACAD'):
                data['xdata'] = [(t.code, _value(t.value)) for t in e.get_xdata('ACAD')]
    if typ == 'LWPOLYLINE':
        data['points'] = _value(e.get_points())
    elif typ == 'POLYLINE':
        data['points'] = _value([(v.dxf.location, v.dxf.bulge, v.dxf.start_width, v.dxf.end_width)
                                 for v in e.vertices])
    elif typ in {'SPLINE', 'HATCH', 'SOLID', 'TRACE', '3DFACE', 'LEADER'}:
        from ezdxf.lldxf.tagwriter import TagCollector
        data['geometry'] = [(t.code, _value(t.value)) for t in TagCollector.dxftags(e)
                            if t.code not in (5, 330, 360)]
    return _sha(json.dumps(data, sort_keys=True, allow_nan=False).encode())


def _union(box, point):
    x, y = _number(point[0]), _number(point[1])
    if not box:
        box[:] = [x, y, x, y]
    else:
        box[:] = min(x, box[0]), min(y, box[1]), max(x, box[2]), max(y, box[3])


def _unit(code):
    # Unknown remains unknown. Never infer unit from language, sheet size or region.
    return {1: ('in', 25.4), 2: ('ft', 304.8), 4: ('mm', 1.0), 5: ('cm', 10.0),
            6: ('m', 1000.0), 7: ('km', 1e6), 13: ('um', .001)}.get(code, ('unknown', None))


def _scan(path, limit):
    from ezdxf import bbox
    raw = _read(path)
    doc = _load(raw)
    unit, factor = _unit(doc.units)
    current = _label(doc.header.get('$CLAYER', '0'))
    textstyle = _label(doc.header.get('$TEXTSTYLE', 'Standard'))
    dimstyle = _label(doc.header.get('$DIMSTYLE', 'Standard'))
    celtype = _label(doc.header.get('$CELTYPE', 'BYLAYER'))
    text_height = _number(doc.header.get('$TEXTSIZE', 0))
    layers, tables, extents, height_range = {}, {}, {}, []
    risks, signatures, counts, styles, dims, used, types, lines = (Counter() for _ in range(8))

    def flag(code, name='', severity='UNKNOWN'):
        risks[severity, code, name] += 1

    if factor is None:
        flag('UNIT_UNRESOLVED', severity='HOLD')
    for layer in doc.layers:
        d = layer.dxf
        key = _label(d.name)
        _require(key not in layers, 'AMBIGUOUS_LAYER')
        flags = [n for n, condition in (
            ('OFF', layer.is_off()), ('FROZEN', layer.is_frozen()),
            ('LOCKED', layer.is_locked()), ('NO_PLOT', not d.plot or key == 'DEFPOINTS'),
            ('XREF', d.flags & 16 or '|' in key), ('NEW_VIEWPORT_FROZEN', d.flags & 2),
            ('UNDEFINED_LINETYPE', d.linetype not in doc.linetypes)) if condition]
        layers[key] = dict(flags=flags, linetype=_label(d.linetype), color=abs(d.color),
                           weight=d.lineweight, rgb=d.get('true_color'))
        tables['LAYER', key] = layers[key]
    for item in doc.linetypes:
        tags = item.pattern_tags.tags
        pattern = [_number(t.value) for t in tags if t.code == 49]
        tables['LINETYPE', _label(item.dxf.name)] = dict(
            dashes=pattern[:24], segments=len(pattern), complex=any(t.code == 74 and t.value for t in tags))
        if len(pattern) > 24:
            tables['LINETYPE', _label(item.dxf.name)]['pattern_sha'] = _sha(json.dumps(pattern).encode())
    for item in doc.styles:
        d = item.dxf
        tables['TEXTSTYLE', _label(d.name)] = dict(font=_label(d.font), height=_number(d.height),
                                                   width=_number(d.width))
    for item in doc.dimstyles:
        d = item.dxf
        tables['DIMSTYLE', _label(d.name)] = {k: _value(getattr(d, k)) for k in (
            'dimtxt', 'dimasz', 'dimlfac', 'dimscale', 'dimdec', 'dimlunit', 'dimtad',
            'dimtol', 'dimtp', 'dimtm', 'dimtxsty') if d.is_supported(k)}
        tables['DIMSTYLE', _label(d.name)]['dimtxsty'] = _label(d.dimtxsty)
        if not d.hasattr('dimdec'):
            tables['DIMSTYLE', _label(d.name)]['dimdec'] = None
    if current not in layers:
        flag('CURRENT_LAYER_UNDEFINED', current, 'HOLD')
    for key, name in [('TEXTSTYLE', textstyle), ('DIMSTYLE', dimstyle), ('LINETYPE', celtype)]:
        if (key, name) not in tables:
            flag('CURRENT_' + key + '_UNDEFINED', name, 'HOLD')
    ltscale = _number(doc.header.get('$LTSCALE', 1))
    if ltscale <= 0:
        flag('INVALID_LTSCALE', severity='HOLD')

    def add(e, layout, chain=(), inherited='0', visible=True, plotted=True):
        counts['observed'] += 1
        _require(counts['observed'] <= _MAX_COUNT, 'ENTITY_BUDGET')
        typ, d = e.dxftype(), e.dxf
        if not chain:
            types[typ] += 1
        layer = _label(d.get('layer', '0')) if d.is_supported('layer') else '0'
        layer = inherited if layer == '0' else layer
        used[layer] += 1
        if layer not in layers:
            flag('UNDEFINED_LAYER', layer, 'HOLD')
        meta = layers.get(layer, {})
        flags = meta.get('flags', [])
        hidden = bool(d.get('invisible', 0)) if d.is_supported('invisible') else False
        if typ == 'ATTRIB' and d.flags & 1:
            hidden = True
        if hidden:
            flag('INVISIBLE_ENTITY', layer, 'HOLD')
        visible = visible and not hidden and not ('OFF' in flags or 'FROZEN' in flags)
        plotted = plotted and visible and 'NO_PLOT' not in flags
        lt = _label(d.get('linetype', 'BYLAYER')) if d.is_supported('linetype') else 'BYLAYER'
        lt = meta.get('linetype', '?') if lt == 'BYLAYER' else lt
        lines[lt] += 1
        if lt == 'BYBLOCK':
            flag('BYBLOCK_LINETYPE', layer)
        elif ('LINETYPE', lt) not in tables:
            flag('UNDEFINED_LINETYPE', layer, 'HOLD')
        if typ in _TEXT:
            style = _label(d.style)
            styles[style] += 1
            if ('TEXTSTYLE', style) not in tables:
                flag('UNDEFINED_TEXTSTYLE', layer, 'HOLD')
            h = _number(d.char_height if typ == 'MTEXT' else d.height)
            if h <= 0:
                flag('BAD_TEXT_HEIGHT', layer, 'HOLD')
            elif not height_range:
                height_range[:] = [h, h]
            else:
                height_range[:] = min(height_range[0], h), max(height_range[1], h)
        if typ in _DIMS:
            name = _label(d.dimstyle)
            dims[name] += 1
            if ('DIMSTYLE', name) not in tables:
                flag('UNDEFINED_DIMSTYLE', layer, 'HOLD')
            elif tables['DIMSTYLE', name].get('dimdec') is None:
                flag('DIM_PRECISION_NOT_EXPLICIT', layer)
            if e.has_xdata('ACAD'):
                overrides = e.override().dimstyle_attribs
                if set(overrides) != {'dimpost'} or '<>' not in overrides['dimpost']:
                    flag('DIM_XDATA_REVIEW', layer)
                counts['dim_xdata'] += 1
            if d.text and '<>' not in d.text:
                flag('DIMENSION_TEXT_OVERRIDE', layer, 'CHECK')
            if not d.geometry or d.geometry not in doc.blocks:
                flag('DIMENSION_GRAPHICS_MISSING', layer, 'HOLD')
        signatures[layout, layer, typ, _signature(e, visible)] += 1
        if typ == 'INSERT':
            block, name = e.block(), _label(d.name)
            if block is None or block.block.is_xref or block.block.is_xref_overlay:
                flag('EXTERNAL_OR_MISSING_BLOCK', layer, 'HOLD')
                return
            if name in chain or len(chain) >= _MAX_DEPTH or e.mcount > 1:
                flag('UNRESOLVED_BLOCK', layer, 'HOLD')
                return
            for entity in e.virtual_entities(skipped_entity_callback=lambda *_: flag('BLOCK_PARTIAL', layer)):
                if entity.dxftype() != 'ATTDEF':
                    add(entity, layout, chain + (name,), layer, visible, plotted)
            for entity in e.attribs:
                add(entity, layout, chain + (name,), layer, visible, plotted)
            return
        if typ in _DIMS:
            # Do not traverse anonymous dimension blocks. Points approximate their reach.
            points = [d.get(k) for k in ('defpoint', 'defpoint2', 'defpoint3', 'defpoint4',
                                         'defpoint5', 'text_midpoint') if d.is_supported(k) and d.hasattr(k)]
        elif typ in _SIMPLE:
            if typ in _TEXT and not (e.text if typ == 'MTEXT' else d.text):
                return
            try:
                bounds = bbox.extents([e], fast=True)
                points = [bounds.extmin, bounds.extmax] if bounds.has_data else []
            except Exception:
                points = []
        else:
            flag('UNRESOLVED_' + _label(typ), layer)
            return
        if not points:
            flag('BOUNDS_UNKNOWN', layer)
            return
        for point in points:
            if visible:
                _union(extents[layout]['visible'], point)
            if plotted:
                _union(extents[layout]['plottable'], point)

    for layout in doc.layouts:
        name = _label(layout.name)
        _require(name not in extents, 'AMBIGUOUS_LAYOUT')
        extents[name] = dict(visible=[], plottable=[])
        for entity in layout:
            add(entity, name)
    for name, meta in layers.items():
        for f in meta['flags']:
            if used[name] or name == current:
                severity = 'CHECK' if f == 'NEW_VIEWPORT_FROZEN' else 'HOLD'
                flag('LAYER_' + f, name, severity)
    summary = dict(unit=unit, insunits=doc.units, mm_per_unit=factor, ltscale=ltscale,
                   current_layer=current, current_linetype=celtype, current_textstyle=textstyle,
                   current_dimstyle=dimstyle, default_text_height=text_height,
                   text_height_native=height_range, layers=len(layers), entities=sum(types.values()),
                   observed=counts['observed'], texts=sum(styles.values()), dimensions=sum(dims.values()),
                   dimension_xdata=counts['dim_xdata'], layouts=len(extents),
                   plottable_layouts=sum(bool(v['plottable']) for v in extents.values()),
                   types=dict(types.most_common(limit)))
    inventory = {}
    for kind, usage in [('LAYER', used), ('LINETYPE', lines), ('TEXTSTYLE', styles), ('DIMSTYLE', dims)]:
        names = [k for t, k in tables if t == kind]
        names.sort(key=lambda n: (not usage[n], -usage[n], n))
        inventory[kind] = dict(total=len(names), items=[
            dict(name=k, count=usage[k], **tables[kind, k]) for k in names[:limit]])
    unsafe = {k: meta['flags'] for k, meta in layers.items() if meta['flags']}
    summary['unsafe_layers'] = len(unsafe)
    details = dict(sha256=_sha(raw), summary=summary, inventory=inventory,
                   unsafe_layers=dict(list(unsafe.items())[:limit]),
                   bounds_native_estimate=dict(list(extents.items())[:limit]))
    return details, risks, signatures, tables


def _delta(old, new, limit):
    before, _, a, ta = old
    after, risks, b, tb = new
    removed, added = a - b, b - a
    changing = Counter()
    for sign, rows in (('removed_or_edited', removed), ('added_or_edited', added)):
        for (layout, layer, kind, _), n in rows.items():
            changing[sign, layout, layer, kind] += n
    settings = [k for k in ('insunits', 'current_layer', 'ltscale', 'current_linetype',
                            'current_textstyle', 'current_dimstyle', 'default_text_height')
                if before['summary'][k] != after['summary'][k]]
    diff = sorted(k for k in ta.keys() | tb.keys() if ta.get(k) != tb.get(k))
    if 'insunits' in settings:
        risks['HOLD', 'UNIT_CHANGED', ''] += 1
    if removed:
        risks['CHECK', 'REMOVED_OR_EDITED', ''] += sum(removed.values())
    if diff or settings:
        risks['CHECK', 'SETTINGS_CHANGED', ''] += len(diff) + len(settings)
    return dict(sha256_before=before['sha256'], bytes_changed=before['sha256'] != after['sha256'],
                removed_or_edited=sum(removed.values()), added_or_edited=sum(added.values()),
                unchanged=sum((a & b).values()), changed_groups=len(changing),
                changes=[dict(change=s, layout=l, layer=k, kind=t, count=n)
                         for (s, l, k, t), n in changing.most_common(limit)],
                settings=settings, changed_definitions=len(diff),
                definitions=[dict(table=t, name=k) for t, k in diff[:limit]])


def observe(path, *, phase='preflight', baseline=None, limit=20):
    """Inspect saved DXF content. Never issue a CAD command, certify a design, or modify inputs."""
    result = dict(status='HOLD', approved=False, phase=phase if phase in _PHASES else None,
                  sha256=None, summary={}, risks=[], delta=None)
    try:
        _require(phase in _PHASES, 'INVALID_PHASE')
        _require(type(limit) is int and 1 <= limit <= 100, 'INVALID_LIMIT')
        scanned = _scan(path, limit)
        data, risks, _, _ = scanned
        if baseline is not None:
            prior = _scan(baseline, limit)
            result['delta'] = _delta(prior, scanned, limit)
            _require(_sha(_read(baseline)) == prior[0]['sha256'], 'BASELINE_CHANGED')
        _require(_sha(_read(path)) == data['sha256'], 'INPUT_CHANGED')
        if not data['summary']['entities']:
            risks['CHECK' if phase == 'preflight' else 'HOLD', 'EMPTY_DRAWING', ''] += 1
        elif not data['summary']['plottable_layouts']:
            risks['HOLD', 'NO_CONFIRMED_PLOTTABLE_BOUNDS', ''] += 1
        if phase == 'final' and baseline is None:
            risks['UNKNOWN', 'NO_BASELINE', ''] += 1
        counts = Counter()
        for (level, _, _), n in risks.items():
            counts[level] += n
        rows = sorted(risks, key=lambda k: (('HOLD', 'UNKNOWN', 'CHECK').index(k[0]), -risks[k], k))
        result.update(data, status='HOLD' if counts['HOLD'] else 'REVIEW',
                      risk_counts=dict(counts), risk_groups=len(rows),
                      risks=[dict(level=l, code=c, layer=k, count=risks[l, c, k])
                             for l, c, k in rows[:limit]])
        json.dumps(result, allow_nan=False)
        return result
    except Exception as exc:
        code = str(exc) if isinstance(exc, _Stop) else 'DXF_UNREADABLE_OR_UNSUPPORTED'
        return dict(status='HOLD', approved=False, phase=result['phase'], sha256=None, summary={},
                    risks=[dict(level='HOLD', code=code, count=1)], delta=None,
                    risk_counts={'HOLD': 1}, risk_groups=1)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dxf', type=Path)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--phase', choices=_PHASES, default='preflight')
    p.add_argument('--limit', type=int, default=20)
    args = p.parse_args()
    observation = observe(args.dxf, phase=args.phase, baseline=args.baseline, limit=args.limit)
    print(json.dumps(observation, ensure_ascii=True, allow_nan=False))
    raise SystemExit(2 if observation['status'] == 'HOLD' else 0)
