"""Reconstruct actual material boundaries at a transverse B-B indicator.
Coordinates are in the parent's model basis. Geometry comes from the source only.
"""
from pathlib import Path
import numpy as np,shapely as sh
from ifc_cut import grouped
from repair_views import uncovered
from native14 import digest

def topology(geom):
    from shapely.ops import polygonize
    elements=sh.get_parts(geom);cells=list(polygonize(elements))
    return dict(cells=len(cells),rings=sum(1+len(c.interiors) for c in cells),
        total_cell_area_mm2=sum(c.area for c in cells),vertices=int(sh.get_num_coordinates(geom)))

def step_cut(path,projection,offset):
    from derive14 import load,g,intersect,curves
    from mc_intersection import section
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Pln,gp_Dir,gp_Pnt
    body,solids=load(path)
    d,u=(np.array(a,float) for a in g.views[projection]);v=np.cross(d,u)
    span=4*(1+max(abs(np.array(g.bbox(body)))))
    plane=gp_Pln(gp_Pnt(*(v*offset)),gp_Dir(*v))
    face=BRepBuilderAPI_MakeFace(plane,-span,span,-span,span).Face()
    check=intersect(body,face)
    a=grouped(curves(check,np.zeros(3),u,d))
    b=grouped(section(body,v,offset,u,d,sag=.00025))
    if a.is_empty or b.is_empty or uncovered(a,b,.01) or uncovered(b,a,.01):
        raise ValueError('plane common and independent section disagree')
    if topology(a)['cells']==0:raise ValueError('section yielded no closed material cell')
    return a,dict(method='STEP Common + Section',solids=len(solids),slice_mm=offset,**topology(a))
def cut(path,views,primary,offset):
    if path.suffix.lower()=='.ifc':
        eligible=[q for q in views if q['id']==primary['id'] and q['view'].startswith('Y=') and abs(q['meta']['plane']['level_mm']-offset)<.001]
        if len(eligible)!=1:raise ValueError('cut position outside verified IFC planes')
        item=eligible[0];shape=item['geom']
        return shape,dict(method='IFC mesh + serialized B-rep',slice_mm=offset,objects=item['meta']['count'],**topology(shape))
    return step_cut(path,primary['view'],offset)
