"""Compare against the pre-generation baseline, not the new backend plan."""
import ezdxf
import numpy as np
import shapely as sh
from native14 import read
from pathlib import Path
from display import native_dimensions

def sheet_entities(f,issues):
    doc=ezdxf.readfile(f);items={}
    if doc.units!=4:issues.append('UNITS')
    for e in doc.modelspace():
        if not e.has_xdata('CAD2D'):
            if e.dxftype() not in ('TOLERANCE','ACAD_TABLE'):issues.append('EXTRA:'+e.dxftype())
            continue
        name=e.get_xdata('CAD2D')[0].value
        if name in items:issues.append('DUPLICATE:'+name)
        items[name]=e
    return items

def geometry(e):
    k=e.dxftype();d=e.dxf
    if k=='LWPOLYLINE':return [e.get_points('xyb'),int(e.closed)]
    if k=='LINE':return [[d.start,d.end]]
    if k=='SOLID':return [list(e.vertices())]
    if k=='CIRCLE':return [d.center,d.radius]
    if k=='TEXT':return [d.insert,d.height,d.rotation]
    if k=='DIMENSION':return [d.defpoint2,d.defpoint3,d.angle]
    if k=='HATCH':
        return [d.hatch_style]+[p.vertices for p in e.paths]+[[a.angle,*a.offset] for a in e.pattern.lines]
    raise ValueError(k)

