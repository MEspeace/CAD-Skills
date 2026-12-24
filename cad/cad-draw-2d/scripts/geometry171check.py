"""STEP evidence for three aligned views of plates with Z-axis openings and turnings.

No drawing generator, job geometry, HLR or pre-save DXF is used here. Every
orthographic trace must be accounted for before checking the foreground using a
separate occluding mesh. Coincident visible/hidden edges are inked once.
"""
from pathlib import Path
from ezdxf.math import bulge_to_arc
import math
import re

import numpy as np
import shapely as sh
from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Cylinder,GeomAbs_Line,GeomAbs_Circle
from OCP.TopAbs import TopAbs_FACE,TopAbs_EDGE
from OCP.TopoDS import TopoDS
from audit156 import on
from native14 import digest
from oracle156 import _shapes
from oracle157 import _scene,_bounds,view

EPS=1.e-5                  # analytic trace acceptance, model mm
VIS=.01                   # independent visibility mesh acceptance, model mm
FRAMES=(np.eye(3),np.array([[1,0,0],[0,0,-1],[0,1,0]]),
        np.array([[0,0,-1],[0,1,0],[1,0,0]]))


def _need(ok,msg):
    if not ok:raise ValueError('GEO171_'+msg)


def _circle(center,r,start=0.,sweep=math.tau):
    _need(np.isfinite([*center,r,start,sweep]).all() and r>EPS and EPS<sweep<=math.tau+EPS,'ROUND')
    return np.array([center[0],center[1],r]),start%math.tau,min(sweep,math.tau)


def _supports(solids):
    """Project horizontal end wires, side-on cap spans and wall tangencies.

    Flat walls contribute a vertical trace only when edge-on. This avoids
    treating a smooth slot-to-end transition or a cylinder seam as a corner.
    """
    paths=[[],[],[]];rounds=[]
    def stroke(axis,u,z,v,w):
        if max(abs(u-v),abs(z-w))>EPS:
            paths[axis+1].append([(u,-z),(v,-w)] if not axis else [(-z,u),(-w,v)])
    for solid in solids:
        for raw in _shapes(solid,TopAbs_FACE):
            face=TopoDS.Face(raw);s=BRepAdaptor_Surface(face)
            lo,hi=_bounds(face)
            if s.GetType()==GeomAbs_Cylinder:
                cylinder=s.Cylinder()
                _need(abs(cylinder.Axis().Direction().Z())>1.-1.e-10,'OBLIQUE_AXIS')
                center=cylinder.Location().Coord()
                for i in (0,1):
                    for k in (-1,1):
                        u=center[i]+k*cylinder.Radius()
                        if lo[i]-EPS<=u<=hi[i]+EPS:stroke(i,u,lo[2],u,hi[2])
                continue
            _need(s.GetType()==GeomAbs_Plane,'UNSUPPORTED_FACE')
            normal=np.abs(s.Plane().Axis().Direction().Coord())
            i=int(np.argmax(normal))
            _need(hi[i]-lo[i]<EPS and normal[i]>1.-1.e-10,'OBLIQUE_FACE')
            if i<2:
                stroke(i,lo[i],lo[2],lo[i],hi[2])
                continue
            for axis in (0,1):stroke(axis,lo[axis],lo[2],hi[axis],lo[2])
            for edge in _shapes(face,TopAbs_EDGE):
                c=BRepAdaptor_Curve(TopoDS.Edge(edge));a,b=c.FirstParameter(),c.LastParameter()
                p,q=[np.array(c.Value(t).Coord()[:2]) for t in (a,b)]
                if c.GetType()==GeomAbs_Line:
                    paths[0].append([p,q]);continue
                _need(c.GetType()==GeomAbs_Circle,'UNSUPPORTED_EDGE')
                ring=c.Circle();n=ring.Axis().Direction().Z()
                _need(abs(n)>1.-1.e-10,'OBLIQUE_RING')
                center=np.array(ring.Location().Coord()[:2])
                dx,dy=(p if n>0 else q)-center
                rounds.append(_circle(center,ring.Radius(),math.atan2(dy,dx),b-a))
    return paths,rounds


def _read(doc,origins,factor):
    curves=[[],[]];strokes=[[[],[]] for _ in range(3)];counts=[[0,0] for _ in range(3)]
    for e in doc.modelspace():
        d=e.dxf;layer=d.layer.upper()
        if not re.match(r'V[0-9]',layer):continue
        _need(re.fullmatch('V0[123](-HID)?',layer),'UNEXPECTED_LAYER '+layer)
        i=int(layer[2])-1;h=int(layer.endswith('-HID'))
        _need(on(doc,e) and d.color==256 and d.linetype.upper()=='BYLAYER'
              and d.lineweight==-1 and abs(d.ltscale-1.)<EPS,'OVERRIDE '+layer)
        _need(not d.hasattr('extrusion') or d.extrusion.isclose((0,0,1)),'EXTRUSION')
        counts[i][h]+=1
        kind=e.dxftype()
        if kind=='LINE':
            _need(abs(d.start.z)+abs(d.end.z)<EPS,'NONPLANAR_LINE')
            points=np.array([d.start,d.end])[:,:2]
        elif kind=='LWPOLYLINE':
            _need(not e.has_width and abs(d.elevation)<EPS,'POLYLINE_STYLE')
            vertices=np.array(e.get_points('xyb'))
            _need(len(vertices)>=2 and np.isfinite(vertices).all(),'POLYLINE_VERTICES')
            if e.closed:vertices=np.vstack((vertices,vertices[0]))
            points=vertices[:,:2]
            if e.has_arc:
                _need(i==0,'ARC_VIEW')
                xy=points*factor-origins[i]
                for p,q,bulge in zip(xy[:-1],xy[1:],vertices[:-1,2],strict=True):
                    _need(np.linalg.norm(q-p)>1.e-8,'ZERO_OR_INVALID_SEGMENT')
                    if not bulge:
                        strokes[i][h].append([p,q]);continue
                    center,a,b,r=bulge_to_arc(p,q,bulge)
                    curves[h].append(_circle(center,r,a,(b-a)%math.tau))
                continue
        elif kind in ('CIRCLE','ARC'):
            _need(i==0 and abs(d.center.z)<EPS,'ROUND_VIEW')
            args=() if kind=='CIRCLE' else (math.radians(d.start_angle),math.radians((d.end_angle-d.start_angle)%360))
            curves[h].append(_circle(np.array(d.center)[:2]*factor-origins[0],d.radius*factor,*args))
            continue
        else:raise ValueError('GEO171_VIEW_ENTITY '+kind)
        points=points*factor-origins[i]
        _need(len(points)>=2 and np.isfinite(points).all() and
              np.all(np.linalg.norm(np.diff(points,axis=0),axis=1)>1.e-8),'ZERO_OR_INVALID_SEGMENT')
        strokes[i][h].append(points)
    return strokes,curves,counts


