"""Recover from a second, trusted but damaged version of the same sheet.
The companion supplies pose or storey evidence only. All replacement curves
are regenerated from the independent 3D model.
"""
from pathlib import Path
import math
import numpy as np,shapely as sh,ezdxf
from native14 import digest
from intent_marks import need,Hold,dims,circles_and_cut
from intent_review import source_candidates,reconstruct,propose
from free_match import segment_bank,solve,sample,correspond,render
from unlinked import physical,inspected,log_op
from repair_views import lines

def visible_signature(doc):
    unit=physical(doc)
    def coord(p):return tuple(round(float(x)*unit,5) for x in list(p)[:2])
    def shown(e):
        layer=doc.layers.get(e.dxf.layer)
        return not (e.dxf.invisible or layer.is_off() or layer.is_frozen() or not layer.dxf.plot)
    marks=sorted((e.dxf.text.strip(),coord(e.dxf.insert),round(e.dxf.rotation,5)) for e in doc.modelspace().query('TEXT') if shown(e))
    labels=sorted((x['axis'],coord(x['a']/unit),coord(x['b']/unit),x['shown']) for x in dims(doc,unit))
    return (doc.units,marks,labels)
def find_related(doc,files,approval):
    key=visible_signature(doc);selected=[]
    need(files and approval,'TRUSTED_SHEET_SET_REQUIRED')
    for p in files:
        h=digest(p)
        need(h in approval,'UNTRUSTED_RELATED_SHEET')
        side=ezdxf.readfile(p)
        need(digest(p)==h,'SHEET_CHANGED')
        if visible_signature(side)==key:selected.append((side,h))
    need(len(selected)==1,'MISSING_OR_CONFLICTING_SAME_REVISION')
    return selected[0]

def stable_subdivision(g,h,parent,alt,rows,tol):
    # A single continuous curve may occupy the same locus as two arcs.
    # Only the version preserving an actual surviving whole entity may win.
    if len(h)!=len(g)+1 or not alt['used']<parent['used']:return None
    hits,used=correspond(g,sample([(None,x) for x in h]),tol*.1)
    if len(hits)!=len(g)-1:return None
    left=next(i for i in range(len(g)) if i not in hits)
    right=[h[j] for j in range(len(h)) if j not in used]
    if len(right)!=2 or left not in parent['hits']:return None
    j=parent['hits'][left]
    if j in alt['used']:return None
    e,curve=rows[j]
    if len(curve.coords)<3 or e.dxftype()!='LWPOLYLINE':return None
    if sh.hausdorff_distance(curve,g[left],densify=.2)>1.e-5:return None
    merged=sh.line_merge(sh.union_all(right,grid_size=1.e-6))
    if merged.geom_type!='LineString':return None
    if abs(merged.length-curve.length)>tol or abs(sum(x.length for x in right)-curve.length)>tol:return None
    error=float(sh.hausdorff_distance(curve,merged,densify=.15))
    if error>tol:return None
    return dict(handle=e.dxf.handle,vertices=len(curve.coords),length_mm=curve.length,
                split_pieces=2,alternative_deviation_mm=error)

