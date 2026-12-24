"""Curved face witnesses for parts and assemblies. Coordinates remain in the STEP world frame."""
import json,math,hashlib
from collections import Counter
from pathlib import Path

import ezdxf,numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Cylinder
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE,TopAbs_SOLID,TopAbs_IN,TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt,gp_Pnt2d,gp_Vec

from detail151 import table
from draft_sheet import Page
from native14 import digest
from sizecheck157 import verify_table

LABEL='SURFACE SAMPLES'
CAPACITY=17
HEADER=['SOLID','FACE','TYPE','X','Y','Z','NX','NY','NZ','TILT','AREA']
CODES={'Cone':'CONE','Sphere':'SPHERE','Torus':'TORUS','BSplineSurface':'B-SPLINE',
       'BezierSurface':'BEZIER','SurfaceOfRevolution':'REVOLVE','SurfaceOfExtrusion':'EXTRUDE','OffsetSurface':'OFFSET','OtherSurface':'OTHER'}

def need(ok,tag):
    if not ok:raise ValueError('SURFACE157_'+tag)

def _class(face,u,v):
    c=BRepClass_FaceClassifier();c.Perform(face,gp_Pnt2d(float(u),float(v)),1e-8)
    return c.State()==TopAbs_IN

def _pairs(face):
    # Search a bounded trim domain, then use actual face UV triangles for thin patches.
    a,b,c,d=BRepTools.UVBounds_s(face)
    for n in (1,3,5,9):
        for i in range(n):
            for j in range(n):
                yield a+(i+.5)*(b-a)/n,c+(j+.5)*(d-c)/n
    mesh=BRepMesh_IncrementalMesh(face,.01,False,.12,False)
    if not mesh.IsDone():return
    tri=BRep_Tool.Triangulation_s(face,TopLoc_Location())
    if tri is None or not tri.HasUVNodes():return
    for i in range(1,tri.NbTriangles()+1):
        yield np.mean([tri.UVNode(ix).Coord() for ix in tri.Triangle(i).Get()],axis=0)

def _witness(face,ad,solid_id,face_id,global_id):
    for u,v in _pairs(face):
        if not _class(face,u,v):continue
        props=BRepLProp_SLProps(ad,float(u),float(v),1,1e-10)
        if not props.IsNormalDefined():continue
        normal=np.array(props.Normal().Coord())
        if face.Orientation()==TopAbs_REVERSED:normal=-normal
        mass=GProp_GProps();BRepGProp.SurfaceProperties_s(face,mass)
        return dict(solid=solid_id,face=face_id,global_face=global_id,
                    type=ad.GetType().name.replace('GeomAbs_',''),uv=[float(u),float(v)],
                    point_mm=list(ad.Value(float(u),float(v)).Coord()),normal=normal.tolist(),
                    tilt_deg=math.degrees(math.acos(np.clip(normal[2],-1.,1.))),area_mm2=abs(mass.Mass()))
    raise ValueError('SURFACE157_NO_INTERIOR_SAMPLE '+str((solid_id,face_id)))

def _select(points):
    # Show one of each surface kind, then spread remaining rows across occurrences.
    seen=set();solids=set();chosen=[]
    ranked=sorted(points,key=lambda s:(-s['area_mm2'],s['global_face']))
    for field in ('type','solid','global_face'):
        for x in ranked:
            if len(chosen)==CAPACITY:break
            if x['global_face'] in seen:continue
            if field=='type' and x['type'] in {p['type'] for p in chosen}:continue
            if field=='solid' and x['solid'] in solids:continue
            chosen.append(x);solids.add(x['solid']);seen.add(x['global_face'])
    return sorted(chosen,key=lambda p:p['global_face'])

class SurfacePage(Page):
    def build(self,folder):
        result=super().build(folder)
        with (Path(folder)/'surface-points.json').open('x',encoding='utf8') as f:
            json.dump(self.meta,f,ensure_ascii=False,allow_nan=False,indent=1)
        return result

