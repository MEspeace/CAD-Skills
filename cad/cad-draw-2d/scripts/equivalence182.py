"""Opt-in SOLIDWORKS view interpretation. Every original geometry row remains addressable."""
from collections import Counter,defaultdict
from copy import deepcopy
from pathlib import Path
import numpy as np
import ezdxf
import shapely as sh
from geom190model import digest,intervals,require
from geom190 import UNITS,Support,strokes,mapping,row,_bbox
from equivalence182lines import references,line_proof,circle_proof,validate_tangent_layer,tangent_normals
from equivalence182curves import proofs


def bound_mode(view,index,witness):
    if not witness:
        return None
    record=witness['views'][index]
    t=np.array(record['transform'])
    require(np.max(abs(t[:9].reshape(3,3).T-view['frame']))<1.e-8 and
            np.max(abs(t[9:11]*1000-view['origin_mm']))<1.e-5 and
            abs(t[12]-view['scale'])<1.e-9,'SW_BINDING_TRANSFORM')
    require(record['show_hidden']==bool(view.get('hidden_layer')) and
            record['display_mode']==(1 if record['show_hidden'] else 2),'SW_VISIBILITY_MISMATCH')
    require(isinstance(witness.get('sha256'),str) and len(witness['sha256'])==64,'SW_DRAWING_BINDING')
    return record


def _set(item,category,proof,accepted):
    evidence=item['evidence']
    evidence['equivalence']=dict(category=category,raw_status=item['status'],raw_reason=item['reason'],
                                 accepted=accepted,proof=proof)
    if accepted:
        item.update(status='OK',reason=category)


def _changes(path,sha,doc,view,rows,mode,tol):
    factor=UNITS[doc.units]
    frame,o,s=mapping(view,factor)
    axes=tuple(frame.flat)
    tangent=bool(mode and mode.get('tangent_mode')==2)
    ref=references(path,sha,axes)
    seen={}
    for j,layer in enumerate((view['layer'],view.get('hidden_layer'))):
        items,issues=strokes(doc,layer,factor,o,s)
        seen[j]=dict(items)
    edits=proofs(path,sha,doc,view,mode,tol,{q['evidence']['handle'] for q in rows
                                        if q['reason']=='EXTRA_VISIBLE' and q['evidence'].get('handle')})
    native_curves={h:(ev,g) for h,(ev,g) in edits.items() if ev['primitive']=='LWPOLYLINE'}
    source=intervals(path,sha,axes)[0]
    native_support=Support([(h,native_curves[h][1] if h in native_curves else line)
                            for h,line in seen[0].items()],tol)
    all_support=Support([(h,edits[h][1] if h in edits else line) for h,line in seen[0].items()],tol)
    for r in rows:
        ev=r['evidence']
        reason=r['reason']
        h=ev.get('handle')
        if reason=='MISSING_VISIBLE' and r['kind']=='visible_interval':
            i=int(r['id'].rsplit('.V',1)[1])-1
            require(0<=i<len(source) and source[i][0]==ev['source'] and source[i][1]==ev['interval'],'OCC_OWNER_DRIFT')
            line=sh.LineString(source[i][2])
            gap,keys=native_support.trace(line)
            correct=sorted(set(keys)&native_curves.keys())
            if gap.length<=tol and correct:
                _set(r,'NATIVE_TESSELLATION',dict(curves=correct,source=ev['source'],
                      residual_mm=gap.length,scope='NATIVE_POLYLINE_VERTICES_ONLY'),True)
                continue
            gap,keys=all_support.trace(line)
            candidates=sorted(set(keys)&edits.keys())
            if gap.length<=tol and candidates:
                _set(r,'ARC_APPROXIMATION',dict(curves=candidates,source=ev['source'],
                      corrected_residual_mm=gap.length),False)
            else:
                _set(r,'VISIBLE_INTERVAL_UNSUPPORTED',dict(source=ev['source']),False)
            continue
        if not h or reason not in ('EXTRA_VISIBLE','EXTRA_HIDDEN','DUPLICATE'):
            _set(r,'NO_EQUIVALENCE_RULE',{},False)
            continue
        j=int(r['kind']=='hidden_entity')
        curve=doc.entitydb[h]
        kind=curve.dxftype()
        if h in edits:
            record=edits[h][0]
            exact=kind=='LWPOLYLINE'
            _set(r,'NATIVE_TESSELLATION' if exact else 'ARC_APPROXIMATION',record,exact)
            continue
        proof=None
        if kind=='LINE' and h in seen[j]:
            proof=line_proof(h,seen[j],ref[j],tangent,tol)
        elif kind=='CIRCLE' and h in seen[j]:
            proof=circle_proof(h,seen[j],ref[j],tol)
        if proof:
            transition=bool(proof.get('tangent_edges'))
            is_overlap=len(proof['coincident'])>1
            if transition:
                normals=tangent_normals(path,sha,proof['tangent_edges'])
                if normals is None:
                    _set(r,'UNVERIFIED_TANGENCY',proof,False)
                    continue
                proof['normals']=normals
            if transition or (is_overlap and reason=='DUPLICATE'):
                category=('G1_COINCIDENT' if is_overlap else 'G1_VISIBLE_POLICY') if transition else 'DISTINCT_BODY_OVERLAP'
                proof.update(hidden=bool(j),tangent_mode=mode['tangent_mode'] if mode else None)
                _set(r,category,proof,True)
                continue
        if kind=='LINE' and reason=='EXTRA_VISIBLE' and h in seen[0]:
            from equivalence182sweep import sweep_proof
            other=sweep_proof(path,sha,frame,view,mode,seen[0][h],ref[1],tol)
            if other:
                _set(r,'CLEAR_VIEW_SWEEP',other,True)
                continue
        _set(r,'UNPROVEN_'+reason,dict(kind=kind,hidden=bool(j)),False)
    return edits


