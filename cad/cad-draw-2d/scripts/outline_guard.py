"""Compare independent visible-edge evidence against an exported drawing, in mm.
No positive result in this module certifies a design or checks unwitnessed views.
"""
import math
import numpy as np
import shapely as sh
from shapely.affinity import translate
from ezdxf import units

def _gaps(g):
    if g.is_empty or g.length<=1.e-7:return []
    if g.geom_type in ('LineString','LinearRing'):
        return [dict(start_mm=list(g.coords[0]),end_mm=list(g.coords[-1]),bounds_mm=list(g.bounds),length_mm=g.length)]
    return [item for part in getattr(g,'geoms',[]) for item in _gaps(part)]

def compare(reference,actual,tol,scope):
    if not 0<tol<=.05:raise ValueError('outline tolerance in mm')
    if reference.is_empty or reference.length<1.e-6 or not reference.is_valid:raise ValueError('no reliable outline evidence')
    missing=_gaps(reference.difference(actual.buffer(tol)))
    extra=_gaps(actual.difference(reference.buffer(tol)))
    passed=not (missing or extra)
    return dict(scope=scope,status='MATCHED_SCOPE' if passed else 'HOLD',passed=passed,
        missing_mm=sum(t['length_mm'] for t in missing),extra_mm=sum(t['length_mm'] for t in extra),
        tolerance_mm=tol,reference_mm=reference.length,drawn_mm=actual.length,
        missing_groups=len(missing),extra_groups=len(extra),missing=missing,extra=extra)

def _paths(entity,factor,tol):
    t=entity.dxftype()
    if t=='LINE':
        yield sh.LineString(np.array([entity.dxf.start,entity.dxf.end])[:,:2]*factor)
    elif t=='LWPOLYLINE':
        if entity.has_arc:
            for item in entity.virtual_entities():yield from _paths(item,factor,tol)
        else:
            a=entity.get_points('xy')
            if entity.closed:a.append(a[0])
            yield sh.LineString(np.asarray(a)*factor)
    elif t in ('CIRCLE','ARC','SPLINE','ELLIPSE'):
        p=np.array([list(v)[:2] for v in entity.flattening(tol/(5*factor))])
        yield sh.LineString(p*factor)
    else:raise ValueError('unsupported outline entity '+t)

def check_window(doc,proof):
    """A project-approved, aligned polyline reference. Never read a reference from output geometry."""
    if proof.get('kind')=='studio_building':
        from studio_building import check_doc
        return check_doc(doc,proof)
    if proof.get('kind')=='flanged_bush':
        from section_check import check_doc
        return check_doc(doc,proof['dimensions_mm'],proof['centre_mm'])
    if proof.get('kind')!='reference_paths':raise ValueError('unknown outline reference')
    if not isinstance(proof.get('source'),str) or not proof['source'].strip():raise ValueError('identify independent source')
    tol=float(proof.get('tolerance_mm',.01))
    if not 0<tol<=.05:raise ValueError('outline tolerance')
    x,y,X,Y=proof['window_mm']
    if not all(math.isfinite(a) for a in (x,y,X,Y)) or not(x<X and y<Y):raise ValueError('outline window')
    clip=sh.box(x,y,X,Y)
    layers=proof.get('layers',['outline'])
    if not isinstance(layers,list) or not layers or not all(isinstance(e,str) and e for e in layers):raise ValueError('outline layer list')
    lines=[]
    for points in proof['paths_mm']:
        a=np.array(points,dtype=float)
        if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.isfinite(a).all():raise ValueError('reference polyline')
        line=sh.LineString(a)
        if not clip.covers(line):raise ValueError('reference extends outside window')
        lines.append(line)
    factor=units.conversion_factor(doc.units,units.MM)
    drawn=[line.intersection(clip) for e in doc.modelspace() if e.dxf.layer in layers for line in _paths(e,factor,tol) if clip.intersects(line)]
    return compare(sh.union_all(lines),sh.union_all(drawn),tol,proof['source'])