def _intervals(rows,r):
    spans=[]
    for start,sweep in rows:
        end=start+sweep
        spans.append((start*r,min(end,math.tau)*r))
        if end>math.tau:spans.append((0.,(end-math.tau)*r))
    return sh.union_all([sh.LineString([(x,0.),(y,0.)]) for x,y in spans if y-x>1.e-9])


def _difference(expected,got,label):
    missing=expected.difference(got.buffer(EPS)).length if not expected.is_empty else 0.
    extra=got.difference(expected.buffer(EPS)).length if not got.is_empty else 0.
    _need(missing<EPS and extra<EPS,f'{label} missing_mm={missing:.7g} extra_mm={extra:.7g}')
    return float(missing),float(extra)


def _rounds(expected,actual):
    """Compare complete angle support and multiplicity, including concealed arcs."""
    groups=[]
    for seen,items in enumerate((expected,actual)):
        for ring,a,b in items:
            matches=[idx for idx,(ref,_,_) in enumerate(groups) if np.max(abs(ring-ref))<EPS]
            if not matches:
                _need(not seen,'EXTRA_ROUND '+str(ring))
                groups.append((ring,[],[]));matches=[len(groups)-1]
            _need(len(matches)==1,'AMBIGUOUS_ROUND')
            groups[matches[0]][1+seen].append((a,b))
    for ring,spec,ink in groups:
        r=ring[2];actual=_intervals(ink,r)
        _need(abs(sum(t[1]*r for t in ink)-actual.length)<EPS,'DUPLICATE_ROUND')
        _difference(_intervals(spec,r),actual,'ROUND_OR_SWEEP '+str(ring))
    return len(groups)


def _tessellate(curve):
    (x,y,r),a,sweep=curve
    n=max(8,math.ceil(sweep/math.sqrt(8*(VIS/20)/r)))
    _need(n<=100000,'RADIUS_RANGE')
    u=np.linspace(a,a+sweep,n+1)
    return sh.LineString(np.c_[x+r*np.cos(u),y+r*np.sin(u)])


def _verify(step,doc,origins,factor):
    step=Path(step).resolve(strict=True)
    origins=np.asarray(origins,dtype=float)
    _need(origins.shape==(3,2) and np.isfinite(origins).all(),'ORIGINS')
    _need(not isinstance(factor,bool) and factor in (1.,25.4) and doc.units==(4 if factor==1 else 1),'UNITS')
    sha=digest(step);solids,_,pairs=_scene(str(step),sha)
    paths,rings=_supports(solids)
    strokes,curves,counts=_read(doc,origins,factor)
    families=_rounds(rings,curves[0]+curves[1])
    records=[]
    for j,(truth,(visible,hidden),frame) in enumerate(zip(paths,strokes,FRAMES)):
        label='V0'+str(j+1)
        lines=[sh.LineString(p) for p in visible+hidden]
        all_ink=sh.union_all(lines,grid_size=1.e-7)
        _need(abs(sum(q.length for q in lines)-all_ink.length)<EPS,'DUPLICATE '+label)
        source=sh.union_all([sh.LineString(p) for p in truth],grid_size=1.e-7)
        miss,extra=_difference(source,all_ink,label)
        # A nearly coincident copy can be covered in both directions yet
        # contribute a second full stroke. Keep multiplicity at model scale.
        _need(abs(all_ink.length-source.length)<EPS,'LENGTH_OR_OVERPRINT '+label)
        ink=lines[:len(visible)]
        if not j:ink.extend(_tessellate(c) for c in curves[0])
        result=view(step,frame,sh.union_all(ink),tol=VIS)
        records.append(dict(view=label,visible=counts[j][0],hidden=counts[j][1],missing_mm=miss,extra_mm=extra,
                            visible_missing_mm=result['missing_mm'],visible_extra_mm=result['extra_mm']))
    _need(sha==digest(step),'STEP_CHANGED')
    return dict(status='REVIEW',approved=False,step_sha256=sha,solids=len(solids),interference_tests=pairs,
                views=records,round_supports=families,rounds=len(curves[0]),hidden_rounds=len(curves[1]),
                trace_tolerance_mm=EPS,visibility_tolerance_mm=VIS)


def verify(step,doc,origins,factor):
    """Normalize model-space CAD units to STEP mm. Origins are drawing offsets in model mm."""
    try:
        return _verify(step,doc,origins,factor)
    except ValueError:
        raise
    except Exception as error:
        # An unreadable external file or malformed entity never counts as
        # evidence of successful geometric verification.
        raise ValueError('GEO171_UNREADABLE '+type(error).__name__) from error
