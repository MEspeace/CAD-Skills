"""CAD 1.5.0. Derive drawing views from the supplied geometry before any drawing is made."""
from pathlib import Path
from collections import Counter,defaultdict
import math
import numpy as np
import shapely as sh
from native14 import digest
from repair_views import uncovered,lines
from ifc_cut import grouped

def require(test,why):
    if not test:raise ValueError(why)
def compare(expected,result,tol,tag):
    require(not expected.is_empty and expected.length>1.e-5,tag+' EMPTY_REFERENCE')
    missing=uncovered(expected,result,tol)
    extra=uncovered(result,expected,tol)
    if missing or extra:
        raise ValueError(tag+' OUTLINE '+str((len(missing),len(extra)))+' '+str([list(q.bounds) for q in (missing+extra)[:2]]))
    return dict(expected_mm=expected.length,actual_mm=result.length,tol_mm=tol,missing=0,extra=0)

def paths(geometry):
    return [np.asarray(g.coords) for g in lines(geometry)]

def bounds(paths):
    allpts=np.vstack(paths)
    return np.array([allpts.min(0),allpts.max(0)])

def projection(body,n,u,hidden=False,sag=.0003):
    """Independent fine curve extraction, separate from the line/arc drawing path."""
    import mc_geo as g
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    hlr=g.HLRBRep_Algo()
    hlr.Add(body)
    hlr.Projector(g.HLRAlgo_Projector(g.gp_Ax2(g.gp_Pnt(),g.gp_Dir(*n),g.gp_Dir(*u))))
    hlr.Update()
    hlr.Hide()
    c=g.HLRBRep_HLRToShape(hlr)
    raw=[]
    pairs=(c.HCompound(),c.OutLineHCompound()) if hidden else (c.VCompound(),c.OutLineVCompound())
    for result in pairs:
        if result.IsNull():continue
        g.BRepLib.BuildCurves3d_s(result)
        for edge in g.sub(result,g.TopAbs_EDGE,g.TopoDS.Edge):
            flat=GCPnts_QuasiUniformDeflection(g.BRepAdaptor_Curve(edge),sag)
            require(flat.IsDone(),'UNRESOLVED_EDGE')
            if flat.NbPoints()>=2:
                raw.append([flat.Value(i).Coord()[:2] for i in range(1,flat.NbPoints()+1)])
    return grouped(raw)

def ray_checks(body,geo,u,v,n):
    # BRep/plane intersections sample the shadow without using HLR.
    from mc_intersection import section
    lo,hi=np.reshape(geo.bounds,(2,2))
    errors=[]
    for i,(x,y) in enumerate(((u,v),(v,u))):
        for q in (.137,.317,.478,.633,.861):
            a=lo[i]+(hi[i]-lo[i])*q
            try:rows=section(body,x,a,y,n,sag=.0006)
            except ValueError as e:
                if 'does not intersect' in str(e):continue
                raise
            # The connected projection of each boundary curve occupies an interval.
            intervals=[]
            for p in rows:
                l,h=p[:,0].min(),p[:,0].max()
                if h-l>1.e-6:intervals.append((l,h))
            merged=[]
            for l,h in sorted(intervals):
                if not merged or merged[-1][1]+1.e-4<l:merged.append([l,h])
                else:merged[-1][1]=max(merged[-1][1],h)
            for lr in merged:
                for b in lr:
                    p=sh.Point(a,b) if i==0 else sh.Point(b,a)
                    errors.append(float(p.distance(geo)))
    require(errors and max(errors)<=.01,'BREP_SECTION_MISMATCH '+str(max(errors or [-1])))
    return dict(endpoints=len(errors),max_mm=max(errors))

def projected(body,n,u,name,rays=True):
    from derive14 import projection as coarse
    v=np.cross(n,u)
    check=projection(body,n,u)
    raw=coarse(body,n,u);geo=grouped(raw)
    report=compare(check,geo,.01,name)
    if rays:report['section_samples']=ray_checks(body,geo,u,v,n)
    return dict(name=name,paths=paths(geo),proof=report,frame=np.array([u,v,n]))

