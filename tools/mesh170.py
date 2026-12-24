"""Tessellate actual solids for the offline local review page. Mesh is never evidence."""
import sys,json
from pathlib import Path
from corpus170 import CASES
from derive14 import load,g
import numpy as np
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location

def mesh(src,dst):
    shape,parts=load(src)
    BRepMesh_IncrementalMesh(shape,.055,False,.24,True)
    out=[]
    for i,body in enumerate(parts):
        for face in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face):
            loc=TopLoc_Location()
            t=BRep_Tool.Triangulation_s(face,loc)
            if t is None:continue
            pts=np.array([t.Node(j+1).Transformed(loc.Transformation()).Coord() for j in range(t.NbNodes())])
            ix=np.array([t.Triangle(j+1).Get() for j in range(t.NbTriangles())],int).reshape(-1,3)-1
            if face.Orientation()==g.TopAbs_REVERSED:ix=ix[:,::-1]
            xyz=pts[ix]
            n=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
            n=n/np.maximum(1e-20,np.linalg.norm(n,axis=1))[:,None]
            out.append(np.hstack((xyz.reshape(-1,3),np.repeat(n,3,axis=0),np.full((len(n)*3,1),i%6))))
    a=np.vstack(out)
    xyz=a[:,:3];xyz-=.5*(xyz.min(0)+xyz.max(0));xyz*=1.78/np.max(np.linalg.norm(xyz,axis=1))
    import base64
    dst.write_text("window.meshData='"+base64.b64encode(a.astype('<f4').tobytes()).decode()+"';",'ascii')
    print(dst.stem,len(a)//3,flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1]);out=Path(sys.argv[2])/'mesh';out.mkdir(exist_ok=True,parents=True)
    for k,pair in CASES.items():
        mesh(h/'good'/k/'plate.step',out/(k+'.js'))
        for id in pair:mesh(h/'fresh/samples'/(id+'.step'),out/(id+'.js'))