def model_witness(file,data,expected):
    """Fresh STEP read. Use an unbounded front removal per leg, then clip projected ink in 2D.
    The renderer instead intersects finite 3D slabs, builds rings, removes seams and masks ink.
    """
    from derive14 import load,unit,g,segments
    from native14 import digest
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    if digest(file)!=data['source_sha256']:raise ValueError('reference STEP changed')
    shape,solids=load(file)
    def ink(body,axis,horizontal):
        tool=g.HLRBRep_Algo();tool.Add(body)
        tool.Projector(g.HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*axis),gp_Dir(*horizontal))))
        tool.Update();tool.Hide()
        hlr=g.HLRBRep_HLRToShape(tool)
        raw=[]
        for result in (hlr.VCompound(),hlr.OutLineVCompound()):
            if result.IsNull():continue
            g.BRepLib.BuildCurves3d_s(result)
            for edge in g.sub(result,g.TopAbs_EDGE,g.TopoDS.Edge):
                flat=GCPnts_QuasiUniformDeflection(g.BRepAdaptor_Curve(edge),.0003)
                if not flat.IsDone():raise ValueError('independent edge discretisation')
                if flat.NbPoints()<2:continue
                line=sh.LineString([flat.Value(i).Coord()[:2] for i in range(1,flat.NbPoints()+1)])
                if line.length>1.e-6:raw.append(line)
        if not raw:raise ValueError('independent projection empty')
        return sh.union_all(raw,grid_size=1.e-6)
    if data['kind']=='assembly':
        u,z=unit([1,1,0]),unit([1,-1,.76])
    else:
        plan=data['plan']
        u,v,z=np.array(plan['axes'],float)
    face=ink(shape,z,u)
    views={'view0.':translate(face,*expected['projection_origin_mm'])}
    if data['kind']!='assembly':
        if len(solids)!=1:raise ValueError('one solid required')
        if expected.get('split'):views['view2.']=translate(face,*expected['cutting_origin_mm'])
        H=10*(1+max(abs(np.array(g.bbox(shape))))+np.max(abs(np.array(plan['path']))))
        cuts=[]
        for a,dx,L,shift in segments(plan['path'],data['kind']):
            tangent=dx[0]*u+dx[1]*v
            origin=a[0]*u+a[1]*v
            normal=np.cross(tangent,z)
            corner=origin-H*(tangent+z)
            front=BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner),gp_Dir(*normal),gp_Dir(*tangent)),2*H,2*H,H).Shape()
            op=BRepAlgoAPI_Cut(solids[0],front)
            if not op.IsDone():raise ValueError('independent half-space cut failed')
            side=translate(ink(op.Shape(),normal,tangent),-float(origin@tangent),0)
            if data['kind']=='full':
                # HLR can expose rear silhouettes through the solid section cap.
                # Independently section the uncut solid, classify bounded regions
                # in 3D and keep hole interiors, boundaries and all external ink.
                from mc_intersection import section
                from OCP.BRepClass3d import BRepClass3d_SolidClassifier
                from shapely.ops import polygonize
                rings=section(solids[0],normal,float(origin@normal),tangent,z,sag=.00025)
                paths=[sh.LineString(q-[float(origin@tangent),0]) for q in rings]
                net=sh.union_all(paths,grid_size=.00001)
                caps=[]
                check=BRepClass3d_SolidClassifier(solids[0])
                for cell in polygonize(net):
                    probe=cell.representative_point()
                    check.Perform(gp_Pnt(*(origin+probe.x*tangent+probe.y*z)),1.e-7)
                    if check.State().name=='TopAbs_IN':caps.append(cell)
                if caps:
                    mask=sh.union_all(caps)
                    side=sh.union_all([side.difference(mask.buffer(-.00075)),mask.boundary],grid_size=1.e-6)
            cuts.append(translate(side.intersection(sh.box(0,-H,L,H)),shift,0))
        views['view1.']=translate(sh.union_all(cuts,grid_size=1.e-6),*expected['section_origin_mm'])
    return views

def check_views(file,views):
    import ezdxf
    doc=ezdxf.readfile(file)
    if doc.units!=units.MM:raise ValueError('advanced drawing units')
    all_paths={key:[] for key in views}
    for entity in doc.modelspace():
        if entity.dxf.layer!='outline':continue
        if not entity.has_xdata('CAD2D'):raise ValueError('unidentified outline')
        name=entity.get_xdata('CAD2D')[0].value
        key=name.split('.')[0]+'.'
        if key in all_paths:all_paths[key].extend(_paths(entity,1.,.01))
        elif not name.startswith(('tick','direction')):raise ValueError('unexpected outline '+name)
    checks=[compare(ref,sh.union_all(all_paths[key],grid_size=1.e-6),.01,key.rstrip('.')) for key,ref in views.items()]
    return dict(status='MATCHED_SCOPE' if all(t['passed'] for t in checks) else 'HOLD',views=checks,certified=False)
