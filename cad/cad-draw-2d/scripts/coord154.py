"""Evidence from placed solids in millimetres. No inferred permissions, capacities or waterproof ratings."""
from pathlib import Path
import math,io,itertools
import numpy as np
from collections import Counter
from draft_sources import require,paths,compare
from native14 import digest
from probe153 import intersection,volume
from draft_sheet import Page,size,scale_for
from detail151 import table
from ifc_cut import grouped,planar_edges

STRUCT=('IfcWall','IfcSlab','IfcColumn','IfcBeam','IfcFooting','IfcPlate','IfcChimney')
def frame(doc):
    from ifcopenshell.util.placement import get_local_placement
    from ifcopenshell.util.unit import calculate_unit_scale
    factor=calculate_unit_scale(doc)*1000
    refs={}
    for item in doc.by_type('IfcBuildingElementProxy'):
        if item.Name not in ('origin','geo-reference') or not item.ObjectPlacement:continue
        matrix=get_local_placement(item.ObjectPlacement);matrix[:3,3]*=factor
        require(item.Name not in refs,'AMBIGUOUS_BENCHMARK')
        refs[item.Name]=matrix.tolist()
    return dict(project=doc.by_type('IfcProject')[0].GlobalId,buildings=sorted(i.GlobalId for i in doc.by_type('IfcBuilding')),
        mm=factor,refs=refs)

def compatible(a,b):
    require(a['project']==b['project'] and a['buildings']==b['buildings'] and a['buildings'],'PROJECT_MISMATCH')
    require(len(a['refs'])>=2 and set(a['refs'])==set(b['refs']),'MISSING_FRAME_MARKERS')
    for k,ma in a['refs'].items():
        mb=b['refs'][k]
        require(np.allclose(np.array(ma)[:3,:3],np.array(mb)[:3,:3],rtol=0,atol=1.e-7) and
                np.linalg.norm(np.subtract(ma,mb)[:3,3])<.01,'FRAME_DRIFT')
    points=[np.array(m)[:3,3] for m in a['refs'].values()]
    require(max(np.linalg.norm(p-q) for p,q in itertools.combinations(points,2))>.01,'COINCIDENT_REFERENCE')

def close_faces(shape):
    # Join coincident edges only. Refuse gaps, added caps, nonmanifold edges and lost source faces.
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing,BRepBuilderAPI_MakeSolid
    from OCP.BRepLib import BRepLib
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopoDS import TopoDS
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE,TopAbs_SHELL
    def all_of(s,k):
        t=TopExp_Explorer(s,k);q=[]
        while t.More():q.append(t.Current());t.Next()
        return q
    sew=BRepBuilderAPI_Sewing(1.e-5)
    sew.Add(shape);sew.Perform()
    if sew.NbFreeEdges() or sew.NbMultipleEdges():return None
    shells=all_of(sew.SewedShape(),TopAbs_SHELL)
    if len(shells)!=1 or len(all_of(shells[0],TopAbs_FACE))!=len(all_of(shape,TopAbs_FACE)):return None
    solid=BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells[0])).Solid()
    if BRepLib.OrientClosedSolid_s(solid) and BRepCheck_Analyzer(solid).IsValid() and volume(solid)>1.e-7:return solid
    return None

def geometry(cfg,el):
    import ifcopenshell.geom as geom
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf,gp_Pnt
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mc_geo import bbox
    raw=TopoDS_Shape();shape=geom.create_shape(cfg,el)
    BRepTools.Read_s(raw,io.BytesIO(shape.geometry.brep_data.encode('ascii')),BRep_Builder())
    require(not raw.IsNull(),'ABSENT_SHAPE')
    tr=gp_Trsf();tr.SetScale(gp_Pnt(0,0,0),1000.)
    s=BRepBuilderAPI_Transform(raw,tr,True).Shape()
    box=np.array(bbox(s)).reshape(2,3)
    valid=TopExp_Explorer(s,TopAbs_SOLID).More() and BRepCheck_Analyzer(s).IsValid()
    sewn=False
    if not valid and not TopExp_Explorer(s,TopAbs_SOLID).More():
        try:
            body=close_faces(s)
            if body is not None:
                require(np.max(abs(np.array(bbox(body)).reshape(2,3)-box))<.0001,'SHELL_CHANGE')
                valid=True;s=body;sewn=True
        except Exception:valid=False
    return s,box,valid,sewn

