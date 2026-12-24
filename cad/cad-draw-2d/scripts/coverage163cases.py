"""Synthetic OCCT coverage controls. Writes only to a fresh fixture directory.
No geometry from an input drawing is copied. No AutoCAD backend is needed.
"""
import json,math,argparse
from pathlib import Path
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeCone
from OCP.gp import gp_Pnt,gp_Ax2,gp_Dir
from OCP.TopoDS import TopoDS_Compound
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from coverage163 import inventory,assess,legacy_scope
from size159 import register

def require(ok,tag):
    if not ok:raise ValueError('CONTROL163_'+tag)

def box(x=0,y=0,z=0,w=100,d=60,h=20):
    return BRepPrimAPI_MakeBox(gp_Pnt(x,y,z),w,d,h).Shape()

def axis(x,y,z,degrees=0):
    t=math.radians(degrees)
    return gp_Ax2(gp_Pnt(x,y,z),gp_Dir(math.sin(t),0,math.cos(t)))

def cylinder(x,y,z,r,h,angle=0):
    return BRepPrimAPI_MakeCylinder(axis(x,y,z,angle),r,h).Shape()

def boolean(a,b,op=BRepAlgoAPI_Cut):
    q=op(a,b)
    require(q.IsDone(),'BOOLEAN')
    return q.Shape()

def union(a,b):
    return boolean(a,b,BRepAlgoAPI_Fuse)

def component(*bodies):
    b=BRep_Builder();t=TopoDS_Compound();b.MakeCompound(t)
    for body in bodies:b.Add(t,body)
    return t

def make():
    standard=cylinder(20,30,-10,5,50)
    part=boolean(box(),standard)
    yield 'single',part
    yield 'mixed',boolean(part,cylinder(55,30,-10,4,60,30))
    yield 'slight',boolean(part,cylinder(65,30,-5,4,35,.5))
    yield 'flat_blind',boolean(part,cylinder(55,30,8,4,30,30))
    yield 'thin',boolean(boolean(box(h=5),standard),cylinder(55,30,-10,6,50,30))
    yield 'counterbore',boolean(part,cylinder(20,30,14,9,20))
    yield 'boss',union(part,cylinder(65,30,19,9,9))
    yield 'recess',boolean(part,cylinder(100,30,-5,5,30))
    yield 'open_trim',boolean(part,cylinder(97,30,-5,5,30))
    yield 'groove',boolean(part,boolean(cylinder(64,30,12,15,20),cylinder(64,30,11,10,25)))
    yield 'crossed',boolean(part,cylinder(-5,30,10,2.5,110,90))
    slot=union(union(box(48,24,-5,28,12,30),cylinder(48,30,-5,6,30)),cylinder(76,30,-5,6,30))
    yield 'slot',boolean(part,slot)
    reversed_seam=gp_Ax2(gp_Pnt(76,30,-5),gp_Dir(0,0,1),gp_Dir(-1,0,0))
    clean=union(union(box(48,24,-5,28,12,30),cylinder(48,30,-5,6,30)),
                BRepPrimAPI_MakeCylinder(reversed_seam,6,30).Shape())
    yield 'clean_slot',boolean(part,clean)
    pocket=union(box(46,18,10,34,34,20),box(41,23,10,44,24,20))
    for u in (46,80):
        for v in (23,47):pocket=union(pocket,cylinder(u,v,10,5,20))
    yield 'pocket',boolean(part,pocket)
    yield 'assembly',component(part,boolean(box(130),cylinder(166,30,-10,4,60,30)))
    yield 'stack',component(part,boolean(box(z=40),cylinder(20,30,35,5,40)))
    cone=BRepPrimAPI_MakeCone(axis(65,30,18),3,8,5).Shape()
    yield 'cone',boolean(boolean(part,cylinder(65,30,-2,3,25)),cone)

def write(folder):
    folder.mkdir(parents=True,exist_ok=False)
    for key,shape in make():
        writer=STEPControl_Writer()
        require(writer.Transfer(shape,STEPControl_AsIs)==IFSelect_RetDone,'TRANSFER')
        require(writer.Write(str(folder/(key+'.step')))==IFSelect_RetDone,'WRITE')

def replay(folder):
    rows={}
    for p in sorted(folder.glob('*.step')):
        inv=inventory(p);key=p.stem
        features=[r for r in inv['faces'] if r['kind']=='Cylinder']
        oblique=[r for r in features if not r['principal']]
        evidence=[dict(body=r['body'],face=r['face'],status='IDENTIFIED',evidence='Geometric wall witness')
                  for r in features if r['material']!='UNKNOWN']
        ledger=assess(p,evidence,inv['sha256'])
        require(ledger['status']=='PARTIAL' and not ledger['counts']['DRAWN'],'NOT_DRAWN')
        output=dict(sha256=inv['sha256'],bodies=inv['bodies'],faces=inv['total'],walls=len(features),
                    counts=ledger['counts'],oblique=len(oblique),ring_samples=sum(r['sampled_ring'] for r in features),
                    slots=sum(r['scope']=='SLOT_END_CANDIDATE' for r in features))
        if inv['bodies']==1:
            book=register(p)
            output['scope']=legacy_scope(p,book)
            want='HOLD' if key in ('mixed','slight','flat_blind','thin','open_trim','groove','crossed','slot') else 'SCOPED_REVIEW'
            require(output['scope']['status']==want,key+'_'+str(output['scope']['problems']))
        if key=='mixed':
            expected=math.pi*8*20/math.cos(math.radians(30))
            require(len(oblique)==1 and abs(oblique[0]['area_mm2']-expected)<.003,'MIXED_AREA')
        if key=='thin':require(len(oblique)==1 and not oblique[0]['sampled_ring'],'THIN_RING')
        if key=='assembly':require(inv['bodies']==2 and oblique[0]['body']==2,'MIXED_ASSEMBLY')
        if key=='slot':require(output['slots']==3,'SPLIT_SLOT')
        if key=='clean_slot':require(output['slots']==2,'PAIRED_SLOT')
        if key=='stack':require(inv['bodies']==2 and len(features)==2,'STACK')
        rows[key]=output
    require(len(rows)==17,'FIXTURE_COUNT')
    return rows

if __name__=='__main__':
    ps=argparse.ArgumentParser(description=__doc__)
    ps.add_argument('folder',type=Path);ps.add_argument('--create',action='store_true')
    args=ps.parse_args();location=args.folder/'results.json'
    if args.create:write(args.folder)
    result=replay(args.folder)
    if location.is_file():
        require(result==json.loads(location.read_text('utf-8')),'CHANGED')
    else:
        with location.open('x',encoding='utf-8') as output:json.dump(result,output,indent=1,allow_nan=False)
    print(len(result),'controlled STEP cases')
