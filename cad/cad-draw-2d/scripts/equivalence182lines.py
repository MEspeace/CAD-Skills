"""Projected B-rep evidence for visible and concealed tangencies and coincident strokes."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import math
import numpy as np
import shapely as sh
import ezdxf

from geom190model import read_model,digest,_extract,require
from geom190 import Support,UNITS,mapping,strokes,overprints,row,_bbox

EPS=.00005  # model mm, for coincident linear carriers. Never supersedes a tighter job tolerance.


@lru_cache(maxsize=32)
def references(path,sha,axes):
    body,parents,_,faces,edges,*_=read_model(path,sha)
    frame=np.asarray(axes).reshape(3,3)
    extra=[[],[]]
    required=_extract(body,parents,frame,transitions=extra)
    out=[[],[]]
    for j in (0,1):
        for parent,token,xy in required[j]:
            if parent:
                out[j].append((parent,token,sh.LineString(xy),'REQUIRED'))
        for parent,token,xy,regular in extra[j]:
            if parent not in edges:
                continue
            adjacent=edges[parent]['faces']
            if len(set(adjacent))!=2:
                continue
            kind='G1'
            if regular:
                # A periodic split or arbitrary cylinder seam is not a tangent
                # witness. G-infinite is accepted only at an analytic extremum
                # and then as a silhouette, never as an extra transition.
                a,b=[faces[k] for k in adjacent]
                if {a['surface'],b['surface']}!={'Cylinder'}:
                    continue
                axis=np.array(a['axis'])
                if abs(axis@frame[2])>1.e-8:
                    continue
                v=np.cross(axis,frame[2])@frame[:2].T
                c=np.array(a['location_mm'])@frame[:2].T
                if np.max(abs(abs((xy-c)@v)-a['diameter_mm']/2))>1.e-7:
                    continue
                kind='CYLINDER_LIMIT'
            out[j].append((parent,token,sh.LineString(xy),kind))
    return out


def tangent_normals(path,sha,owners):
    """Check analytic plane/cylinder tangency independently of the HLR continuity bit."""
    _,_,_,faces,edges,*_=read_model(path,sha)
    tests=[]
    for owner in owners:
        e=edges[owner]
        if e['curve']!='Line' or len(e['vertices'])!=2 or len(set(e['faces']))!=2:
            return None
        patches=[faces[f] for f in e['faces']]
        if {f['surface'] for f in patches}!={'Plane','Cylinder'}:
            return None
        a,b=sorted(patches,key=lambda f:f['surface'])
        n=np.asarray(b['axis'])
        axis=np.asarray(a['axis'])
        wall=np.asarray(a['location_mm'])
        anchor=np.asarray(b['location_mm'])
        radius=a['diameter_mm']/2
        xyz=np.array([v[1] for v in e['vertices']])
        offset=xyz-wall
        radial=offset-(offset@axis)[:,None]*axis
        plane_error=np.max(abs((xyz-anchor)@n))
        radius_error=np.max(abs(np.linalg.norm(radial,axis=1)-radius))
        if radius<=1.e-6:
            return None
        normal_error=np.max(np.linalg.norm(np.cross(radial/radius,n),axis=1))
        if plane_error>1.e-6 or radius_error>1.e-6 or normal_error>1.e-6 or abs(n@axis)>1.e-8:
            return None
        tests.append(dict(owner=owner,faces=e['faces'],plane_mm=float(plane_error),
                          radius_mm=float(radius_error),normal_cross=float(normal_error)))
    return tests


def _carrier(line,point,direction,eps):
    xy=np.asarray(line.coords)-point
    if np.max(abs(xy@np.array([-direction[1],direction[0]])))>eps:
        return None
    t=xy@direction
    if t.max()-t.min()<eps:
        return None
    return float(t.min()),float(t.max())


def _allocation(expected,actual,lo,hi,eps):
    """Prove enough distinct witnesses on *every* interval, including partial overlaps."""
    cuts=sorted({lo,hi}|{x for a,b,_ in expected+actual for x in (a,b) if lo<x<hi})
    checks=[];owners=set();handles=set()
    for a,b in zip(cuts,cuts[1:]):
        if b-a<=1.e-7:
            continue
        sources={key for start,end,key in expected if start-eps<=a and end+eps>=b}
        lines={key for start,end,key in actual if start<=a+1.e-8 and end>=b-1.e-8}
        if not lines or len(lines)>len(sources):
            return None
        owners.update(sources);handles.update(lines)
        checks.append([round(a,7),round(b,7),len(lines),len(sources)])
    if not checks:
        return None
    return dict(witnesses=sorted(owners),coincident=sorted(handles),occupancy=checks)


def line_proof(h,curves,registry,tangent_allowed,tol):
    shape=curves[h]
    a,b=np.asarray(shape.coords)[[0,-1]]
    length=np.linalg.norm(b-a)
    if length<=1.e-7:
        return None
    u=(b-a)/length
    eps=min(EPS,tol/20)
    def collect(candidates):
        rows=[]
        for key,g in candidates:
            span=_carrier(g,a,u,eps)
            if span is not None and span[1]>.000001 and span[0]<length-.000001:
                rows.append((*span,key))
        return rows
    actual=collect(curves.items())
    # Distinct true G1 joins may project to one line from opposite sides
    # of a slot. Other coincident silhouettes must belong to different
    # solids. Multiple trims on the same body count once per station.
    candidates=[]
    for src,token,g,kind in registry:
        if kind=='G1' and not tangent_allowed:
            continue
        key=src if kind=='G1' else src.split('.')[0]
        candidates.append((key,g))
    expected=collect(candidates)
    proof=_allocation(expected,actual,0.,float(length),eps)
    if proof is None:
        return None
    proof.update(line_tolerance_mm=eps,tangent_edges=[x for x in proof['witnesses'] if '.E' in x])
    return proof


def circle_proof(h,curves,registry,tol):
    """Full circles require all-angle source support from distinct bodies."""
    eps=min(.0008,tol/12)
    target=curves[h]
    box=np.array(target.bounds).reshape(2,2)
    centre=box.mean(0)
    r=(box[1,0]-box[0,0])/2
    if r<=eps or abs((box[1,1]-box[0,1])/2-r)>eps:
        return None
    def spans(k,shape):
        p=np.array(shape.coords)-centre
        if np.max(abs(np.linalg.norm(p,axis=1)-r))>eps:
            return []
        t=np.unwrap(np.arctan2(p[:,1],p[:,0]))
        if np.any(np.diff(t)>.000001) and np.any(np.diff(t)<-.000001):
            return []
        lower=t.min()%math.tau
        upper=lower+np.ptp(t)
        return [(lower,min(upper,math.tau),k)]+([(0.,upper-math.tau,k)] if upper>math.tau else [])
    expected=[q for src,_,g,kind in registry if kind=='REQUIRED' for q in spans(src.split('.')[0],g)]
    actual=[q for key,g in curves.items() for q in spans(key,g)]
    proof=_allocation(expected,actual,0.,math.tau,eps/r)
    if proof:proof.update(radius_mm=float(r),angular_tolerance_rad=eps/r)
    return proof


def validate_tangent_layer(step,dxf,view,*,tol_mm=.025):
    """All visible, distinct G1 transitions except parts covered by mandatory outlines."""
    name=view['id'];prefix=name+'.TAN.'
    try:
        path=str(Path(step).resolve(strict=True));sha=digest(path)
        doc=ezdxf.readfile(dxf)
        unit=UNITS[doc.units]
        frame,o,s=mapping(view,unit)
        layer=view['tangent_layer']
        require(layer and layer not in (view['layer'],view.get('hidden_layer')),'LAYER')
        registry=references(path,sha,tuple(frame.flat))[0]
        required=Support([(src,q) for src,_,q,k in registry if k!='G1'],min(.003,tol_mm/4))
        actual,errors=strokes(doc,layer,unit,o,s)
        out=[row(prefix+'X'+i['handle'],'tangent_entity',dict(view=name,**i),i['issue']) for i in errors]
        tangents=[]
        for src,idx,curve,k in registry:
            if k!='G1':continue
            gap,_=required.trace(curve)
            if gap.length>1.e-6:
                tangents.append((src+'#'+str(idx),gap))
        seen=Support(actual,tol_mm)
        expected=Support(tangents,tol_mm)
        overlap=overprints(actual)
        for i,(ref,q) in enumerate(tangents):
            gap,hits=seen.trace(q)
            missing=gap.length>tol_mm
            out.append(row(prefix+'R'+str(i+1),'tangent_interval',
                dict(view=name,source=ref,handles=hits,length_mm=q.length,residual_mm=gap.length,
                     bbox_native=_bbox((gap if missing else q).bounds,o,s,unit)),
                'MISSING_TANGENT' if missing else ''))
        for h,q in actual:
            gap,hits=expected.trace(q)
            issue='DUPLICATE_TANGENT' if h in overlap else 'EXTRA_TANGENT' if gap.length>tol_mm else ''
            out.append(row(prefix+'E'+h,'tangent_entity',
                dict(view=name,handle=h,witnesses=hits,length_mm=q.length,residual_mm=gap.length,
                     bbox_native=_bbox((gap if gap.length>tol_mm else q).bounds,o,s,unit)),
                issue))
        if not out:
            out.append(row(prefix+'EMPTY','tangent_view',dict(view=name,required=0,actual=0)))
        require(sha==digest(path),'STEP_CHANGED')
        return out
    except Exception as err:
        return [row(prefix+'ERROR','tangent_view',dict(view=name),str(err)[:120],'UNKNOWN')]
