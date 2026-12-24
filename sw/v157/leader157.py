"""Verify diameter annotation strokes independently in the saved SolidWorks DXF."""
from itertools import combinations
import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union


def conflicts(row, doc):
    scale = 25.4 if row['unit'] == 'in' else 1.
    groups = []
    flags = []
    for e in doc.modelspace().query('DIMENSION'):
        if e.dxf.dimtype & 15 != 3:
            continue
        segments = [LineString(np.array([x.dxf.start, x.dxf.end])[:, :2] * scale)
                    for x in e.virtual_entities() if x.dxftype() == 'LINE']
        if not segments:
            flags.append('LEADER_STROKE_MISSING')
        groups.append(unary_union(segments))
    if len(groups) != len(row['views'][0]['dimensions']):
        flags.append('LEADER_COUNT')
    arrows = np.array(row['views'][4]['section']['arrows']).reshape(-1, 2, 3)[:, :, :2] * 1000
    for a, b in combinations(groups, 2):
        if a.distance(b) < .2:
            flags.append('CROSSING_LEADERS')
    for a in groups:
        if any(a.distance(LineString(b)) < .2 for b in arrows):
            flags.append('LEADER_CUT_ARROW')
    return flags