def bores(body):
    import mc_geo as g
    out=[]
    for j,face in enumerate(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face)):
        s=g.BRepAdaptor_Surface(face)
        if s.GetType()!=g.GeomAbs_Cylinder or face.Orientation()!=g.TopAbs_REVERSED:continue
        c=s.Cylinder();a=np.array(c.Axis().Direction().Coord())
        k=int(np.argmax(abs(a)))
        if abs(abs(a[k])-1)>1.e-8:continue
        out.append(dict(face=j+1,axis=k,origin=np.array(c.Location().Coord()),
            dia=c.Radius()*2,range=np.array(g.bbox(face)).reshape((2,3))[:,k],
            wrap=abs(s.LastUParameter()-s.FirstUParameter())))
    return out

def features(cyl,frame):
    u,v,n=frame;k=int(np.argmax(abs(n)))
    by=defaultdict(list)
    for bore in cyl:
        if bore['axis']!=k:continue
        a,b=bore['range']
        key=tuple(np.round([u@bore['origin'],v@bore['origin'],bore['dia'],a,b],6))
        by[key].append(bore)
    return [dict(uv=[x,y],diameter=d,axial_span=h-l,faces=[t['face'] for t in row]) for (x,y,d,l,h),row in sorted(by.items())
             if abs(sum(t['wrap'] for t in row)-math.tau)<1.e-4 and h-l>1.e-4]

def wire_cut(solid,frame,y):
    """Use native wire order when polygonizing an unordered edge set fails."""
    from derive14 import g,intersect,gp_Pnt,gp_Dir,gp_Pln,gp_Ax3,BRepBuilderAPI_MakeFace
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.BRepTools import BRepTools,BRepTools_WireExplorer
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from mc_intersection import section
    u,v,n=frame
    ext=2*(np.max(np.abs(g.bbox(solid)))+abs(y)+1.)
    plane=gp_Pln(gp_Ax3(gp_Pnt(*(v*y)),gp_Dir(*v),gp_Dir(*u)))
    common=intersect(solid,BRepBuilderAPI_MakeFace(plane,-ext,ext,-ext,ext).Face())
    pr=g.GProp_GProps();g.BRepGProp.SurfaceProperties_s(common,pr)
    polys=[];gaps=[]
    for face in g.sub(common,g.TopAbs_FACE,g.TopoDS.Face):
        exterior=BRepTools.OuterWire_s(face);outer=None;holes=[]
        for w in g.sub(face,TopAbs_WIRE,g.TopoDS.Wire):
            ex=BRepTools_WireExplorer(w,face);chain=[]
            while ex.More():
                e=ex.Current()
                flat=GCPnts_QuasiUniformDeflection(g.BRepAdaptor_Curve(e),.0001)
                require(flat.IsDone(),'BAD_WIRE_EDGE')
                pts=np.array([flat.Value(i).Coord() for i in range(1,flat.NbPoints()+1)])@np.array([u,n]).T
                if e.Orientation()==g.TopAbs_REVERSED:pts=pts[::-1]
                if chain:gaps.append(float(np.linalg.norm(chain[-1]-pts[0])))
                chain.extend(pts if not chain else pts[1:])
                ex.Next()
            require(len(chain)>2,'SHORT_WIRE')
            gaps.append(float(np.linalg.norm(chain[0]-chain[-1])))
            require(max(gaps)<.001,'OPEN_NATIVE_WIRE')
            chain[-1]=chain[0]
            if w.IsSame(exterior):outer=chain
            else:holes.append(chain)
        require(outer,'NO_EXTERIOR_WIRE')
        poly=sh.Polygon(outer,holes)
        require(poly.is_valid,'INVALID_WIRE')
        polys.append(poly)
    united=sh.union_all(polys)
    require(united.area>0 and abs(united.area-pr.Mass())<=max(.01,pr.Mass()*.0004),'WIRE_AREA')
    refs=grouped(section(solid,v,y,u,n,sag=.00025))
    proof=compare(refs,united.boundary,.01,'WIRE_INTERSECTION')
    proof.update(section_mm2=pr.Mass(),drawn_mm2=united.area,max_join_mm=max(gaps),method='BRep wires / independent plane intersection')
    rings=[dict(outer=np.asarray(p.exterior.coords),holes=[np.asarray(h.coords) for h in p.interiors]) for p in sh.get_parts(united)]
    return rings,proof

