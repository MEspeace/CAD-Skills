"""Assembly instance trace and interface checks for CAD Skills."""
import math
from collections import defaultdict,Counter
import numpy as np
from draft_sources import require,projected

def definitions(file,parts):
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.XCAFDoc import XCAFDoc_DocumentTool as X, XCAFDoc_ShapeTool as T
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString,TCollection_AsciiString
    from OCP.TDF import TDF_Label,TDF_Tool
    from OCP.collections import Sequence_TDF_Label as Seq
    from OCP.TDataStd import TDataStd_Name
    from OCP.TopLoc import TopLoc_Location
    import mc_geo as g
    doc=TDocStd_Document(TCollection_ExtendedString('BinXCAF'))
    r=STEPCAFControl_Reader()
    require(r.ReadFile(str(file))==g.IFSelect_RetDone and r.Transfer(doc),'PRODUCT_READER')
    tool=X.ShapeTool_s(doc.Main());roots=Seq();tool.GetFreeShapes(roots)
    result=[]
    def tag(l):
        s=TCollection_AsciiString();TDF_Tool.Entry_s(l,s)
        return s.ToCString()
    def title(l):
        a=TDataStd_Name()
        return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(),a) else ''
    def dims(shape):
        pr=g.GProp_GProps();g.BRepGProp.VolumeProperties_s(shape,pr)
        return np.array([*g.bbox(shape),*pr.CentreOfMass().Coord(),pr.Mass()])
    def walk(l,loc,path):
        require(len(path)<32,'EXCESSIVE_NESTING')
        q=TDF_Label();pos=loc.Multiplied(T.GetLocation_s(l))
        here=path+[dict(label=tag(l),instance=title(l))]
        if T.GetReferredShape_s(l,q):l=q
        seq=Seq();T.GetComponents_s(l,seq,False)
        if seq.Length():
            for a in seq:walk(a,pos,here)
        else:
            body=T.GetShape_s(l).Located(pos)
            seq=list(g.sub(body,g.TopAbs_SOLID,g.TopoDS.Solid))
            for i,s in enumerate(seq,1):
                result.append(dict(product=tag(l),name=title(l),path=here,
                   subsolid=i,subsolid_count=len(seq),signature=dims(s)))
    for l in roots:walk(l,TopLoc_Location(),[])
    require(len(result)==len(parts),'INCOMPLETE_OCCURRENCES')
    used=set();linked=[];bydef={}
    for i,shape in enumerate(parts,1):
        d=dims(shape)
        candidates=[j for j,t in enumerate(result) if j not in used and
           np.allclose(d,t['signature'],atol=.00001,rtol=1e-8)]
        require(len(candidates)==1,'COINCIDENT_OR_AMBIGUOUS_BODY '+str(i))
        j=candidates[0];used.add(j);v=result[j]
        ref=(v['product'],v['subsolid'])
        if ref not in bydef:bydef[ref]='P'+str(len(bydef)+1).zfill(2)
        linked.append(dict(**v,item=i,code=bydef[ref]))
    return linked

def interfaces(parts):
    """Nearest solid distances, contact candidates and shared material. No fit assumptions."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    import mc_geo as g
    rows=[];tested=0
    for i,a in enumerate(parts):
        for j,b in enumerate(parts[i+1:],i+1):
            op=BRepExtrema_DistShapeShape(a,b)
            require(op.IsDone() and op.NbSolution()>0,'UNRESOLVED_DISTANCE')
            dist=float(op.Value())
            require(math.isfinite(dist),'DISTANCE_ERROR')
            row=dict(a=i+1,b=j+1,gap_mm=dist,
                     points_mm=[op.PointOnShape1(1).Coord(),op.PointOnShape2(1).Coord()],relation='separated')
            if dist<=1.e-5 or op.InnerSolution():
                tested+=1
                boolean=BRepAlgoAPI_Common(a,b)
                if boolean.IsDone():
                    pr=g.GProp_GProps()
                    g.BRepGProp.VolumeProperties_s(boolean.Shape(),pr)
                    v=abs(float(pr.Mass()))
                    require(math.isfinite(v),'COMMON_VOLUME_ERROR')
                    row.update(common_mm3=v,relation='overlap' if v>.0001 else 'touch candidate')
                else:row['relation']='needs review'
            rows.append(row)
    require(len(rows)==len(parts)*(len(parts)-1)//2,'MISSING_PAIR')
    return rows

def assembly_info(file,meta):
    from derive14 import load
    body,solids=load(file)
    defs=definitions(file,solids)
    require(len(defs)==len(meta['components']),'OCCURRENCE_COUNT')
    for item,part in zip(defs,meta['components']):
        require(item['item']==part['item'] and np.allclose(item['signature'][:6],part['box'],rtol=0,atol=.00001),'DRIFTED_COMPONENT')
    counts=Counter(t['code'] for t in defs)
    pairs=interfaces(solids)
    normal=np.array([1.,-1.,.85]);normal/=np.linalg.norm(normal)
    u=np.array([1.,1.,0.])/math.sqrt(2.)
    for s,c in zip(solids,meta['components']):
        c['iso']=projected(s,normal,u,'ITEM '+str(c['item']),False)
    return dict(occurrences=defs,quantities=dict(counts),pairs=pairs,
                contacts=dict(Counter(r['relation'] for r in pairs)),identity='XCAF definition and subsolid, not shape similarity')
