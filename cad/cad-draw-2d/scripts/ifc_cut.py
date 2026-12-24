"""Independent IFC horizontal/vertical cut paths in world millimetres.
The IFC loader handles placements, model units and opening subtractions. The
mesh path intersects triangles, the solid path sections serialized OCCT B-reps.
"""
import io
from collections import Counter
import numpy as np
import shapely as sh

TYPES=('IfcWall','IfcColumn','IfcWindow','IfcDoor','IfcBeam','IfcSlab','IfcStairFlight','IfcRoof','IfcMember','IfcPlate')
def planar_edges(vertices,faces,axis,level):
    """Half-open straddle test. No connection is invented across a void."""
    t=vertices[faces];zs=t[:,:,axis]
    valid=(zs.min(axis=1)<=level)&(zs.max(axis=1)>level)
    tri=t[valid]
    if not len(tri):return []
    z=tri[:,:,axis]-level;nxt=np.roll(z,-1,axis=1)
    ix,j=np.nonzero((z>0)!=(nxt>0))
    a=tri[ix,j];b=tri[ix,(j+1)%3]
    pts=a+(b-a)*(z[ix,j]/(z[ix,j]-nxt[ix,j]))[:,None]
    p=np.delete(pts,axis,axis=1).reshape((-1,2,2))
    return p[np.linalg.norm(p[:,0]-p[:,1],axis=1)>1.e-6]

def grouped(segments):
    a=[sh.LineString(p) for p in segments if len(p)>1 and np.ptp(p,0).max()>1.e-6]
    if not a:return sh.MultiLineString([])
    return sh.line_merge(sh.union_all(a,grid_size=.00001)).simplify(.00001,preserve_topology=False)

def extract(filename,planes,method,*,on_cut=None):
    import ifcopenshell,ifcopenshell.geom as geom,ifcopenshell.util.unit as unit
    from ifcopenshell import ifcopenshell_wrapper as api
    if method not in ('mesh','solid'):raise ValueError('unknown IFC route')
    if not planes or any(p['axis'] not in (0,1,2) or not np.isfinite(p['level_mm']) or not p['types'] or not set(p['types'])<=set(TYPES) for p in planes):
        raise ValueError('plane/type selection')
    model=ifcopenshell.open(str(filename));cfg=geom.settings()
    cfg.set('use-world-coords',True)
    cfg.set('convert-back-units',False)
    cfg.set('disable-opening-subtractions',False)
    if method=='solid':
        from OCP.BRepTools import BRepTools
        from OCP.TopoDS import TopoDS_Shape
        from OCP.BRep import BRep_Builder
        from mc_intersection import section
        from mc_geo import bbox
        cfg.set('iterator-output',api.SERIALIZED)
    else:
        cfg.set('mesher-linear-deflection',.00001)
        cfg.set('mesher-angular-deflection',.08)
    counts=Counter();skipped=Counter();issues=[]
    points=[[] for _ in planes];ids=[[] for _ in planes]
    selected=sorted({cls for p in planes for cls in p['types']})
    for cls in selected:
        for element in model.by_type(cls):
            if not element.Representation:
                skipped[cls]+=1;continue
            try:
                occ=geom.create_shape(cfg,element)
                if method=='solid':
                    solid=TopoDS_Shape()
                    BRepTools.Read_s(solid,io.BytesIO(occ.geometry.brep_data.encode('ascii')),BRep_Builder())
                    if solid.IsNull():raise ValueError('invalid B-rep')
                    limits=np.array(bbox(solid)).reshape(2,3)*1000
                else:
                    pts=np.array(occ.geometry.verts,dtype=float).reshape(-1,3)*1000
                    faces=np.array(occ.geometry.faces,dtype=int).reshape(-1,3)
                    if not len(faces):raise ValueError('no faces')
                    limits=np.vstack((pts.min(0),pts.max(0)))
                counts[cls]+=1
                for j,plane in enumerate(planes):
                    if cls not in plane['types']:continue
                    a=plane['axis'];h=plane['level_mm']
                    if not limits[0,a]+.001<h<limits[1,a]-.001:continue
                    if method=='mesh':
                        edges=planar_edges(pts,faces,a,h)
                    else:
                        u,v=np.delete(np.eye(3),a,axis=0)
                        try:edges=[p*1000 for p in section(solid,np.eye(3)[a],h/1000,u,v,sag=.000002)]
                        except ValueError as err:
                            if str(err)=='plane does not intersect solid':continue
                            raise
                    if len(edges):
                        points[j].extend(edges);ids[j].append(element.id())
                        if on_cut is not None:on_cut(j,element.id(),edges)
            except Exception as error:
                issues.append(dict(id=element.id(),type=cls,reason=str(error)[:150]))
    return [grouped(a) for a in points],dict(method=method,schema=model.schema,source_unit_metres=unit.calculate_unit_scale(model),
        processed=dict(counts),no_representation=dict(skipped),failures=issues,cut_ids=ids)
