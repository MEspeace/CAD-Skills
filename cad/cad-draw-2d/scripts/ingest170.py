"""Freeze an imported model. Round-trip the B-rep before generating any view."""
from pathlib import Path
from collections import Counter
import numpy as np
from OCP.TopoDS import TopoDS_Shape
from OCP.BRep import BRep_Builder
from OCP.BRepTools import BRepTools
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from derive14 import g
from draft_sources import require
from draft154 import save
from native14 import read,digest


def measure(s):
    require(BRepCheck_Analyzer(s).IsValid(),'INVALID_SOLID')
    m=GProp_GProps();BRepGProp.VolumeProperties_s(s,m,1.e-8,True,False)
    require(m.Mass()>1.e-8,'EMPTY_BODY')
    kinds=Counter(g.BRepAdaptor_Surface(f).GetType().name for f in g.sub(s,g.TopAbs_FACE,g.TopoDS.Face))
    return dict(kinds=dict(kinds),mm3=m.Mass(),centre=list(m.CentreOfMass().Coord()),
                edges=len(list(g.sub(s,g.TopAbs_EDGE,g.TopoDS.Edge))),bbox=list(map(float,g.bbox(s))))


def compare(a,b):
    require(len(a)==len(b)>0,'BODY_COUNT')
    for i,(x,y) in enumerate(zip(a,b),1):
        require(x['kinds']==y['kinds'] and x['edges']==y['edges'],'TOPOLOGY '+str(i))
        for k in ['mm3','centre','bbox']:
            require(np.allclose(x[k],y[k],rtol=1.e-8,atol=2.e-6),'MODEL_'+k+' '+str(i))


def reload_shape(file):
    obj=TopoDS_Shape()
    require(BRepTools.Read_s(obj,str(Path(file).resolve()),BRep_Builder()),'BREP_READ')
    solids=list(g.sub(obj,g.TopAbs_SOLID,g.TopoDS.Solid))
    return obj,solids,[measure(s) for s in solids]


def reopen(source,step,out):
    original,solids,_,_,meta=source
    require(digest(step)==meta['sha256'],'MODEL_CHANGED')
    ref=[measure(s) for s in solids]
    model=Path(out)/'geometry.brep'
    require(not model.exists(),'FRESH_BREP')
    require(BRepTools.Write_s(original,str(model.resolve())),'BREP_WRITE')
    obj,parts,seen=reload_shape(model)
    compare(ref,seen)
    boxes=np.array([z['bbox'] for z in seen]).reshape(-1,2,3)
    lo,hi=boxes[:,0].min(0),boxes[:,1].max(0)
    save(Path(out)/'model.json',dict(sha256=meta['sha256'],brep=digest(model),bodies=seen,
         scope='IMPORTED_GEOMETRY',history=False,units='mm',approved=False))
    return obj,parts,boxes,np.array([lo,hi]),dict(meta,boxes=boxes,box=np.array([lo,hi]))


def verify(step,out):
    from model157 import inventory
    record=read(out/'model.json');model=out/'geometry.brep'
    require(digest(step)==record['sha256'] and digest(model)==record['brep'],'STALE_MODEL')
    src=inventory(step);_,parts,seen=reload_shape(model)
    compare([measure(s) for s in src[1]],seen);compare(record['bodies'],seen)
    return dict(solids=len(parts),status='REVIEW',history=False,approved=False)
