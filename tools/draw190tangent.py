"""Optional tangent-edge study. Preserve the original A2 and make a separate, labelled DWG."""
from pathlib import Path
import sys,json,subprocess,shutil
import ezdxf,numpy as np,shapely as sh
from native14 import read,write,digest,backend
from derive14 import g
from model157 import inventory,single_strokes
from audit156 import poly
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_Rg1Line,HLRBRep_Sharp
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

def classes(body,v):
    frame=np.asarray(v['frame']);u,_,n=frame
    p=HLRBRep_Algo();p.Add(body);p.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*n),gp_Dir(*u))));p.Update();p.Hide()
    src=HLRBRep_HLRToShape(p)
    for kind,tag in ((HLRBRep_Rg1Line,'tangency'),(HLRBRep_Sharp,'sharp')):
        shape=src.CompoundOfEdges(kind,True,True)
        if shape.IsNull():continue
        for i,e in enumerate(g.sub(shape,g.TopAbs_EDGE,g.TopoDS.Edge)):
            curve=g.BRepAdaptor_Curve(e);flat=GCPnts_QuasiUniformDeflection(curve,.0003)
            if not flat.IsDone():raise RuntimeError('TANGENT_UNRESOLVED')
            if flat.NbPoints()<2:continue
            xyz=np.array([flat.Value(j).Coord() for j in range(1,flat.NbPoints()+1)])
            points=(xyz@frame[:2].T*v['scale']+v['origin_mm'])/v['mm_per_unit']
            if np.ptp(points,0).max()>.0001:yield tag,i,points,xyz,curve.GetType().name

def render(h):
    home=h/'cases/C5E5995A2';d=h/'tangent'
    d.mkdir(exist_ok=False)
    plan=read(h/'base/GKC5931/native-plan.json');job=read(home/'contract.json')
    before={q:digest(home/'native'/q) for q in ['sheet.pdf','sheet.dwg','readback.dxf','measured.json']}
    body=inventory(home/'model.step')[0]
    v=job['views'][3];doc=ezdxf.readfile(home/'native/readback.dxf');m=doc.modelspace()
    doc.layers.add('TANGENCY',color=7,linetype='Continuous',lineweight=13)
    K=job['scale']/job['mm_per_unit']
    tile=sh.LineString([[368,98],[313,237]])
    visible=sh.union_all([sh.LineString(poly(e)) for e in m if e.dxf.layer==v['layer']])
    added=[];evidence=[]
    for tag,i,pts,xyz,typ in classes(body,v):
        xy=pts/K*[2436/594,-1723/420]+[-585,1723-1084]
        p=sh.LineString(pts)
        if sh.LineString(xy).distance(tile)<5:
            evidence.append(dict(kind=tag,id=i,type=typ,ends_xyz=xyz[[0,-1]].tolist(),pixels=xy[[0,-1]].tolist(),
                                 distance_px=sh.LineString(xy).length,overlap_mm=p.intersection(visible.buffer(.001)).length))
        if tag!='tangency' or p.difference(visible.buffer(.001)).length<.0001:continue
        x,y=pts.T;l,b,r,t=v['clip_mm']
        assert x.min()/K>=l and x.max()/K<=r and y.min()/K>=b and y.max()/K<=t
        at=dict(layer='TANGENCY')
        ent=m.add_line(*pts,dxfattribs=at) if len(pts)==2 else m.add_lwpolyline(pts,dxfattribs=at)
        added.append(ent.dxf.handle)
    assert evidence and added
    m.add_text('AUXILIARY STUDY   /   V04 WITH TANGENT EDGES',height=3.5*K,dxfattribs=dict(style='LAT190',layer='TEXT')).set_placement((185*K,401*K))
    target=d/'study.dxf';doc.saveas(target)
    rows=backend(target,d/'native',plan,h/'bin/CadReview14.dll')
    after=ezdxf.readfile(d/'native/readback.dxf');other=ezdxf.readfile(home/'native/readback.dxf')
    prior={e.dxf.handle for e in other.modelspace()}
    assert {e.dxf.handle for e in after.modelspace() if e.dxf.layer=='TANGENCY'}==set(added)
    assert all(np.allclose(poly(e),poly(after.entitydb[e.dxf.handle]),rtol=0,atol=1.e-6) for e in other.modelspace() if e.dxf.layer.startswith('V'))
    assert len(after.modelspace())==len(prior)+len(added)+1
    assert all(digest(home/'native'/k)==v0 for k,v0 in before.items())
    assert [r['values'] for r in rows if r['kind']=='DIM']==[r['values'] for r in read(home/'native/measured.json') if r['kind']=='DIM']
    write(d/'result.json',dict(case='C5E5995A2',source=before,added=added,tile_evidence=evidence,approved=False))
    shutil.copyfile(d/'native/sheet.pdf',h/'EN-tangency.pdf')
    print(len(added),'visible tangent traces',len(prior),'original entities',len(evidence),'witnesses')
if __name__=='__main__':render(Path(sys.argv[1]))