def machine(file):
    from derive14 import load,g,cut
    from OCP.BRepCheck import BRepCheck_Analyzer
    body,solids=load(file)
    require(BRepCheck_Analyzer(body).IsValid(),'INVALID_BREP')
    require(len(solids)<=28,'SPLIT_ASSEMBLY_FIRST')
    cyl=bores(body)
    box=np.array(g.bbox(body)).reshape((2,3))
    span=np.ptp(box,axis=0)
    options=[]
    for i,n in enumerate(np.eye(3)):
        longitudinal=max([k for k in range(3) if k!=i],key=lambda k:span[k])
        u=np.eye(3)[longitudinal];v=np.cross(n,u)
        frame=np.array([u,v,n])
        holes=features(cyl,frame)
        area=np.prod(np.delete(span,i))
        score=3*math.log(1+len(holes))+2*math.log(area/np.prod(sorted(span)[1:]))
        options.append((score,i,frame,holes))
    _,ix,frame,holes=max(options,key=lambda r:r[0])
    u,v,n=frame
    result=[projected(body,n,u,'FRONT'),projected(body,v,u,'TOP'),projected(body,u,-n,'RIGHT')]
    ext=bounds(result[0]['paths'])
    for q in result[:3]:
        axes=q['frame'][:2]
        expected=(box.mean(0)@axes.T)+np.array([-.5,.5])[:,None]*(np.abs(axes)@span)
        require(np.max(abs(bounds(q['paths'])-expected))<.01,'MISSING_EXTREME '+q['name'])
        q['exact_box']=expected
        if len(solids)==1:
            normal=q['frame'][2];horizontal=q['frame'][0]
            raw=projection(body,normal,horizontal,True,.001)
            ref=projection(body,normal,horizontal,True,.00035)
            face=grouped(q['paths'])
            # Visible outlines take precedence over coincident hidden lines.
            hidden=grouped([np.asarray(t.coords) for t in uncovered(raw,face,.003)])
            if not ref.is_empty:
                require(not uncovered(ref,sh.union_all([face,hidden]),.01),'MISSING_HIDDEN')
                if not hidden.is_empty:
                    require(not uncovered(hidden,ref,.01),'EXTRA_HIDDEN')
            q['hidden']=paths(hidden)
            q['proof']['hidden_source_mm']=ref.length
            q['proof']['hidden_drawn_mm']=hidden.length
    all_holes=[]
    if len(solids)==1:
        for _,axis,basis,rows in options:
            for record in rows:
                pt=np.array(record['uv'])@basis[:2]
                face=next(f for f in cyl if f['face']==record['faces'][0])
                pt[axis]=face['range'][0]
                other=pt.copy();other[axis]=face['range'][1]
                all_holes.append(dict(axis='XYZ'[axis],start_mm=pt,end_mm=other,
                      faces=record['faces'],diameter_mm=record['diameter'],span_mm=record['axial_span']))
    meta=dict(kind='machine',valid_brep=True,all_axial_faces=all_holes,solid_count=len(solids),box=box,faces=len(list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))),
              options=[dict(axis=i,score=s,features=len(h)) for s,i,a,h in options],front_axis=ix,holes=holes,components=[])
    if len(solids)==1:
        alternatives=[]
        for h in holes:
            level=h['uv'][1]
            if ext[0,1]+.02<level<ext[1,1]-.02:alternatives.append(level)
        ranked=sorted(Counter(alternatives),key=lambda h:(-alternatives.count(h),abs(h-ext[:,1].mean())))
        failed=[]
        for y in list(dict.fromkeys(ranked[:4]+[ext[:,1].mean(),ext[0,1]*.43+ext[1,1]*.57])):
            x0,x1=ext[:,0]+np.array([-1.,1.])
            plan=dict(kind='full',axes=frame.tolist(),path=[[x0,y],[x1,y]])
            try:
                rings,behind,proof=cut(solids[0],plan,background=False)
                require(len(rings)>0,'NO_MATERIAL')
                for ring in rings:
                    ring['outer']+=np.array([x0,0.])
                    ring['holes']=[p+[x0,0.] for p in ring['holes']]
                pp=[p for r in rings for p in [r['outer']]+r['holes']]
                result.append(dict(name='SECTION A-A',paths=pp,rings=rings,proof=proof))
                meta.update(section_y=y,section_rejections=failed)
                break
            except Exception as exc:failed.append(str(exc)[:150])
        if len(result)<4:
            for y in list(dict.fromkeys(ranked[:4]+[ext[:,1].mean(),ext[0,1]*.43+ext[1,1]*.57])):
                try:
                    rings,proof=wire_cut(solids[0],frame,y)
                    pp=[p for ring in rings for p in [ring['outer']]+ring['holes']]
                    result.append(dict(name='SECTION A-A',paths=pp,rings=rings,proof=proof))
                    meta.update(section_y=y,section_rejections=failed)
                    break
                except Exception as exc:failed.append(str(exc)[:120])
        require(len(result)==4,'NO_VERIFIED_CUT '+str(failed))
    else:
        result.append(projected(body,np.array([1.,-1.,.85])/np.linalg.norm([1.,-1.,.85]),np.array([1.,1.,0.])/math.sqrt(2),'AXONOMETRIC',False))
        for j,s in enumerate(solids):
            q=projected(s,n,u,'BODY '+str(j+1),False)
            meta['components'].append(dict(item=j+1,source_index=j+1,box=g.bbox(s),paths=q['paths'],proof=q['proof']))
    return result,meta

