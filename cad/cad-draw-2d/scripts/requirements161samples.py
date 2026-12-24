"""Generate explicit synthetic design cards and paired STEP solids for local trials."""
from pathlib import Path
import json,sys,math
from decimal import Decimal as D
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeCone
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from requirements161 import hash_file,need,TYPES,TARGETS,compile_file
from requirements161geom import ledger
from native14 import write

SAMPLES=[
 ('GUIDE',132,72,20,32,96,1,8,1.25,6.8,20,18,'CLEARANCE',[0,20],[-30,-10],[10,50],.8,'SYN-ALPHA','HONE F1 AFTER STABILIZING'),
 ('RETAINER',144,78,24,40,108,1.5,10,1.5,8.5,17,13,'TRANSITION',[0,25],[5,18],[-18,20],1.6,'SYN-BETA','FINISH F1 AFTER COATING'),
 ('INSERT',120,68,18,25,88,.8,6,1,5,14,10,'INTERFERENCE',[-10,5],[15,25],[-35,-10],.4,'SYN-GAMMA','GRIND F1 AFTER HEAT TREATMENT')]

def persist(shape,file):
    w=STEPControl_Writer();w.Transfer(shape,STEPControl_AsIs)
    need(w.Write(str(file))==IFSelect_RetDone,'STEP_WRITE')

def generate(dst,index):
    key,L,W,T,diam,pitch,leg,major,lead,pilot,drill,usable,kind,bore,pin,gap,rough,grade,note=SAMPLES[index]
    home=Path(dst)/key
    home.mkdir(parents=True,exist_ok=False)
    left=(L-pitch)/2
    def axis(x,z):return gp_Ax2(gp_Pnt(x,W/2,z),gp_Dir(0,0,1))
    def cyl(x,z,d,h):return BRepPrimAPI_MakeCylinder(axis(x,z),d/2,h).Shape()
    body=BRepPrimAPI_MakeBox(L,W,T).Shape()
    for tool in [cyl(L/2,-1,diam,T+2),BRepPrimAPI_MakeCone(axis(L/2,T-leg),diam/2,diam/2+leg+1,leg+1).Shape(),
                 cyl(left,T-drill,pilot,drill+1),cyl(L-left,T-drill,pilot,drill+1)]:
        op=BRepAlgoAPI_Cut(body,tool);need(op.IsDone(),'CUT');body=op.Shape()
    persist(body,home/'plate.step');persist(cyl(L/2,0,diam,T+4),home/'pin.step')
    manifest=dict(part=key,revision='B02',drawing='DR-'+str(1610+index),models=dict(plate=hash_file(home/'plate.step'),mate=hash_file(home/'pin.step')))
    spec=dict(**manifest,status='SYNTHETIC_TEST',doc='SIM-'+str(1610+index),length='mm',texture='um',required=sorted(TYPES),clauses=[])
    def rule(k,**fields):
        spec['clauses'].append(dict(id='C%02d'%(len(spec['clauses'])+1),type=k,rev=manifest['revision'],target=TARGETS[k],**fields))
    def band(values,offset=0):return [str(D(str(offset))+D(v)/1000) for v in values]
    rule('fit',nominal=diam,role='BORE',mate='P1',bore_limits=band(bore,diam),pin_limits=band(pin,diam),intent=kind,allowed_gap=band(gap))
    rule('parallel',datum='A',zone='TWO_PLANES',modifier='NONE',value=[.0254,.0508,.0127][index])
    rule('surface',parameter='RA',condition='MAX',value=rough,stage='FINAL')
    rule('chamfer',leg=leg,angle_deg=45,count=1,side='ENTRY')
    rule('thread',system='M',hand='RH',major=major,pitch=lead,pilot=pilot,model_as='PILOT',
         count=2,x=[left,L-left],effective=usable,runout=2,drill_depth=drill,through=drill==T,**{'class':'6H'})
    terms=[dict(field=k,nominal=v,limits=band([-err,err],v),factor=sign) for k,v,err,sign in
           [('L',L,50,1),('LEFT',left,20,-1),('PITCH',pitch,30,-1)]]
    rule('chain',terms=terms,right_nominal=left,right_allowed=band([-100,100],left),right_role='REFERENCE')
    rule('material',grade=grade)
    rule('process',stage='FINAL',for_material=grade,instruction=note)
    card=home/'card.json';write(card,spec)
    manifest['authority_sha256']=hash_file(card)
    write(home/'release.json',manifest)
    evidence=ledger(home/'plate.step',home/'pin.step',manifest)
    write(home/'ledger.json',evidence)
    report=compile_file(card,evidence,manifest['authority_sha256'])
    write(home/'resolved.json',report)
    print(key,report['fit'],report['gap'],report['right'],flush=True)

if __name__=='__main__':
    for i in range(len(SAMPLES)):generate(sys.argv[1],i)