def pages(step,key,title,start=2):
    from derive14 import load,g
    step=Path(step)
    _,solids=load(step)
    points=[];idx=0
    for si,solid in enumerate(solids,1):
        for fi,face in enumerate(g.sub(solid,g.TopAbs_FACE,g.TopoDS.Face),1):
            idx+=1
            ad=BRepAdaptor_Surface(face)
            if ad.GetType() in (GeomAbs_Plane,GeomAbs_Cylinder):continue
            points.append(_witness(face,ad,si,fi,idx))
    selected=_select(points)
    info=dict(sha256=digest(step),solids=len(solids),faces=len(points),total_faces=idx,
              types=dict(Counter(p['type'] for p in points)),samples=points,shown=len(selected),
              selected=[p['global_face'] for p in selected],pages=int(bool(points)),approved=False)
    if not points:return [],info
    p=SurfacePage(key,title,1.,info,LABEL,start)
    for e in p.entities:
        if e.get('value','').startswith('REV   '):e['value']='REV   1.5.7'
    p.notes=[('REV   1.5.7' if tag.startswith('REV   ') else tag) for tag in p.notes]
    p.text(32,257,'WORLD XYZ   /   UNIT NORMAL   /   TILT FROM POSITIVE Z IN DEGREES')
    def fmt(v,places=5):
        x=f'{v:.{places}f}'.rstrip('0').rstrip('.')
        if x=='-0':x='0'
        return x.replace('.',',') if key=='DE-M' else x
    rows=[]
    for q in selected:
        rows.append([str(q['solid']),str(q['face']),CODES.get(q['type'],'OTHER'),
                     *[fmt(v/p.factor) for v in q['point_mm']],*[fmt(v) for v in q['normal']],
                     fmt(q['tilt_deg'],3),fmt(q['area_mm2']/p.factor**2,5)])
        p.items.append(q)
    table(p,'CURVED FACE SAMPLES   /   '+p.unit.upper()+'   /   AREA '+p.unit.upper()+'2',HEADER,rows,
          [24,24,39,38,38,38,33,33,33,31,42],31,249)
    p.text(32,62,'SHOWN  '+str(len(rows))+'   /   '+str(len(points))+'   CURVED FACES      /      '+str(len(solids))+' SOLIDS      /      FULL LIST IN SURFACE-POINTS.JSON')
    p.text(32,46,'FACE INDEX WITHIN SOLID   /   EXCLUDES PLANES AND CYLINDERS   /   SAMPLES DO NOT DEFINE SURFACE TOLERANCE',2.8)
    return [p],info

def _enumerate(shape,kind,converter):
    it=TopExp_Explorer(shape,kind)
    while it.More():
        yield converter(it.Current());it.Next()