def detail_from_peer(doc,other,models,base):
    vectors=segment_bank([v for _,_,vs in models for v in vs])
    layer,_,poses,pending=solve(other,vectors)
    need(not pending and len(poses)==3,'WEAK_RELATED_VIEW_ALIGNMENT')
    detail=[p for p in poses if p['info']['type']=='detail']
    need(len(detail)==1,'NO_SINGLE_RELATED_DETAIL')
    full=[p['info'] for p in poses if p['info']['type']=='full']
    for q in base['views']:
        matches=[p for p in full if p['source_sha256']==q['source'] and p['view']==q['view'] and
            math.dist(p['origin_mm'],q['origin_mm'])<q['tol']*.1 and abs((p['angle_deg']-q['angle_deg']+180)%360-180)<.001]
        need(len(matches)==1,'COMPANION_MODEL_OR_POSE_MISMATCH')
    p=detail[0];e=p['info']
    need(e['source_sha256'] in base['authorities'] and e['matched']>=6 and e['coverage']>.48,'INSUFFICIENT_DETAIL_SUPPORT')
    need(any(x['source_sha256']==e['source_sha256'] and x['view']==e['view'] for x in full),'INDEX_SOURCE_NOT_ON_SHEET')
    a=base['empty_detail'];rim=[*a['centre_mm'],a['radius_mm']]
    need(np.linalg.norm(np.subtract(e['circle_mm'],rim))<.00001,'DIFFERENT_CROP')
    need(not e['reflected'],'REFLECTED_DETAIL')
    # Symmetry is acceptable only if all competing poses have the same
    # full multiset, including curved geometry and clipped endpoints.
    from free_match import shape_layers,locate
    obs=sample(shape_layers(other)[0][layer])
    centre=complex(*rim[:2])
    ids=np.flatnonzero(abs(obs['mid']-centre)<rim[2]+.000001)
    alternatives=locate(vectors,obs,ids,(centre,rim[2]))
    checked=0
    for alt in alternatives:
        if alt['info']['score']<.85*e['score']:continue
        if len(p['used']&alt['used'])<len(p['used'])*.45:continue
        g,h=p['geoms'],alt['geoms']
        need(alt['info']['source_sha256']==e['source_sha256'],'COMPETING_DETAIL_MODEL')
        identical=len(g)==len(h) and len(correspond(g,sample([(None,x) for x in h]),e['tolerance_mm']*.1)[0])==len(g)
        if not identical:
            witness=stable_subdivision(g,h,p,alt,obs['rows'],e['tolerance_mm'])
            need(witness,'COMPETING_DETAIL_CONTENT')
            e['curve_witness']=witness
        checked+=1
    need(checked>=1,'NO_VERIFIED_DETAIL')
    e['verified_equivalent_poses']=checked
    # Re-render using only estimated pose and independently computed model.
    refs=[v for v in vectors if v['id']==e['source_sha256'] and v['view']==e['view']]
    need(len(refs)==1,'NONUNIQUE_DETAIL_SOURCE')
    angle=math.radians(e['angle_deg']);factor=e['scale']*complex(math.cos(angle),math.sin(angle))
    clip=sh.Point(*rim[:2]).buffer(rim[2],quad_segs=256)
    target=render(refs[0],factor,complex(*e['origin_mm']),False,clip)
    need(len(target)==e['expected'],'CROP_MISMATCH')
    base['detail_evidence']=e
    base['proposed'].extend(dict(view='detail',**log_op('add',g)) for g in target)
    return base

def floor_from_peer(doc,other,models,base):
    # No transfer of entities. Only use the independently visible
    # model-supported floor discriminator from another damaged sheet.
    regions,marks=circles_and_cut(other)
    peer_layer,obs,pairs,reason=source_candidates(other,models,regions,marks)
    need(len(pairs)==1 and pairs[0][1]==base['authorities'][0],'NO_UNIQUE_RELATED_STOREY')
    ref=pairs[0];ev=ref[10]
    need(ev['objects']>=3 and reason=='surviving parent geometry','NO_POSITIVE_FLOOR_WITNESS')
    for key in ['centre_mm','target_mm','radius_mm','zoom','cut_ends_mm','direction']:
        need(np.max(np.abs(np.subtract(marks[key],base['marks'][key])))<.00001,'RELATED_SYMBOLS_DIFFER')
    own,primary_marks=circles_and_cut(doc)
    layer,obs,choices,_=source_candidates(doc,models,own,primary_marks)
    identities=[x for x in choices if x[1]==ref[1] and x[3]['view']==ref[3]['view'] and x[4]['view']==ref[4]['view']]
    need(len(identities)==1,'STOREY_EVIDENCE_OUTSIDE_CANDIDATES')
    # A unique source is only a witness when real surviving features
    # distinguish it from every other candidate, not just a text label.
    witnesses=[]
    zone=sh.box(*own[0]['bounds'][0],*own[0]['bounds'][1]).buffer(.00001)
    peers=inspected(other,peer_layer,ref[3]['tol'])
    for alt in choices:
        if alt is identities[0]:continue
        mask=sh.union_all([sh.LineString(g) for g in alt[5]]).buffer(ref[3]['tol'])
        ink=sh.union_all([sh.LineString(g) for g in identities[0][5]]).buffer(ref[3]['tol']*.1)
        cited=[dict(handle=e.dxf.handle,points_mm=np.round(g.coords,6).tolist(),excludes=alt[3]['view'])
               for e,g in peers if zone.covers(g) and g.difference(mask).length>ref[3]['tol']*10 and ink.covers(g)]
        need(cited,'NO_DISTINCT_FLOOR_EVIDENCE')
        witnesses.extend(cited)
    need(witnesses,'MISSING_STOREY_WITNESS')
    base['storey_evidence']=dict(selected=ref[3]['view'],witnesses=witnesses)
    chosen=next(q for q in base['alternatives'] if q['view']==ref[3]['view'])
    base['proposed'].extend(chosen['withheld'])
    return base

def complete(doc,models,base,files,approval):
    other,h=find_related(doc,files,approval)
    if base['mode']=='storeys':
        floor_from_peer(doc,other,models,base)
    else:detail_from_peer(doc,other,models,base)
    base.update(related_sha256=h,pending=[])
    return base