def role(el):
    if el.is_a('IfcMechanicalFastener'):return 'ANCHOR'
    if el.is_a('IfcReinforcingBar') or el.is_a('IfcReinforcingMesh'):return 'REBAR'
    if el.is_a('IfcOpeningElement'):return 'OPENING'
    if el.is_a('IfcDistributionElement'):return 'SERVICE'
    if el.is_a('IfcCovering'):
        if getattr(el,'PredefinedType',None)=='MEMBRANE':return 'MEMBRANE'
        if getattr(el,'PredefinedType',None)=='INSULATION':return 'INSULATION'
        return 'COVERING'
    if any(el.is_a(t) for t in STRUCT):return 'HOST'
    if el.is_a('IfcDiscreteAccessory'):return 'FITTING'
    return None

def scene(files):
    import ifcopenshell,ifcopenshell.geom as geom
    from ifcopenshell import ifcopenshell_wrapper as api
    cfg=geom.settings();cfg.set('use-world-coords',True);cfg.set('convert-back-units',False)
    cfg.set('disable-opening-subtractions',False);cfg.set('iterator-output',api.SERIALIZED)
    obj={};documents=[];absent=[];files=[Path(f) for f in files]
    require(len(set(digest(f) for f in files))==len(files),'DUPLICATE_SOURCE')
    for j,file in enumerate(files):
        doc=ifcopenshell.open(str(file));basis=frame(doc)
        if j:compatible(documents[0]['frame'],basis)
        documents.append(dict(file=file.name,sha256=digest(file),frame=basis))
        for el in doc.by_type('IfcElement'):
            cat=role(el)
            if not cat:continue
            key=chr(65+j)+str(el.id())
            if not el.Representation:
                absent.append(dict(key=key,guid=el.GlobalId,reason='NO REPRESENTATION'));continue
            try:s,box,valid,sewn=geometry(cfg,el)
            except Exception as exc:
                absent.append(dict(key=key,guid=el.GlobalId,reason=str(exc)[:80]));continue
            obj[key]=dict(key=key,type=el.is_a(),role=cat,guid=el.GlobalId,box=box,valid=valid,sewn=sewn,shape=s,element=el,doc=doc,
                    voids=[chr(65+j)+str(t.RelatingBuildingElement.id()) for t in getattr(el,'VoidsElements',[])])
    return obj,documents,absent

