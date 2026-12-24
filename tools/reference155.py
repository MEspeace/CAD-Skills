"""Rebuild an analytic reference independently from the text job, before checking native exports."""
from pathlib import Path
import sys,math,json,hashlib,subprocess,tempfile
import numpy as np
from requirements155 import ROOT,require,read_jobs
sys.path.insert(0,str(ROOT/'sw/v154/tools'))
import silhouette as hlr
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir

def read(f):return json.loads(Path(f).read_text('utf-8-sig'))
def save(f,d):Path(f).write_text(json.dumps(d,ensure_ascii=False,indent=1,allow_nan=False,default=lambda t:t.tolist()),'utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def boolean(a,b,add=False):
    op=(BRepAlgoAPI_Fuse if add else BRepAlgoAPI_Cut)(a,b)
    require(op.IsDone(),'CSG_KERNEL_FAILED')
    result=op.Shape()
    require(BRepCheck_Analyzer(result).IsValid(),'INVALID_SOLID_RESULT')
    return result
def mass(s):
    pr=GProp_GProps();BRepGProp.VolumeProperties_s(s,pr,1e-9,True,False)
    require(math.isfinite(pr.Mass()),'NO_MASS')
    return abs(pr.Mass())
def rect(x,y,z1,z2):
    return BRepPrimAPI_MakeBox(gp_Pnt(-x/2,-y/2,z1),x,y,z2-z1).Shape()
def cyl(d,z1,z2,x=0.,y=0.):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z1),gp_Dir(0,0,1)),d/2,z2-z1).Shape()
def reference(kind,x):
    if kind=='shaft':
        v=cyl(x['collar'],0,x['stop'])
        v=boolean(v,cyl(x['shoulder'],x['stop'],x['reach']),True)
        v=boolean(v,cyl(x['journal'],x['reach'],x['length']),True)
        return boolean(v,cyl(x['bore'],-1,x['length']+1))
    z=x['thick'];h=z+x.get('rise',0.)
    if kind=='tray':
        v=boolean(rect(x['length'],x['width'],-z,0),rect(x['pocket_x'],x['pocket_y'],-x['pocket_z'],1))
    else:
        v=cyl(x['outer'],0,z) if kind=='flange' else rect(x['length'],x['width'],0,z)
        v=boolean(v,cyl(x['hub'],z,h),True)
    v=boolean(v,cyl(x['bore'],-h-1,h+1))
    if kind=='flange':
        points=[(x['pcd']*.5*math.sin(a*math.tau/x['count']),x['pcd']*.5*math.cos(a*math.tau/x['count'])) for a in range(x['count'])]
    else:points=[(sx*x['px']/2,sy*x['py']/2) for sx in (-1,1) for sy in (-1,1)]
    for a,b in points:
        v=boolean(v,cyl(x['mount'],-h-1,h+1,a,b))
        if kind=='adapter':v=boolean(v,cyl(x['counter'],-1,x['seat'],a,b))
    return v
def compare_solid(target,actual,expected_volume):
    reference_volume=mass(target);actual_volume=mass(actual)
    eps=max(.002,expected_volume*1e-7)
    require(abs(expected_volume-reference_volume)<eps,'REFERENCE_VOLUME')
    missing=mass(boolean(target,actual));extra=mass(boolean(actual,target))
    require(abs(actual_volume-expected_volume)<eps and missing<eps and extra<eps,'SOLID_DIFFERENCE '+str((actual_volume,missing,extra)))
    return dict(analytic_mm3=expected_volume,reference_mm3=reference_volume,actual_mm3=actual_volume,
                missing_mm3=missing,extra_mm3=extra,limit_mm3=eps)

def check_native(record,state,folder,persist=True):
    folder=Path(folder)
    model=read(folder/'model.json');views=read(folder/'views.json')
    require(model['sourceHash']==record['sourceHash'] and model['profile']==views['profile']==record['profile'],'WRONG_REVISION')
    require(model['projection']==views['projection']==record['projection'],'WRONG_ANGLE')
    require(model['fullyDefined'] and model['sketches']>0,'SKETCH_CONSTRAINT')
    require(views['part']==folder.name+'.SLDPRT','BROKEN_LINK')
    step=folder/(folder.name+'.step')
    actual,actual_volume=hlr.load(step);target=reference(record['family'],state['mm'])
    proof=compare_solid(target,actual,state['volume'])
    require(abs(actual_volume-model['volume'])<=proof['limit_mm3'],'NATIVE_VOLUME')
    result=dict(part=views['part'],profile=record['profile'],solid=proof,views=[],issues=[])
    drawing=folder/(folder.name+'.dxf')
    data=views['views'];require(len(data)==4 and sum(hlr.orthogonal(v) for v in data)==3,'VIEW_FRAME')
    try:
        vectors=hlr.decompose(drawing,data)
        for i,(v,drawn) in enumerate(zip(data,vectors)):
            if not hlr.orthogonal(v):continue
            ref=hlr.project(actual,v);q=hlr.compare(ref,drawn,v['mode'])
            result['views'].append(dict(index=i,orientation=v['orientation'],paths=[len(t) for t in drawn],comparison=q))
            if any(e[1] for e in q.values()):result['issues'].append('PROJECTION '+str(i))
    except Exception as e:result['issues'].append(str(e))
    result['files']={p.name:sha(p) for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ['.sldprt','.slddrw','.step','.dxf','.pdf']}
    require(len(result['files'])==5,'MISSING_EXPORT')
    if persist:save(folder/'reference.json',result)
    return result
if __name__=='__main__':
    for t in read(sys.argv[1]):
        for ix,s in enumerate(t['states']):
            b=Path(sys.argv[2])/(t['id']+('_B' if ix else '_A'))
            if not (b/'views.json').exists():continue
            v=check_native(t,s,b);print(b.name,v['solid']['actual_mm3'],v['issues'],flush=True)
