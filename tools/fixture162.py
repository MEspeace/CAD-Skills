"""Generate deterministic, non-intersecting three-direction block fixtures for local review."""
from __future__ import annotations
import argparse,copy,json
import math
from pathlib import Path
import sys
import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from native14 import read,digest
from draft154 import save
from draft_sources import require
from derive14 import load
from draft157 import build,finish
import size159,sizecheck159

# Each operation uses axis, the two remaining world coordinates in XYZ
# order, diameter, entry face, blind depth or None, optional (diameter,depth).
CASES={
 'TriCN':('CN-M','first',1.,[176.,110.,56.],[
  ('Z',26.,22.,10.,'+',None,(18.,6.)),
  ('Z',82.,81.,14.,'+',None,None),
  ('Z',146.,34.,12.,'+',None,(22.,8.)),
  ('Z',130.,90.,10.,'+',29.,None),
  ('X',56.,13.,10.,'-',None,(17.,6.)),
  ('X',101.,38.,8.,'-',30.,None),
  ('Y',51.,33.,10.,'+',None,(20.,6.)),
  ('Y',116.,46.,8.,'-',None,None)]),
 'TriUS':('US-M','third',25.4,[6.5,3.5,1.75],[
  ('Z',1.125,2.375,.375,'+',None,(.625,.25)),
  ('Z',5.75,2.,.3125,'+',None,None),
  ('X',1.125,.4375,.25,'+',None,None),
  ('Y',4.375,1.125,.375,'-',None,None)])}


def confirm(key,register):
    """Compare every real axis, position, diameter, opening side and segment with the analytical inputs."""
    profile,angle,factor,sizes,tasks=CASES[key]
    observed=list(register['features']);matched=[]
    def same(left,right):
        return np.max(abs(np.asarray(left)-np.asarray(right)))<.000002
    for axis,u,v,diam,side,blind,cb in tasks:
        uv=np.array([u,v])*factor
        candidates=[f for f in observed if f['kind']=='chain' and f['role']=='I' and f['axis']==axis and same(f['uv'],uv)]
        require(len(candidates)==1,'DATUM_LOCATION')
        item=candidates[0];observed.remove(item)
        length=sizes['XYZ'.index(axis)]*factor
        cut_depth=blind*factor if blind is not None else length
        lo,hi=(0.,cut_depth) if side=='-' else (length-cut_depth,length)
        want=[(lo,hi,diam*factor)]
        if cb:
            diameter,depth=cb;diameter*=factor;depth*=factor
            if side=='-':want=[(lo,lo+depth,diameter),(lo+depth,hi,diam*factor)]
            else:want=[(lo,hi-depth,diam*factor),(hi-depth,hi,diameter)]
        actual=[(p['start'],p['end'],p['dia']) for p in item['segments']]
        require(len(actual)==len(want) and same(want,actual),'STATION_OR_DIAMETER')
        state='CLEAR' if blind is None else ('STOP +' if side=='-' else 'STOP -')
        require(item['state']==state,'OPEN_OR_BLIND')
        matched.append(dict(id=item['id'],axis=axis,uv_mm=uv.tolist(),segments_mm=want,state=state))
    require(not observed,'EXTRA_FEATURE')
    return matched


def stock(folder,key):
    folder.mkdir(parents=True,exist_ok=True)
    require(not any(folder.iterdir()),'NONEMPTY_FOLDER')
    profile,angle,factor,sizes,tasks=CASES[key]
    xyz=np.array(sizes)*factor
    model=BRepPrimAPI_MakeBox(*xyz).Shape()
    volume=float(np.prod(xyz))
    envelopes=[]
    for axis,u,v,diam,side,blind,cb in tasks:
        i='XYZ'.index(axis);direction=np.eye(3)[i]
        sign=-1 if side=='+' else 1
        entry=xyz[i] if sign<0 else 0.
        origin=np.insert(np.array([u,v])*factor,i,entry)
        cuts=[(diam*factor,blind*factor if blind is not None else xyz[i])]
        if cb:cuts.append((cb[0]*factor,cb[1]*factor))
        last=0.
        for d,h in cuts:
            radius=d/2
            before=origin-direction*sign
            depth=h+1.+(1. if abs(h-xyz[i])<1.e-7 else 0.)
            drill=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*before),gp_Dir(*(direction*sign))),radius,depth).Shape()
            op=BRepAlgoAPI_Cut(model,drill)
            require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'CUT_FAILED')
            model=op.Shape()
            volume-=math.pi*(radius**2-last**2)*h;last=radius
        span=np.array([origin,origin+direction*sign*cuts[0][1]])
        envelopes.append((np.sort(span,axis=0),last))
    clearances=[]
    for idx,(seg,r) in enumerate(envelopes):
        for other,q in envelopes[:idx]:
            gap=np.maximum(0,np.maximum(seg[0]-other[1],other[0]-seg[1]))
            clearances.append(float(np.linalg.norm(gap)-r-q))
    require(min(clearances)>0,'FIXTURE_COLLISION')
    src=folder/'plate.step'
    w=STEPControl_Writer()
    require(w.Transfer(model,STEPControl_AsIs)==IFSelect_RetDone and w.Write(str(src))==IFSelect_RetDone,'STEP_WRITE')
    shape,bodies=load(src)
    require(len(bodies)==1 and BRepCheck_Analyzer(shape).IsValid(),'INVALID_STEP')
    props=GProp_GProps();BRepGProp.VolumeProperties_s(shape,props,1.e-9,True,False)
    require(abs(props.Mass()-volume)<.0001,'MATERIAL_VOLUME')
    reg=size159.register(src);sizecheck159._register(src,reg)
    axes={q['axis'] for q in reg['features'] if q['kind']=='chain' and q['role']=='I'}
    require(axes==set('XYZ') and len(tasks)==reg['chains'],'REGISTRATION')
    confirm(key,reg)
    save(folder/'register.json',reg)
    save(folder/'spec.json',dict(title=key,profile=profile,projection=angle,source=digest(src),sizes=sizes,
         unit='mm' if factor==1 else 'in',stock_mm=xyz,operations=tasks,min_clearance_mm=min(clearances),
         expected_mm3=volume,checked_mm3=props.Mass(),axes=sorted(axes),approved=False))
    print(key,'READY',reg['chains'],reg['classifications'],min(clearances),flush=True)