def building(file,level=None):
    from ifc_cut import extract
    from raw_views import elevations
    import ifcopenshell
    model=ifcopenshell.open(str(file))
    kinds=['IfcWall','IfcColumn','IfcWindow','IfcDoor','IfcStairFlight','IfcBeam','IfcSlab','IfcRoof','IfcMember','IfcPlate']
    resolved={}
    for kind in kinds:
        for element in model.by_type(kind):
            if element.Representation:continue
            children=[item for link in element.IsDecomposedBy for item in link.RelatedObjects]
            require(children and all(item.Representation and any(item.is_a(c) for c in kinds)
                                     for item in children),'UNREPRESENTED_OBJECT '+str(element.id()))
            resolved[element.id()]=[item.id() for item in children]
    def complete(stats):
        return not stats['failures'] and sum(stats['no_representation'].values())==len(resolved)
    floors=elevations(file)
    heights=[float(level)] if level is not None else [float(h+1200) for h in floors]
    planes=[dict(axis=2,level_mm=z,types=kinds) for z in heights]
    gs,stats=extract(file,planes,'mesh')
    require(complete(stats),'INCOMPLETE_GEOMETRY '+str(stats['no_representation'])+' '+str(stats['failures'][:1]))
    ix=max(range(len(gs)),key=lambda i:(len(stats['cut_ids'][i]),gs[i].length))
    require(not gs[ix].is_empty,'NO_PLAN')
    ext=np.array(gs[ix].bounds).reshape(2,2)
    # A vertical cutting plane, selected for coverage without moving the chosen level.
    trials=[dict(axis=1,level_mm=float(ext[0,1]+(ext[1,1]-ext[0,1])*q),types=kinds) for q in [.473,.312,.663]]
    preliminary,s=extract(file,trials,'mesh')
    def section_score(j):
        count=Counter(model.by_id(i).is_a() for i in s['cut_ids'][j])
        material=sum(q for t,q in count.items() if 'Wall' in t or t in ['IfcColumn','IfcSlab','IfcStairFlight','IfcDoor','IfcWindow'])
        return material>0,material,len(count),len(s['cut_ids'][j])
    order=sorted(range(3),key=section_score,reverse=True)
    selected=[planes[ix]]+[trials[j] for j in order if not preliminary[j].is_empty]
    require(len(selected)>=2,'NO_BUILDING_SECTION')
    clips=defaultdict(list)
    def callback(index,eid,edges):
        clips[index].append((eid,[np.asarray(g) for g in edges]))
    mesh,ms=extract(file,selected,'mesh',on_cut=callback)
    ref,bs=extract(file,selected,'solid')
    for st in [ms,bs]:
        require(complete(st),'INCOMPLETE_EVIDENCE '+str(st['failures'][:1]))
    results=[];rejections=[];records=[]
    for j,p in enumerate(selected):
        try:
            require(set(ms['cut_ids'][j])==set(bs['cut_ids'][j]),'COMPONENT_MISMATCH')
            proof=compare(ref[j],mesh[j],.05,'IFC '+str(j))
        except ValueError as e:
            if j==0:raise
            rejections.append(str(e));continue
        entities=[]
        for eid,edges in clips[j]:
            element=model.by_id(eid)
            entities.append(dict(id=eid,guid=element.GlobalId,kind=element.is_a(),bounds=bounds(edges)))
        proof.update(objects=len(entities),types=dict(Counter(a['kind'] for a in entities)))
        results.append(dict(name='PLAN' if j==0 else 'SECTION B-B',paths=paths(mesh[j]),proof=proof))
        records.append(dict(level_mm=p['level_mm'],axis=p['axis'],cut=entities))
        if len(results)==2:break
    require(len(results)==2,'NO_CROSS_VERIFIED_SECTION '+str(rejections)[:200])
    return results,dict(kind='ifc',schema=model.schema,represented_children=resolved,levels_mm=floors,planes=records,omitted_candidates=rejections,
                 inventory={k:len(model.by_type(k)) for k in kinds},source_mm=ms['source_unit_metres']*1000)