def _required_tangencies(path,sha,doc,view,mode,tol):
    """Independently traverse required regular transitions, including views with zero raw findings."""
    if not mode or mode.get('tangent_mode')!=2:
        return 0,[]
    factor=UNITS[doc.units]
    frame,o,s=mapping(view,factor)
    ref=references(path,sha,tuple(frame.flat))
    active=[]
    problems=[]
    checked=0
    for j,layer in enumerate((view['layer'],view.get('hidden_layer'))):
        if not layer:
            continue
        observed,_=strokes(doc,layer,factor,o,s)
        active.extend(observed)
        coverage=Support(active,min(tol,.0005))
        for owner,token,line,kind in ref[j]:
            if kind!='G1':
                continue
            checked+=1
            gap,hits=coverage.trace(line)
            if gap.length>tol:
                ev=dict(view=view['id'],source=owner,interval=token,hidden=bool(j),handles=hits,
                        tangent_mode=2,length_mm=line.length,residual_mm=gap.length,
                        bbox_native=_bbox(gap.bounds,o,s,factor))
                problems.append(row(view['id']+'.REQUIRED_G1.'+str(checked),'tangent_interval',ev,
                                    'MISSING_HIDDEN_G1' if j else 'MISSING_VISIBLE_G1'))
    return checked,problems


def _process(step,dxf,views,report,tol_mm,witness):
    path=str(Path(step).resolve(strict=True));sha=digest(path)
    require(report.get('source')==sha and report.get('dxf')==digest(dxf),'STALE_GEOMETRY')
    require(not report.get('equivalence'),'ALREADY_CLASSIFIED')
    out=deepcopy(report)
    doc=ezdxf.readfile(dxf)
    if witness:
        require(len(views)==len(witness['views']),'SW_VIEW_COUNT')
    edits={}
    required=0
    supplemental=[]
    for i,view in enumerate(views):
        mode=bound_mode(view,i,witness)
        count,missing=_required_tangencies(path,sha,doc,view,mode,tol_mm)
        required+=count
        supplemental.extend(missing)
        flagged=[r for r in out['rows'] if r['status']!='OK' and r['evidence'].get('view')==view['id']]
        if flagged:
            for h,(ev,line) in _changes(path,sha,doc,view,flagged,mode,tol_mm).items():
                require(h not in edits,'CROSS_VIEW_EDIT')
                edits[h]=(ev,line,view)
    categories=Counter();raw=[];kept=[]
    for r in out['rows']:
        if r['status']!='OK' and 'equivalence' not in r['evidence']:
            _set(r,'NO_EQUIVALENCE_RULE',{},False)
        c=r['evidence'].get('equivalence')
        if c:
            categories[c['category']]+=1;raw.append(r['id'])
            if not c['accepted']:kept.append(r['id'])
    out['equivalence']=dict(categories=dict(categories),raw_ids=raw,remaining_ids=kept,raw=len(raw),
        accepted=len(raw)-len(kept),remaining=len(kept),curve_candidates=sorted(edits),
        source_drawing_sha256=witness.get('sha256') if witness else None,
        tangent_expected=required,tangent_missing=len(supplemental),
        supplemental_ids=[r['id'] for r in supplemental],
        scope='NATIVE_VIEW_SEMANTICS_ONLY',approved=False)
    out['rows'].extend(supplemental)
    for q in [out]+out['views']:
        states=Counter(r['status'] for r in out['rows'] if q is out or r['evidence'].get('view')==q['id'])
        container=q['counts'] if q is out else q
        for state in ('OK','FLAG','UNKNOWN'):
            container.pop(state,None)
        container.update(states)
        q['status']='REVIEW' if states['OK'] and not states['FLAG'] and not states['UNKNOWN'] else 'HOLD'
    require(sha==digest(path) and report['dxf']==digest(dxf),'SOURCE_CHANGED')
    return out,edits


def reconcile(step,dxf,views,report,*,tol_mm=.025,witness=None):
    """Return a new report. Input is raw geom190.review output. No drawing is edited."""
    return _process(step,dxf,views,report,tol_mm,witness)[0]


def normalize_curves(step,dxf,views,witness,out,*,origin_dxf=None,tol_mm=.025):
    """Only materialize verified projected ellipses onto a new DXF file."""
    from equivalence182copy import normalized
    try:
        return normalized(step,dxf,views,witness,out,origin_dxf=origin_dxf,tol_mm=tol_mm)
    except Exception as err:
        return dict(status='HOLD',approved=False,reason=str(err)[:140] or type(err).__name__)