def check(step,key,folders):
    """Analytic point/normal evaluation and point-to-trimmed-face distances. No proof manifest."""
    step=Path(step);folders=list(map(Path,folders))
    reader=STEPControl_Reader()
    need(reader.ReadFile(str(step))==IFSelect_RetDone and reader.TransferRoots()>0,'SOURCE')
    expected={};count=0
    bodies=list(_enumerate(reader.OneShape(),TopAbs_SOLID,TopoDS.Solid))
    need(bodies,'NO_SOLIDS')
    for s,body in enumerate(bodies,1):
        for j,face in enumerate(_enumerate(body,TopAbs_FACE,TopoDS.Face),1):
            count+=1
            t=BRepAdaptor_Surface(face).GetType()
            if t not in (GeomAbs_Plane,GeomAbs_Cylinder):expected[s,j]=(count,face,t.name.replace('GeomAbs_',''))
    need(len(folders)==int(bool(expected)),'PAGE_COUNT')
    source=hashlib.sha256(step.read_bytes()).hexdigest()
    if not expected:return dict(pages=0,faces=0,types={},shown=0,solids=len(bodies),source_sha256=source,approved=False)
    root=folders[0];loc=root/'native'
    report=json.loads((root/'surface-points.json').read_text('utf-8-sig'))
    need(report['sha256']==source and report['faces']==len(expected) and report['total_faces']==count
         and report['solids']==len(bodies) and not report['approved'] and report['pages']==1,'SAMPLE_SOURCE')
    actual={};maxerr=0.;angular=0.
    for q in report['samples']:
        ident=(q['solid'],q['face'])
        need(ident in expected and ident not in actual,'FACE_OWNERSHIP')
        serial,face,kind=expected[ident]
        need(kind==q['type'] and serial==q['global_face'],'FACE_TYPE_OR_INSTANCE')
        uv=q['uv'];p=gp_Pnt();a=gp_Vec();b=gp_Vec()
        # Use the located geometric surface, not the drawing adaptor's local frame.
        BRep_Tool.Surface_s(face).D1(*uv,p,a,b)
        w=np.cross(a.Coord(),b.Coord())
        need(np.linalg.norm(w)>1.e-12 and _class(face,*uv),'TRIM_DOMAIN')
        w=w/np.linalg.norm(w)
        if face.Orientation()==TopAbs_REVERSED:w=-w
        delta=float(np.linalg.norm(np.array(p.Coord())-q['point_mm']))
        tilt=math.degrees(math.atan2(math.hypot(w[0],w[1]),w[2]))
        angle=abs(tilt-q['tilt_deg'])
        need(delta<1e-7 and np.linalg.norm(w-q['normal'])<1e-7 and angle<1e-5,'POINT_OR_NORMAL')
        mass=GProp_GProps();BRepGProp.SurfaceProperties_s(face,mass)
        need(abs(abs(mass.Mass())-q['area_mm2'])<=max(1e-8,1e-10*abs(mass.Mass())),'AREA')
        maxerr=max(maxerr,delta);angular=max(angular,angle);actual[ident]=q
    kinds=dict(Counter(k for _,_,k in expected.values()))
    need(set(expected)==set(actual) and report['types']==kinds,'COVERAGE')
    doc=ezdxf.readfile(loc/'readback.dxf');f=25.4 if key=='US-M' else 1.
    need(doc.units==(1 if f>1 else 4),'UNITS')
    labels=[e.dxf.text for e in doc.modelspace().query('TEXT')]
    need(LABEL in labels and key+'    /    '+('IN' if f>1 else 'MM') in labels and
         any(x.startswith('SOURCE   '+source[:12].upper()) for x in labels),'SHEET_ID')
    tables=[x['rows'] for x in json.loads((loc/'measured.json').read_text('utf-8-sig')) if x['kind']=='TABLE']
    need(len(tables)==1,'TABLE')
    tab=tables[0];verify_table(doc,tab)
    need(tab[1]==HEADER and tab[0][0]=='CURVED FACE SAMPLES   /   '+('IN   /   AREA IN2' if f>1 else 'MM   /   AREA MM2'),'HEADER')
    need(len(tab)-2==min(CAPACITY,len(expected))==report['shown'],'ROW_COUNT')
    chosen=[];maxgap=0.
    for row in tab[2:]:
        need(len(row)==len(HEADER),'ROW')
        ij=int(row[0]),int(row[1]);need(ij in expected,'INDEX')
        serial,face,kind=expected[ij];ref=actual[ij];chosen.append(serial)
        need(row[2]==CODES.get(kind,'OTHER'),'TABLE_TYPE')
        values=np.array([float(x.replace(',','.')) for x in row[3:]])
        target=np.array([*[v/f for v in ref['point_mm']],*ref['normal'],ref['tilt_deg'],ref['area_mm2']/f**2])
        need(np.all(abs(values-target)<np.array([.00000501]*6+[.0005001,.00000501])),'READBACK_NUMBERS')
        distance=BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*(values[:3]*f))).Vertex(),face)
        need(distance.IsDone() and distance.Value()<.000009*f+.000001,'TRIMMED_FACE_DISTANCE')
        maxgap=max(maxgap,distance.Value())
    need(chosen==report['selected'] and len(set(chosen))==len(chosen),'SAMPLE_IDENTITY')
    need({x['type'] for x in actual.values() if x['global_face'] in chosen}==set(kinds),'DISPLAY_TYPE_COVERAGE')
    return dict(pages=1,faces=len(expected),types=kinds,shown=len(chosen),solids=len(bodies),
                max_point_error_mm=maxerr,max_tilt_error_deg=angular,max_print_distance_mm=maxgap,
                source_sha256=source,approved=False)
