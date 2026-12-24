"""Independent OCC oracle for a nested pin, plate and sleeve assembly. All distances in mm."""
from pathlib import Path
import sys,itertools,math,hashlib,json
import numpy as np
import shapely as sh
import ezdxf
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'sw/v154/tools'))
sys.path.insert(1,str(ROOT/'sw/v157'))
from recover import match,each,measure,bounds
from silhouette import decompose,project,compare,check,read,sha,gaps
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Common
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.TopAbs import TopAbs_SOLID
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.BRepCheck import BRepCheck_Analyzer


def cylinder(x,y,z,d,length):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),d/2,length).Shape()


def minus(a,b):
    op=BRepAlgoAPI_Cut(a,b)
    check(op.IsDone(),'BOOLEAN')
    return op.Shape()


def compound(shapes):
    body=TopoDS_Compound();builder=BRep_Builder();builder.MakeCompound(body)
    for item in shapes:builder.Add(body,item)
    return body


def reference(spec,pitch,pin=None):
    d=spec['design']
    delta=pitch-d['x_pitch_mm'][0]
    xy=list(itertools.product([-pitch/2,pitch/2],[-d['y_pitch_mm']/2,d['y_pitch_mm']/2]))
    result=[]
    for name,(width,height,thick,bore,z) in d['plate_LWH_bore_z'].items():
        box=BRepPrimAPI_MakeBox(gp_Pnt(-width/2,-height/2,z),width,height,thick).Shape()
        for x,y in xy:box=minus(box,cylinder(x,y,z-1,d['fastener_hole_mm'],thick+2))
        if name=='Block':bore+=d['delta_bore_per_pitch']*delta
        if bore:box=minus(box,cylinder(0,0,z-1,bore,thick+2))
        result.append((name,box,(0,0,z),0))
    for name,(od,inner,height,z) in d['rod_OD_ID_length_z'].items():
        nested=name in ['Bush','Stem']
        for k,(x,y) in enumerate([(0,0)] if nested else xy):
            diameter=od
            if name=='Bush':diameter+=d['delta_bore_per_pitch']*delta
            if name=='Stem':diameter+=d['delta_stem_per_pitch']*delta
            if pin and name=='Pin':diameter=pin
            shape=cylinder(x,y,z,diameter,height)
            if inner:shape=minus(shape,cylinder(x,y,z-1,inner,height+2))
            result.append((name,shape,(x,y,z),1 if nested else k))
    return result


def shape_views(members,spec,views):
    top=max(bounds(e)[1,2] for _,e,_,_ in members)
    mask=cylinder(0,0,top-spec['depth'],2*spec['design']['window_radius_mm'],spec['depth']+2)
    uncut=compound([e for name,e,_,_ in members])
    local=compound([minus(e,mask) for name,e,_,_ in members])
    return [project(body,v) for body,v in zip([local,uncut,uncut],views)]


def interference(bodies):
    envelopes=[bounds(b) for b in bodies]
    errors=[]
    for i,j in itertools.combinations(range(len(bodies)),2):
        a,b=envelopes[i],envelopes[j]
        if min(np.minimum(a[1],b[1])-np.maximum(a[0],b[0]))<1e-5:continue
        op=BRepAlgoAPI_Common(bodies[i],bodies[j])
        check(op.IsDone(),'INTERSECTION')
        volume=measure(op.Shape())
        if volume>1e-5:errors.append([i,j,volume])
    return errors


def read_step(p):
    reader=STEPControl_Reader()
    check(reader.ReadFile(str(p))==IFSelect_RetDone and reader.TransferRoots()>0,'STEP_TRANSFER')
    solids=list(each(reader.OneShape(),TopAbs_SOLID))
    check(len(solids)==13 and all(BRepCheck_Analyzer(s).IsValid() for s in solids),'SOLIDS')
    return solids


def verify_solids(members,bodies):
    expected=sum(measure(row[1]) for row in members)
    errors=[]
    candidates=list(bodies)
    for key,shape,xyz,spin in members:
        opts=[i for i,p in enumerate(candidates) if np.max(abs(bounds(shape)-bounds(p)))<.0005]
        check(len(opts)==1,'OCCURRENCE_GEOMETRY '+key+' '+str(xyz))
        errors.extend(match(shape,candidates.pop(opts[0])))
    check(not candidates,'EXTRA_MEMBER')
    check(not interference(bodies),'INTERFERENCE')
    return expected,max(errors)


if __name__=='__main__':
    home=Path(sys.argv[1]);job=read(Path(sys.argv[2]))[0]
    row=read(home/'views.json');doc=ezdxf.readfile(home/'sheet.dxf')
    paths=decompose(doc,row['views'])
    ref=shape_views(reference(job,90),job,row['views'])
    for i in range(3):print(i,compare(ref[i],paths[i],2))
    if (home/'assembly.step').exists():print(verify_solids(reference(job,90),read_step(home/'assembly.step')))
