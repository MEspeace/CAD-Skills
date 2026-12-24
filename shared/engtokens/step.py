"""STEP/XDE occurrence graph in mm. Preserve original file hash + local analytic witnesses. Never use a part name as the definition key."""
from pathlib import Path
import io,hashlib,re,math
from collections import Counter
import numpy as np
from OCP.XCAFDoc import XCAFDoc_DocumentTool,XCAFDoc_ShapeTool as S
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.collections import Sequence_TDF_Label
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_FACE,TopAbs_SOLID,TopAbs_EDGE,TopAbs_REVERSED
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from .core import require,new,add,file_hash,validate,digest

def sub(shape,kind):
    exp=TopExp_Explorer(shape,kind)
    while exp.More():
        yield exp.Current();exp.Next()
def name(label):
    attr=TDataStd_Name()
    return attr.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(),attr) else ''
def tag(label):
    seq=[]
    while not label.IsRoot():
        seq.append(str(label.Tag()));label=label.Father()
    return 'D'+'.'.join(reversed(seq))
def matrix(pose):
    m=np.eye(4)
    for i in range(3):
        for j in range(4):m[i,j]=pose.Value(i+1,j+1)
    r=m[:3,:3]
    require(np.isfinite(m).all() and np.max(abs(r.T@r-np.eye(3)))<1e-9 and abs(np.linalg.det(r)-1)<1e-9,'non-rigid occurrence')
    return m
def geometry(shape):
    buf=io.BytesIO();BRepTools.Write_s(shape,buf)
    faces=[];edges={};size=0
    for i,raw in enumerate(sub(shape,TopAbs_FACE),1):
        face=TopoDS.Face(raw);s=BRepAdaptor_Surface(face)
        kind=s.GetType().name.replace('GeomAbs_','')
        a=GProp_GProps();BRepGProp.SurfaceProperties_s(face,a)
        adjacent=[]
        for edge in sub(face,TopAbs_EDGE):
            hits=edges.setdefault(hash(edge),[])
            ident=next((k for old,k in hits if edge.IsSame(old)),None)
            if ident is None:
                size+=1;ident=size;hits.append((edge,size))
            adjacent.append(-ident if edge.Orientation()==TopAbs_REVERSED else ident)
        record=dict(index=i,surface=kind,area_mm2=a.Mass(),centroid_mm=list(a.CentreOfMass().Coord()),
                    edge_ids=adjacent,orientation=face.Orientation().name)
        if kind in ('Cylinder','Plane','Torus','Cone','Sphere'):
            srf=getattr(s,kind)()
            record['origin_mm']=list(srf.Location().Coord())
            if kind!='Sphere':record['axis']=list(srf.Axis().Direction().Coord())
            if kind in ('Cylinder','Sphere'):record['radius_mm']=srf.Radius()
            if kind=='Torus':record.update(minor_mm=srf.MinorRadius(),major_mm=srf.MajorRadius())
            if kind=='Cone':record.update(ref_radius_mm=srf.RefRadius(),semi_angle_deg=math.degrees(srf.SemiAngle()),raw_rad=repr(srf.SemiAngle()))
        faces.append(record)
    return dict(brep=hashlib.sha256(buf.getvalue()).hexdigest(),solid_count=sum(1 for x in sub(shape,TopAbs_SOLID)),
                edge_count=size,faces=faces)
def extract(path,project):
    path=Path(path);src=file_hash(path)
    doc=TDocStd_Document(TCollection_ExtendedString('BinXCAF'))
    reader=STEPCAFControl_Reader();reader.SetNameMode(True)
    require(reader.ReadFile(str(path))==IFSelect_RetDone,'STEP read')
    reader.Reader().SetSystemLengthUnit(1.0)
    require(reader.Transfer(doc),'STEP transfer')
    tool=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main());roots=Sequence_TDF_Label();tool.GetFreeShapes(roots)
    require(roots.Length()>0,'empty STEP')
    snap=new('step',project,dict(configuration='as imported',occt_length='mm',pose='XDE',role='geometry review'),{'step':src})
    local={};all_occ=[];used=set()
    def visit(part,link,path,parent,world,trail):
        ref=tag(part);inst='I'+path;assy=S.IsAssembly_s(part)
        require(ref not in trail and len(trail)<64 and len(all_occ)<100000,'recursive or large assembly')
        if ref not in local:
            obj=dict(name=name(part),configuration='STEP',definition_label=ref)
            if not assy:obj.update(geometry(S.GetShape_s(part)))
            local[ref]=obj
            add(snap,ref,'assembly' if assy else 'definition',obj)
        if link is None:pose=np.eye(4)
        else:pose=matrix(S.GetLocation_s(link).Transformation())
        position=world@pose
        add(snap,inst,'occurrence',dict(name=name(link) if link is not None else name(part),parent=parent,ref=ref,
             config='STEP',pose=pose[:3].ravel().tolist(),world=position[:3].ravel().tolist()),ref,*([parent] if parent else []))
        all_occ.append(inst)
        if assy:
            seq=Sequence_TDF_Label();S.GetComponents_s(part,seq)
            require(seq.Length()>0,'empty subassembly')
            for j in range(1,seq.Length()+1):
                edge=seq.Value(j);dest=TDF_Label()
                require(S.GetReferredShape_s(edge,dest),'unresolved occurrence')
                used.add(tag(edge));visit(dest,edge,path+'.'+str(j),inst,position,trail|{ref})
    for i in range(1,roots.Length()+1):visit(roots.Value(i),None,str(i),None,np.eye(4),set())
    # Count unique relationship records separately from expanded occurrence instances.
    raw=path.read_bytes()
    relation_count=len(re.findall(rb'\bNEXT_ASSEMBLY_USAGE_OCCURRENCE\s*\(',raw,re.I))
    require(len(used)==relation_count,'STEP occurrence count mismatch: '+str((len(used),relation_count)))
    total=sum(len(local[snap['nodes'][i]['data']['ref']].get('faces',[])) for i in all_occ)
    real=sum(sum(1 for _ in sub(S.GetShape_s(roots.Value(i)),TopAbs_FACE)) for i in range(1,roots.Length()+1))
    require(total==real and total>0,'STEP face census')
    # Preserve the original occurrence fields even if an importer maps multiple names to the same label.
    entries=re.findall(rb'#(\d+)\s*=\s*NEXT_ASSEMBLY_USAGE_OCCURRENCE\s*\((.*?)\)\s*;',raw,re.I|re.S)
    require(len(entries)==relation_count,'incomplete STEP original names')
    add(snap,'register','register',dict(roots=roots.Length(),face_count=total,source_relations=[
             dict(handle=key.decode('ascii'),source_text=value.decode('latin1')) for key,value in entries]),*all_occ)
    require(file_hash(path)==src,'source changed')
    validate(snap)
    return snap
