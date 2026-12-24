"""Bounded hierarchical audit tokens. IDs are local to a frozen artifact, never persistent face IDs across revisions."""
import json,hashlib,math
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from native14 import digest,read
from OCP.TopAbs import TopAbs_VERTEX,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from derive14 import g,load
from audit156 import poly,on

def require(ok,msg):
    if not ok:raise ValueError(msg)

def dump(o):
    return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False,
        default=lambda v:v.tolist() if hasattr(v,'tolist') else str(v))
def hashjson(o):return hashlib.sha256(dump(o).encode('utf8')).hexdigest()
def save(p,o):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name(p.name+'.tmp');tmp.write_text(dump(o),'utf8');tmp.replace(p)

class Index:
    def __init__(self):self.buckets=defaultdict(list);self.data={}
    def token(self,raw,prefix):
        arr=self.buckets[hash(raw)]
        for id_,item in arr:
            if raw.IsSame(item):return id_
        key=prefix+str(len(self.data)+1)
        self.data[key]=raw;arr.append((key,raw))
        return key

def tokenize_model(step):
    shape,parts=load(step)
    level1={};level2={};level3={};detail={};grp=defaultdict(list);touch=defaultdict(list)
    seen=Counter()
    for i,body in enumerate(parts,1):
        idb='B'+str(i)
        m=GProp_GProps();BRepGProp.VolumeProperties_s(body,m)
        level1[idb]=dict(box=g.bbox(body),volume=m.Mass(),center=m.CentreOfMass().Coord(),groups=[])
        idx=Index()
        for j,face in enumerate(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face),1):
            tag=idb+'.F'+str(j)
            a=g.BRepAdaptor_Surface(face);kind=a.GetType().name.replace('GeomAbs_','')
            prop=GProp_GProps();BRepGProp.SurfaceProperties_s(face,prop)
            record=dict(surface=kind,area=prop.Mass(),center=prop.CentreOfMass().Coord(),box=g.bbox(face))
            if kind in ('Cylinder','Cone','Plane','Torus'):
                ref=getattr(a,kind)()
                record.update(axis=ref.Axis().Direction().Coord(),location=ref.Location().Coord())
                if kind=='Cylinder':record.update(radius=ref.Radius(),reversed=face.Orientation()==TopAbs_REVERSED)
                if kind=='Cone':record.update(semi_angle=ref.SemiAngle())
            edges=[idx.token(e,idb+'.E') for e in g.sub(face,g.TopAbs_EDGE,g.TopoDS.Edge)]
            for x in set(edges):touch[x].append(tag)
            key=idb+'.'+kind
            grp[key].append(tag);level3[tag]=dict(parent=key,edges=edges,witness=tag)
            detail[tag]=record;seen['faces']+=1
        vertices=Index()
        for key,e in idx.data.items():
            pts=[vertices.token(v,idb+'.P') for v in g.sub(e,TopAbs_VERTEX,TopoDS.Vertex)]
            level3[key]=dict(faces=touch[key],vertices=pts,witness=key)
            if BRep_Tool.Degenerated_s(e):detail[key]=dict(curve='degenerate')
            else:
                c=g.BRepAdaptor_Curve(e)
                detail[key]=dict(curve=c.GetType().name.replace('GeomAbs_',''),box=g.bbox(e),
                    samples=[c.Value(float(t)).Coord() for t in np.linspace(c.FirstParameter(),c.LastParameter(),5)])
        for key,v in vertices.data.items():
            level3[key]=dict(witness=key);detail[key]=dict(point=BRep_Tool.Pnt_s(v).Coord())
        seen['edges']+=len(idx.data);seen['vertices']+=len(vertices.data)
        # A second walk starts from the body (not the preceding face-to-edge graph).
        for kind,cast,names in [(g.TopAbs_EDGE,g.TopoDS.Edge,idx),(TopAbs_VERTEX,TopoDS.Vertex,vertices)]:
            old=len(names.data)
            keys={names.token(x,'?') for x in g.sub(body,kind,cast)}
            require(old==len(names.data)==len(keys),'ORPHAN_TOPOLOGY')
    for key,members in grp.items():
        b=key.split('.')[0];level1[b]['groups'].append(key)
        level2[key]=dict(parent=b,members=members)
    require(seen['faces']==sum(1 for _ in g.sub(shape,g.TopAbs_FACE,g.TopoDS.Face)),'FREE_FACE')
    require(len(level3)==len(detail)==sum(seen.values()),'MODEL_CENSUS')
    return dict(version=4,source=digest(step),units='mm',counts=dict(seen,solids=len(parts)),L1=level1,L2=level2,L3=level3,L4=detail)

def drawing(doc,records):
    raw=[r for r in records if r['kind']=='CENSUS'];native={a['id']:a for a in raw}
    measures={r['id']:r for r in records if r['kind']!='CENSUS'}
    handles={};layers=defaultdict(list);detail={};issues=[]
    for e in doc.modelspace():
        d=e.dxf;id_=d.handle;k=e.dxftype();layer=d.layer
        require(id_ not in handles,'DUP_HANDLE')
        c=native.get(id_,{});expected={'LWPOLYLINE':'LWPOLYLINE','ACAD_TABLE':'ACAD_TABLE'}.get(k,k)
        if k=='ACAD_TABLE':
            # ezdxf table adapters may default the layer to 0. Read native group code 8.
            layer,=[tag.value for tag in e.xtags.subclasses[1] if tag.code==8]
        if c.get('entity')!=expected or c.get('layer')!=layer:issues.append('IDENTITY:'+id_)
        if not c.get('visible') or not on(doc,e):issues.append('VISIBILITY:'+id_)
        if k not in ('LINE','LWPOLYLINE','TEXT','DIMENSION','ACAD_TABLE','HATCH'):issues.append('UNSUPPORTED:'+id_)
        if k in ('TEXT','DIMENSION','ACAD_TABLE') and id_ not in measures:issues.append('UNMEASURED:'+id_)
        row=dict(type=k,layer=layer,witness=id_)
        handles[id_]=row;layers[layer].append(id_)
        w=dict(native=c,measured=measures.get(id_))
        if k=='LINE':w['path']=poly(e)
        if k=='LWPOLYLINE':w.update(path=list(e.get_points()),closed=e.closed)
        if k=='HATCH':w['loops']=[list(x.vertices) for x in e.paths]
        if k=='DIMENSION':w.update(anchors=[list(d.defpoint2),list(d.defpoint3)],raw=d.text)
        if k=='TEXT':w.update(text=d.text,at=list(d.insert))
        detail[id_]=w
    require(len(raw)==len(native)==len(handles) and native.keys()==handles.keys(),'DWG_DXF_HANDLE_SET')
    require(set(measures)<=set(handles),'ORPHAN_MEASURE')
    return dict(L1=dict(views=['V01','V02','V03','V04'],layers=sorted(layers)),L2=dict(layers),
          L3=handles,L4=detail,issues=issues,counts=dict(entities=len(handles),native=len(raw),
          measured=len(measures),kinds=dict(Counter(e['type'] for e in handles.values()))))
