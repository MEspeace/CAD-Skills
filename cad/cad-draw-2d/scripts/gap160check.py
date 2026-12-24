"""Recheck only proven internal B-spline mesh folds, never a topological edge.

This verifier is independent of the HLR writer. The geometric threshold is
unchanged. Two independent finer meshes must both pass in both directions.
A coarse miss that cannot be traced to a fold is still a missing line.
"""
from functools import lru_cache
import math
import numpy as np
import shapely as sh
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GeomAbs import GeomAbs_BSplineSurface
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_FACE
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir,gp_Lin,gp_Pnt

import oracle157 as witness
from oracle156 import _shapes


def _interior_diagonals(face,frame):
    """Return 2-D images of fold diagonals shared by two triangles of ONE face."""
    loc=TopLoc_Location()
    mesh=BRep_Tool.Triangulation_s(face,loc)
    if mesh is None or not mesh.HasUVNodes():
        return []
    ids=np.array([mesh.Triangle(i+1).Get() for i in range(mesh.NbTriangles())])-1
    tr=loc.Transformation()
    pts=np.array([mesh.Node(i+1).Transformed(tr).Coord() for i in range(mesh.NbNodes())])@frame.T
    tri=pts[ids]
    area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]
    pairs=np.stack([ids,np.roll(ids,-1,axis=1)],axis=2).reshape(-1,2)
    key=pairs.min(1)*np.int64(len(pts))+pairs.max(1)
    order=np.argsort(key)
    unique,start,count=np.unique(key[order],return_index=True,return_counts=True)
    first,last=order[start],order[start+count-1]
    flip=(count==2)&(area[first//3]*area[last//3]<0)
    return [sh.LineString(pts[pairs[t],:2]) for t in first[flip]]


def _fold_witness(source,frame,gap,tol):
    """Require real frontmost B-spline hits on the same face at and beside the gap."""
    solids,boxes,_=witness._scene(*source)
    u,v,n=frame
    tools=[]
    lo,hi=witness._ext(boxes,frame.T)
    for solid in solids:
        tool=IntCurvesFace_ShapeIntersector()
        tool.Load(solid,1.e-8)
        tools.append(tool)
    start=lo[:,2].min()-1.
    end=hi[:,2].max()+1.
    direction=gp_Dir(*n)
    def foremost(q):
        ray=gp_Lin(gp_Pnt(*(q[0]*u+q[1]*v)),direction)
        hits=[]
        for ix,probe in enumerate(tools):
            if ix>=len(solids) or not (lo[ix,0]-1.e-6<=q[0]<=hi[ix,0]+1.e-6 and lo[ix,1]-1.e-6<=q[1]<=hi[ix,1]+1.e-6):
                continue
            probe.Perform(ray,start,end)
            if not probe.IsDone():
                return None
            if probe.NbPnt():
                k=probe.NbPnt()
                hits.append((probe.WParameter(k),ix,probe.Face(k),probe.UParameter(k),probe.VParameter(k)))
        if not hits:
            return None
        hits.sort(key=lambda e:-e[0])
        if len(hits)>1 and hits[0][0]-hits[1][0]<1.e-5:
            return None
        dist,body,face,x,y=hits[0]
        sf=BRepAdaptor_Surface(face)
        if sf.GetType()!=GeomAbs_BSplineSurface:
            return None
        p=BRepLProp_SLProps(sf,x,y,1,1.e-10)
        if not p.IsNormalDefined():
            return None
        normal=np.array(p.Normal().Coord())
        if abs(normal@n)<.001:
            return None
        return face,body,normal
    rows=[]
    for trace in sh.get_parts(gap):
        if trace.geom_type!='LineString' or trace.length<=0 or trace.length>.5:
            return None
        points=np.asarray(trace.coords)
        contact=None;rays=0;min_cos=1.
        for a,b in zip(points,points[1:]):
            length=np.linalg.norm(b-a)
            if length<1.e-12:
                continue
            across=np.array([b[1]-a[1],a[0]-b[0]])/length
            for p in np.linspace(a,b,max(4,1+math.ceil(length/.005))):
                for offset in (0.,-.001,.001):
                    hit=foremost(p+across*offset)
                    rays+=1
                    if hit is None:
                        return None
                    if contact is None:
                        contact=hit
                    if not hit[0].IsSame(contact[0]) or hit[2]@contact[2]<.99:
                        return None
                    min_cos=min(min_cos,float(abs(hit[2]@n)))
        if contact is None:
            return None
        face,body,_=contact
        diagonals=_interior_diagonals(face,frame)
        # Precision-grid construction in oracle157 rounds each projected end
        # to 1e-5 mm. Only that representation error is allowed here.
        if not diagonals or not sh.union_all(diagonals).buffer(.00002).covers(trace):
            return None
        number=next(j for j,f in enumerate(_shapes(solids[body],TopAbs_FACE),1) if face.IsSame(f))
        rows.append(dict(body=body+1,face=number,samples=rays,min_abs_normal_cos=min_cos,
                         length_mm=float(trace.length),bounds_mm=list(trace.bounds)))
    return rows or None


@lru_cache(maxsize=6)
def _refined(source,axes,sag):
    """Do not mutate triangulations shared with other views or with section checks."""
    solids,boxes,_=witness._scene(*source)
    copies=[BRepBuilderAPI_Copy(s,True,False).Shape() for s in solids]
    matrix=np.array(axes).reshape(3,3).T
    _,hi=witness._ext(boxes,matrix)
    end=float(max(hi[:,2])+1.)
    mesh=witness._mesh_components(copies,matrix,sag,end)
    folds=[witness._internal_flips(s,matrix) for s in copies]
    return witness._back(mesh,end,sh.Polygon(),sag,folds)


def view(step,frame,visible,tol=.025):
    """Keep the original acceptance unless every coarse gap has a separate proof."""
    witness._need(tol<=.025,'GAP160_TOLERANCE')
    try:
        return witness.view(step,frame,visible,tol)
    except ValueError as issue:
        if not str(issue).startswith('SECTION157_MISSING_VIEW '):
            raise
        source,f,tol,data=witness._setup(step,frame,tol)
        axes=tuple(f.flat)
        coarse,extra,_=witness._projection(source,axes,tol)
        # Never use remeshing to remove extra drawing ink.
        witness._coverage(visible,sh.union_all([coarse,extra]),tol,'EXTRA_VIEW')
        gap=coarse.difference(visible.buffer(tol,quad_segs=12))
        evidence=_fold_witness(source,f,gap,tol)
        if not evidence:
            raise
        passes=[]
        for sag in (tol/32,tol/64):
            main,optional,n=_refined(source,axes,sag)
            witness._need(not main.is_empty,'GAP160_EMPTY')
            a=witness._coverage(main,visible,tol,'MISSING_VIEW')
            b=witness._coverage(visible,sh.union_all([main,optional]),tol,'EXTRA_VIEW')
            passes.append(dict(mesh_deflection_mm=sag,missing_mm=a,extra_mm=b,front_triangles=n))
        data.update(screen_axes='U,V',visible_mm=main.length,optional_seams_mm=optional.length,
                    coarse_gap_mm=float(gap.length),folds=evidence,refined=passes,
                    mesh_deflection_mm=passes[-1]['mesh_deflection_mm'],front_triangles=n,
                    missing_mm=max(x['missing_mm'] for x in passes),extra_mm=max(x['extra_mm'] for x in passes))
        return data