def separation(a,b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    op=BRepExtrema_DistShapeShape(a,b)
    require(op.IsDone() and op.NbSolution()>0,'NO_DISTANCE')
    return float(op.Value()),op.InnerSolution()

def measure(a,b):
    base=dict(a=a['key'],b=b['key'],volume_mm3=None,distance_mm=None,relation='UNKNOWN')
    try:
        d,inside=separation(a['shape'],b['shape'])
        base['distance_mm']=d
        if not (a['valid'] and b['valid']):return base
        if d>.00001 and not inside:
            base.update(relation='CLEAR',volume_mm3=0.);return base
        s=intersection(a['shape'],b['shape']);v=volume(s)
        require(np.isfinite(v),'BAD_COMMON_VOLUME')
        base.update(volume_mm3=v,relation='OVERLAP' if v>.0001 else 'CONTACT')
        if v>.0001:
            from mc_geo import bbox
            base['overlap_bounds']=np.array(bbox(s)).reshape(2,3).tolist()
    except Exception as err:base['reason']=str(err)[:100]
    return base

def gap(a,b):
    lo=np.maximum(a['box'][0],b['box'][0]);hi=np.minimum(a['box'][1],b['box'][1])
    return float(np.linalg.norm(np.maximum(lo-hi,0)))

def block(key,objects):return [t for t in objects.values() if t['role']==key]

def anchorage(a,hosts,bars):
    pos=a['box'].mean(0);axis=int(np.argmax(np.ptp(a['box'],axis=0)))
    relevant=[measure(a,b) for b in hosts if gap(a,b)<.001]
    contacts=[t for t in relevant if t['relation']=='OVERLAP']
    result=dict(id=a['key'],axis='XYZ'[axis],hosts=relevant,host=None,host_span_mm=None,bar_gap_mm=None,
        bar=None,capacity='UNASSESSED',approved=False)
    if len(contacts)==1:
        c=contacts[0];bb=np.array(c['overlap_bounds']);height=float(np.ptp(bb[:,axis]))
        result.update(host=c['b'],host_span_mm=height,centre_mm=pos,box=bb)
    if bars:
        nearest=math.inf
        for b in sorted(bars,key=lambda s:gap(a,s)):
            if gap(a,b)>nearest+.0001:break
            try:dist,inside=separation(a['shape'],b['shape'])
            except Exception:
                result['bar_gap_mm']=None;result['bar']=None;result['bar_status']='UNKNOWN';break
            if inside:dist=0.
            if dist<nearest:
                nearest=dist;result.update(bar_gap_mm=dist,bar=b['key'],bar_status='CONTACT CHECK' if dist<=.00001 else 'MEASURED')
    return result

def paths_at(obj,ax,level):
    from mc_intersection import section
    import ifcopenshell.geom as geom
    cfg=geom.settings();cfg.set('use-world-coords',True);cfg.set('convert-back-units',False)
    cfg.set('mesher-linear-deflection',.00001);cfg.set('mesher-angular-deflection',.08)
    u,v=np.delete(np.eye(3),ax,axis=0)
    curves=[];tags=[];items=[]
    for item in obj:
        if item['role']=='OPENING':continue
        if not item['box'][0,ax]+.0001<level<item['box'][1,ax]-.0001:continue
        t=geom.create_shape(cfg,item['element'])
        mesh=grouped(planar_edges(np.array(t.geometry.verts).reshape(-1,3)*1000,np.array(t.geometry.faces).reshape(-1,3),ax,level))
        try:brep=grouped(section(item['shape'],np.eye(3)[ax],level,u,v,.002))
        except ValueError as err:
            if str(err)=='plane does not intersect solid' and mesh.is_empty:continue
            raise
        proof=compare(brep,mesh,.05,'COORDINATION '+item['key']);items.append(dict(key=item['key'],guid=item['guid'],**proof))
        pp=paths(mesh);curves.extend(pp);tags+=[item['key']+'-'+item['role']]*len(pp)
    require(curves,'NO_TRADE_CUT')
    return dict(name='COORDINATED CUT',paths=curves,tags=tags,proof=dict(axis=ax,level_mm=level,items=items))

def trade_pairs(obj,search=80.):
    results=[];hosts=block('HOST',obj);voids=block('OPENING',obj)
    for a in block('SERVICE',obj)+block('INSULATION',obj):
        for b in hosts:
            if gap(a,b)>search:continue
            rec=measure(a,b)
            cuts=[measure(a,o) for o in voids if b['key'] in o['voids'] and gap(a,o)<.001]
            rec['opening_hits']=[t['b'] for t in cuts if t['relation']=='OVERLAP']
            rec['opening_checks']=cuts
            if rec['relation']=='OVERLAP':result='INTRUSION'
            elif rec['relation']=='UNKNOWN':result='UNKNOWN'
            elif rec['relation']=='CONTACT':result='CONTACT'
            elif rec['opening_hits']:result='IN OPENING'
            else:result='NEAR'
            rec['finding']=result
            results.append(rec)
    return results

def lap_contact(a,b,k):
    # A flange lying on the next sheet shares a face, not a volume. Check support
    # parallel to the declared lap axis. Exclude butt joints and edge-only contact.
    from derive14 import g
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.BRepGProp import BRepGProp
    from mc_geo import bbox
    def planes(s):
        for face in g.sub(s,g.TopAbs_FACE,g.TopoDS.Face):
            ad=g.BRepAdaptor_Surface(face)
            if ad.GetType()!=GeomAbs_Plane:continue
            normal=np.array(ad.Plane().Axis().Direction().Coord())
            if abs(normal[k])>1.e-6:continue
            yield face,normal,np.array(ad.Plane().Location().Coord())
    best=(0.,0.)
    for f,n,p in planes(a):
        for s,m,q in planes(b):
            if abs(n@m)<.999999 or abs(n@(p-q))>1.e-5:continue
            op=BRepAlgoAPI_Common(f,s)
            require(op.IsDone(),'SEAM_BOOLEAN_FAILED')
            pr=g.GProp_GProps();BRepGProp.SurfaceProperties_s(op.Shape(),pr)
            if pr.Mass()<=.00001:continue
            for patch in g.sub(op.Shape(),g.TopAbs_FACE,g.TopoDS.Face):
                pr=g.GProp_GProps();BRepGProp.SurfaceProperties_s(patch,pr)
                bnd=np.array(bbox(patch)).reshape(2,3)
                width=float(np.ptp(bnd[:,k]));best=max(best,(width,float(pr.Mass())))
    return best

def seam(a,b,criterion):
    base=measure(a,b);axis=criterion.get('axis');minimum=criterion.get('lap_mm')
    require(axis in ('X','Y','Z') and minimum is not None and minimum>0,'LAP_BASIS')
    val=None;area=None
    if base['relation']=='CONTACT':
        val,area=lap_contact(a['shape'],b['shape'],'XYZ'.index(axis))
    elif base['relation']=='CLEAR':val=0.
    return dict(**base,axis=axis,required_mm=minimum,lap_span_mm=val,face_area_mm2=area,
        finding='INTERSECT' if base['relation']=='OVERLAP' else 'UNKNOWN' if val is None else 'OPEN GAP' if base['relation']=='CLEAR' else 'SHORT' if val<minimum else 'SPAN MET',
        watertight='UNASSESSED')

def inspect(files,requirements=None):
    obj,docs,missing=scene(files);hosts=block('HOST',obj);bars=block('REBAR',obj)
    tests=trade_pairs(obj)
    membranes=block('MEMBRANE',obj);anchors=block('ANCHOR',obj)
    placements=[anchorage(a,hosts,bars) for a in anchors]
    seams=[]
    if requirements:
        require(requirements['source']==docs[0]['sha256'],'REQUIREMENTS_REVISION')
        byguid={x['guid']:x for x in membranes}
        require(len(byguid)==len(membranes),'REPEATED_MEMBRANE')
        for spec in requirements.get('seams',[]):
            require(spec['first'] in byguid and spec['second'] in byguid and spec['first']!=spec['second'],'MEMBRANE_LINK')
            seams.append(seam(byguid[spec['first']],byguid[spec['second']],spec))
    punctures=[]
    for a in membranes:
        for b in anchors+block('SERVICE',obj)+block('INSULATION',obj):
            if gap(a,b)>.0001:continue
            t=measure(a,b)
            if t['relation']!='CLEAR':punctures.append(t)
    report=dict(files=docs,absent=missing,objects=[{k:v for k,v in t.items() if k not in ('element','shape','doc')} for t in obj.values()],
        services=tests,anchors=placements,seams=seams,penetrations=punctures,approved=False,
        membrane_count=len(membranes),search_mm=80.,insulation_count=len(block('INSULATION',obj)),bar_count=len(bars))
    return report,obj