def controls(folder,key,register):
    """Clone in memory only. Each single error must fail for its expected reason."""
    problems=[]
    for case in ('transpose','entry','factor','missing','diameter','axis','position'):
        altered=copy.deepcopy(register)
        target=next(q for q in altered['features'] if len(q['segments'])>1)
        expected='UNASSIGNED_WALL'
        if case=='transpose':
            target['uv']=target['uv'][::-1]
        elif case=='entry':
            target['form']='STEP -' if target['form']=='STEP +' else 'STEP +'
            expected='END_GEOMETRY'
        elif case=='factor':
            target['segments'][0]['dia']/=25.4
        elif case=='missing':
            altered['features'].remove(target)
            expected='MISSING_CYLINDER'
        elif case=='diameter':
            target['segments'][1]['dia']+=.05
        elif case=='axis':
            target['axis']='Y' if target['axis']=='X' else 'X'
        elif case=='position':
            target['uv'][0]+=.02
        try:sizecheck159._register(folder/'plate.step',altered)
        except ValueError as exc:
            require(str(exc)=='MACHINE159_'+expected,'UNEXPECTED_FAILURE')
            problems.append(dict(fixture=key,change=case,detected=str(exc)))
        else:raise AssertionError(key+' '+case+' missed')
    sizecheck159._register(folder/'plate.step',register)
    return problems


def check_inputs(folder,key):
    src=folder/'plate.step'
    spec=read(folder/'spec.json');reg=read(folder/'register.json')
    require(digest(src)==reg['sha256']==spec['source'],'STEP_CHANGED')
    sizecheck159._register(src,reg)
    matched=confirm(key,reg)
    evidence=folder/'features-checked.json'
    if not evidence.exists():save(evidence,matched)
    else:require(read(evidence)==json.loads(json.dumps(matched)),'REGISTRY_CHANGED')
    faults=controls(folder,key,reg)
    cases=folder/'register-controls.json'
    if not cases.exists():save(cases,faults)
    else:require(read(cases)==faults,'COUNTEREXAMPLE_DRIFT')
    print(key,len(matched),'axes',sorted({m['axis'] for m in matched}),'segments',sum(len(m['segments_mm']) for m in matched),'rejected',len(faults),flush=True)


def supplement(folder,dll):
    """Create an isolated 1.6.0 reading sheet for any small master views."""
    from reading157 import validated_master,render,local_axes
    root=folder/'master'
    ids=read(root/'readability.json')['pages'][0]['tiny_views']
    if not ids:return
    proof,doc=validated_master(root)
    unit=25.4 if proof['unit']=='in' else 1.
    axes=local_axes(doc,proof['scale'],unit,proof['views'])
    for n,ix in enumerate(ids,1):
        dest=folder/('supplement-'+str(ix))
        result=render(root,dest,[ix-1],n,doc,proof,axes,dll,extra_pages=0)
        save(dest/'layout.json',result)
        require(not read(dest/'readability.json')['flags'],'SMALL_DETAIL')
        print(folder.name,'ENLARGED',ix,result['scale'],flush=True)


def master(folder,key,dll):
    spec=read(folder/'spec.json')
    profile,angle=spec['profile'],spec['projection']
    step=folder/'plate.step';out=folder/'master'
    route=dict(axes='XZ',turns=[55.,112.] if key=='TriCN' else [55.,110.],
               levels=[22.,81.,34.] if key=='TriCN' else [60.325,40.,50.8],
               choice=['bore','bore' if key=='TriCN' else 'envelope','bore'],source=spec['source'])
    # XZ means U=X, N=Z, V=+Y. Keep the routed heights in model millimetres.
    row=build(step,out,profile,key,angle,dll,route,revision='1.6.0')
    if row['status']=='PENDING_AUDIT':
        row=finish(step,out,profile,angle,route,revision='1.6.0')
    print(key,row['status'],row.get('reason',''),flush=True)
    require(row['status']=='NATIVE_REVIEW','MASTER_HOLD')
    supplement(folder,dll)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--dll',type=Path)
    p.add_argument('--cases',choices=CASES,nargs='+',default=list(CASES))
    p.add_argument('--master-only',action='store_true')
    a=p.parse_args()
    if not a.master_only:
        for name in a.cases:stock(a.folder/name,name)
    for name in a.cases:check_inputs(a.folder/name,name)
    if a.dll:
        for name in a.cases:master(a.folder/name,name,a.dll)