def floorplan(file):
    import ezdxf
    from unlinked import physical
    from outline_guard import _paths
    doc=ezdxf.readfile(file);f=physical(doc)
    layers=Counter();groups=defaultdict(list);ignored=Counter();ref=[];door=[];tags=[];data=[]
    for e in doc.modelspace():
        t=e.dxftype();d=e.dxf;layer=doc.layers.get(d.layer)
        require(not (layer.is_off() or layer.is_frozen() or not layer.dxf.plot or d.invisible),'UNCONFIRMED_LAYER '+d.layer)
        if t in ('TEXT','MTEXT','DIMENSION','HATCH'):
            ignored[t]+=1;continue
        require(t in ('LINE','ARC','CIRCLE','LWPOLYLINE'),'UNSUPPORTED_PLAN_OBJECT '+t)
        require(d.extrusion.isclose((0,0,1)) if d.hasattr('extrusion') else True,'PLAN_AXIS')
        require((t!='LWPOLYLINE' or (not e.has_width and not e.has_arc and abs(d.elevation)<1e-8)),'UNSUPPORTED_PLAN_POLYLINE')
        if t=='LINE':
            require(abs(d.start.z)+abs(d.end.z)<1e-8,'NOT_PLANAR')
            p=np.array([d.start,d.end])[:,:2]*f
        elif t=='LWPOLYLINE':
            p=np.asarray(e.get_points('xy'))*f
            if e.closed:p=np.vstack([p,p[0]])
        else:
            require(abs(d.center.z)<1e-8,'NOT_PLANAR')
            rr=d.radius*f;cc=np.array(d.center)[:2]*f
            a,b=(0.,360.) if t=='CIRCLE' else (d.start_angle,d.start_angle+(d.end_angle-d.start_angle)%360.)
            u=np.linspace(math.radians(a),math.radians(b),max(12,1+math.ceil(math.radians(b-a)*math.sqrt(rr/.04))))
            p=cc+np.c_[np.cos(u),np.sin(u)]*rr
            if t=='ARC' and 'DOOR' in d.layer.upper():door.append(dict(centre=cc,radius=rr,handle=d.handle))
        p=p[np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1.e-8]]
        require(len(p)>1,'DEGENERATE_INPUT '+d.handle)
        groups[d.layer].append(p);layers[d.layer]+=1
        data.append(dict(id=d.handle,kind=d.layer,bounds=bounds([p])))
        ref.extend(list(_paths(e,f,.01)))
    require(groups,'NO_DRAWABLE_GEOMETRY')
    a=grouped([p for t in groups.values() for p in t])
    proof=compare(sh.union_all(ref),a,.05,'PLAN_SOURCE')
    # Verify each original layer separately, including coincident content on different layers.
    parts=[];tags=[]
    for key,row in groups.items():
        parts.extend(row);tags.extend([key]*len(row))
    return [dict(name='PLAN',paths=parts,tags=tags,proof=proof)],dict(kind='dxf',layers=dict(layers),excluded=dict(ignored),
               door_swings=door,objects=data,source_mm=f)

def derive(file,level=None):
    file=Path(file)
    before=digest(file);t=file.suffix.lower()
    require(t in ('.ifc','.dxf','.step','.stp'),'EXPECTED_STEP_IFC_DXF')
    views,meta=building(file,level) if t=='.ifc' else floorplan(file) if t=='.dxf' else machine(file)
    require(before==digest(file),'SOURCE_CHANGED')
    meta.update(sha256=before)
    return views,meta
