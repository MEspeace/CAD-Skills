"""Trace review-only wall loops from visible DXF hatch boundaries.
An associative hatch is a clue, not a replacement for a current wall schedule.
"""
import numpy as np
import ezdxf
from collections import Counter,defaultdict
import shapely as sh
from sheet_relations import physical,visible,need

def loop(points):
    vals=[tuple(x) for x in np.round(points,5)]
    while len(vals)>1 and vals[0]==vals[-1]:vals.pop()
    # Keep the exact path as evidence, including repeated coincident corners.
    smallest=min(vals)
    return min(tuple(v[i:]+v[:i]) for v in (vals,vals[::-1]) for i,p in enumerate(v) if p==smallest)

def hints(doc):
    factor=physical(doc)
    m=doc.modelspace();layers=defaultdict(Counter)
    for e in m.query('LWPOLYLINE'):
        if not (e.closed and visible(doc,e)) or e.has_arc or e.has_width or abs(e.dxf.elevation)>1e-8:continue
        if not e.dxf.extrusion.isclose((0,0,1)) or len(e)<3:continue
        layers[e.dxf.layer][loop(np.array(e.get_points('xy'))*factor)]+=1
    result=[]
    for e in m.query('HATCH'):
        if not visible(doc,e) or not e.dxf.extrusion.isclose((0,0,1)) or abs(e.dxf.elevation.z)>1.e-8:continue
        # Restrict to a specific drafting convention. No arbitrary labels,
        # disconnected hatching, solid fills or arc edges treated as outlines.
        name=e.dxf.layer.upper()
        if not name.endswith('-PATT') or 'WALL' not in name:continue
        target=e.dxf.layer[:-5]
        if target not in layers:continue
        rings={}
        for p in e.paths:
            vertices=getattr(p,'vertices',None)
            if not vertices or not p.is_closed or len(vertices)<3 or any(abs(v[2])>1e-10 for v in vertices):continue
            points=np.array(vertices)[:,:2]*factor
            if not sh.Polygon(points).is_valid:continue
            rings[loop(points)]=points
        known=layers[target]
        support=sum(key in known for key in rings)
        if support<3 or support<.45*len(rings):continue
        for k,q in rings.items():
            if k not in known:
                result.append(dict(source_handle=e.dxf.handle,target=target,matched=support,
                    loops=len(rings),points_mm=q.tolist(),associative=bool(e.dxf.associative)))
    return result

def overlay(doc,proposals,dest):
    need(not dest.exists(),'OUTPUT_EXISTS')
    result=ezdxf.new('R2018',units=doc.units)
    f=physical(doc);layer='CHECK-WALL-ONLY'
    result.layers.add(layer,color=6)
    for r in proposals:
        result.modelspace().add_lwpolyline(np.array(r['points_mm'])/f,close=True,dxfattribs={'layer':layer})
    result.saveas(dest)
    opened=ezdxf.readfile(dest)
    actual=Counter(loop(np.array(e.get_points('xy'))*f) for e in opened.modelspace() if e.closed)
    need(opened.units==doc.units and actual==Counter(loop(r['points_mm']) for r in proposals),'WALL_OVERLAY_DRIFT')