def audit(baseline,expected,native):
    native=Path(native);rows=read(native/'measured.json')
    group=lambda k:[r for r in rows if r['kind']==k]
    p=expected['native'];s=p['scale'];errors=[];manual=[]
    src=sheet_entities(baseline,errors);dst=sheet_entities(native/'readback.dxf',errors)
    for name in sorted(set(src)^set(dst)):errors.append('MISSING_OR_EXTRA:'+name)
    for name in src.keys()&dst.keys():
        a,b=src[name],dst[name]
        if a.dxftype()!=b.dxftype() or a.dxf.layer!=b.dxf.layer:
            errors.append('TYPE_LAYER:'+name);continue
        if a.dxftype()=='TEXT' and a.dxf.text!=b.dxf.text:errors.append('TEXT:'+name)
        if a.dxftype()=='DIMENSION' and b.dxf.text not in ('','<>'):errors.append('OVERRIDE:'+name)
        try:
            u,v=geometry(a),geometry(b)
            if len(u)!=len(v) or not all(np.shape(i)==np.shape(j) and np.allclose(i,j,atol=.0001,rtol=0) for i,j in zip(u,v)):
                errors.append('GEOMETRY:'+name)
        except (ValueError,TypeError,AttributeError):errors.append('UNREADABLE:'+name)
    frames=group('FCF');tables=group('TABLE');dims=group('DIM')
    if len(p['frames'])!=len(frames):errors.append('FRAME_COUNT')
    # Position matching first prevents swapped frames with the same set of strings from passing.
    remaining=frames.copy()
    for j,f in enumerate(p['frames']):
        if not remaining:break
        def metric(row):
            box=row['box']
            return float(np.linalg.norm(np.array(f['at'])-[box[2 if f.get('right') else 0],(box[1]+box[3])*.5]))
        g=min(remaining,key=metric);remaining.remove(g)
        if metric(g)>.01:errors.append('FRAME_LOCATION:'+str(j))
        if f['text']!=g['text']:errors.append('FRAME_FIELDS:'+str(j))
    if len(tables)!=int(bool(p['rows'])):errors.append('TABLE_COUNT')
    if tables and p['rows']:
        cmp=[a+['']*(len(p['widths'])-len(a)) for a in p['rows']]
        r=tables[0]
        if len(cmp)!=len(r['rows']):errors.append('BOM_LENGTH')
        for j,(a,b) in enumerate(zip(cmp,r['rows'])):
            if a!=b:errors.append('BOM_ROW:'+str(j))
        # The renderer and the plan can share an omission. Recheck actual cells against source.
        source=expected.get('bom_source')
        if source is not None:
            actual=r['rows']
            header=actual[1] if len(actual)>1 else []
            if len(actual)!=len(source)+2:errors.append('BOM_SOURCE_COUNT')
            for j,(raw,cells) in enumerate(zip(source,actual[2:])):
                by_name=dict(zip(header,cells))
                for field,label in [('item','NO' if 'LV' in header else 'ITEM'),('part','PART'),
                                    ('configuration','CONFIG'),('level','LV'),('description','DESCRIPTION'),('qty','QTY')]:
                    if field in raw and by_name.get(label)!=str(raw[field]):
                        errors.append('BOM_SOURCE:'+str(raw['item'])+':'+field)
        box=np.array(r['box'])/s
        if not np.allclose(box,[410-sum(p['widths']),246-9*len(cmp),410,246],atol=.01):errors.append('TABLE_FIT')
    errors.extend(native_dimensions(expected,src,dst,dims))
    # Actual DWG extents in plotted mm. Crossings of extension lines are advisory.
    boxes=[]
    for r in rows:
        for b in r.get('boxes',[r['box']]):
            box=sh.box(*(np.array(b)/s))
            if not sh.box(25,5,415,292).covers(box):errors.append('OUTSIDE:'+r['id'])
            for prev,obj in boxes:
                if box.intersection(prev).area>1.e-5:errors.append('COLLISION:'+obj['id']+'-'+r['id'])
            boxes.append((box,r))
    curves=[np.array(e.get_points('xy'))/s for k,e in dst.items() if k.startswith('view') and e.dxftype()=='LWPOLYLINE']
    if not curves:errors.append('NO_VIEW')
    ink=sh.MultiLineString(curves);sh.prepare(ink)
    for box,obj in boxes:
        if sh.intersects(ink,box):errors.append('ON_INK:'+obj['id'])
        if obj['kind']!='TEXT' and box.intersects(sh.box(247,5,415,45)):errors.append('TITLE:'+obj['id'])
    leaders=[];extension=[]
    for name,e in dst.items():
        if e.dxftype()=='DIMENSION':
            a=e.dxf
            for point in (a.defpoint2,a.defpoint3):
                q=np.array(point[:2] if isinstance(point,tuple) else list(point)[:2])/s
                r=q.copy();axis=1 if abs(a.angle)<.001 else 0
                r[axis]=a.defpoint[axis]/s
                extension.append(sh.LineString([q,r]))
        if not name.startswith('lead.') or e.dxftype()!='LINE':continue
        a,b=np.array([e.dxf.start,e.dxf.end])[:,:2]/s
        line=sh.LineString([a,b]);tip=sh.Point(a)
        if ink.distance(tip)*s>.01:errors.append('TARGET:'+name)
        if sh.intersects(ink,line.difference(tip.buffer(.61))):errors.append('LEADER_BODY:'+name)
        if any(line.intersects(t) for t in leaders):errors.append('LEADER_CROSS:'+name)
        for box,r in boxes:
            if line.intersection(box).length>.01:errors.append('LEADER_LABEL:'+name)
        leaders.append(line)
    for e in extension:
        for box,r in boxes:
            if r['kind']!='DIM' and e.intersection(box).length>.01:errors.append('EXTENSION_LABEL:'+r['id'])
    crossings=sum(int(e.crosses(q)) for e in extension for q in leaders)
    if crossings:manual.append('LEADER_EXTENSION_CROSSINGS:'+str(crossings))
    return dict(status='HOLD' if errors else 'REVIEW',issues=sorted(set(errors)),manual=expected['review']+manual,
        objects=len(dst),frames=len(frames),dimensions=len(dims),rows=sum(max(0,len(t['rows'])-2) for t in tables),labels=len(boxes),
        hatches=sum(1 for name in dst if name.startswith('material.')),leaders=len(leaders),crossings=crossings)
