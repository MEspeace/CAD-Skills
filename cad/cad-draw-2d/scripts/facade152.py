"""Building views in the IFC world frame. Cut geometry is not reused as elevation ink."""
import io
from collections import Counter
import numpy as np
from draft_sources import require,projected,bounds

def bodies(file,kinds):
    import ifcopenshell as ifc,ifcopenshell.geom as geom
    from ifcopenshell import ifcopenshell_wrapper as api
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape,TopoDS_Compound
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf,gp_Pnt
    from mc_geo import bbox
    doc=ifc.open(str(file));cfg=geom.settings()
    cfg.set('use-world-coords',True);cfg.set('convert-back-units',False)
    cfg.set('disable-opening-subtractions',False);cfg.set('iterator-output',api.SERIALIZED)
    tr=gp_Trsf();tr.SetScale(gp_Pnt(0,0,0),1000.)
    builder=BRep_Builder();body=TopoDS_Compound();builder.MakeCompound(body)
    ids=[];mats=[];skipped=[]
    for name in kinds:
        for t in doc.by_type(name):
            if not t.Representation:
                children=[q for r in t.IsDecomposedBy for q in r.RelatedObjects]
                require(children and all(q.Representation and any(q.is_a(k) for k in kinds) for q in children),'UNREPRESENTED_BUILDING_ELEMENT')
                skipped.append(t.id());continue
            shape=geom.create_shape(cfg,t)
            raw=TopoDS_Shape()
            BRepTools.Read_s(raw,io.BytesIO(shape.geometry.brep_data.encode('ascii')),BRep_Builder())
            require(not raw.IsNull(),'NO_BREP')
            model=BRepBuilderAPI_Transform(raw,tr,True).Shape()
            builder.Add(body,model)
            mats.append(dict(id=t.id(),kind=t.is_a(),guid=t.GlobalId,bounds=np.array(bbox(model)).reshape(2,3)))
            ids.append(t.id())
    require(len(set(ids))==len(ids)>0,'IFC_IDENTITIES')
    return body,mats,skipped

def elevations(file,meta):
    geom,items,parents=bodies(file,list(meta['inventory']))
    def represented(row):
        return any(t['id']==row['id'] and t['guid']==row['guid'] for t in items)
    require(all(represented(t) for p in meta['planes'] for t in p['cut']),'UNMAPPED_CUT')
    views=[];limits=np.vstack([q['bounds'] for q in items])
    for n,u,label in [([0,-1,0],[1,0,0],'FROM -Y'),([1,0,0],[0,1,0],'FROM +X'),
                      ([0,1,0],[-1,0,0],'FROM +Y'),([-1,0,0],[0,-1,0],'FROM -X')]:
        q=projected(geom,np.array(n,dtype=float),np.array(u,dtype=float),label,True)
        expected=limits@q['frame'][:2].T
        box=np.array([expected.min(0),expected.max(0)])
        require(np.max(abs(bounds(q['paths'])-box))<.05,'FACADE_BOUNDS '+label)
        q['exact_box']=box
        views.append(q)
    return dict(views=views,items=items,parents=parents)
