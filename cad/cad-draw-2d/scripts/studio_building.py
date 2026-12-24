"""Independent solid witness for the original one-storey studio fixture only.
The plan scope is wall-section geometry, the east scope is wall, roof and window.
Door symbols, grid, notes, levels and ground lines are excluded.
"""
from functools import lru_cache
import numpy as np
import shapely as sh
from shapely.affinity import translate
from ezdxf import units
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Pnt
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from mc_intersection import section
from derive14 import projection
from outline_guard import _paths,compare

@lru_cache(maxsize=12)
def building(params):
    W,D,Z,divider,s=params
    if not 4000<W<20000 or not 3000<D<15000 or not 2500<Z<6000 or not 2000<divider<W-2300 or s not in (48,50):
        raise ValueError('outside studio fixture family')
    def block(x,y,z,w,d,h):return BRepPrimAPI_MakeBox(gp_Pnt(x,y,z),w,d,h).Shape()
    def opening(body,tool):
        op=BRepAlgoAPI_Cut(body,tool)
        if not op.IsDone():raise ValueError('void subtraction')
        return op.Shape()
    wall=200.;sill=18*s;glass=Z-11*s-sill
    west=block(0,0,0,wall,D,Z)
    east=opening(block(W-wall,0,0,wall,D,Z),block(W-wall-1,.34*D,sill,wall+2,.34*D,glass))
    south=opening(block(wall,0,0,W-2*wall,wall,Z),block(divider+12*s,-1,-1,900,wall+2,2101))
    partition=opening(block(divider-1.5*s,wall,0,3*s,D-2*wall,Z),block(divider-2*s,21*s,-1,4*s,900,2101))
    north=block(wall,D-wall,0,W-2*wall,wall,Z)
    for left,right in [(16*s,divider-14*s),(divider+14*s,W-16*s)]:
        north=opening(north,block(left,D-wall-1,sill,right-left,wall+2,glass))
    roof=block(-2*s,-2*s,Z,W+4*s,D+4*s,3*s)
    walls=[west,south,east,north,partition]
    plan=sh.union_all([sh.LineString(g) for obj in walls for g in section(obj,[0,0,1],1200,[1,0,0],[0,1,0])],grid_size=.00001)
    # The east opening has an inset rectangular frame in two panels.
    frame=opening(block(W-90,.34*D,sill,45,.34*D,glass),
                  block(W-91,.34*D+1.7*s,sill+1.7*s,48,.34*D-3.4*s,glass-3.4*s))
    panels=[block(W-100,.34*D+i*.17*D,sill,25,.17*D,glass) for i in (0,1)]
    def project(objects):
        return [sh.LineString(g) for obj in objects for g in projection(obj,np.array([1.,0,0]),np.array([0.,1,0]))]
    elevation=sh.union_all(project([east,roof,frame]+panels),grid_size=.00001)
    return plan,elevation

def check_doc(doc,spec):
    s=spec['dimensions_mm'][-1];i={'plan':0,'east':1}[spec['view']]
    ref=translate(building(tuple(spec['dimensions_mm']))[i],*spec['origin_mm'])
    # Work in model mm even for an inch DWG.
    size=units.conversion_factor(doc.units,units.MM)
    window=sh.box(*ref.bounds).buffer(2*s)
    selected=['wall'] if i==0 else ['wall','opening']
    actual=sh.union_all([path.intersection(window) for e in doc.modelspace() if e.dxf.layer in selected
                         for path in _paths(e,size,.01) if path.intersects(window)],grid_size=.00001)
    return compare(ref,actual,.01,'studio_'+spec['view'])
