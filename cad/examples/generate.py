"""Generate original mechanical fixtures. All numbers are examples, never design requirements.
从零构造演示几何。所有尺寸和公差仅用于软件测试。"""
import sys, json, math
from pathlib import Path
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.gp import gp_Pnt, gp_Dir, gp_Ax2
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone

def box(x,y,z,w,b,h):
    return BRepPrimAPI_MakeBox(gp_Pnt(x,y,z),w,b,h).Shape()

def cylinder(x,y,z,r,h,axial=False):
    axis=gp_Dir(1,0,0) if axial else gp_Dir(0,0,1)
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),axis),r,h).Shape()

def join(a,b):
    result=BRepAlgoAPI_Fuse(a,b)
    result.SimplifyResult()
    return result.Shape()

def cut(a,b):
    return BRepAlgoAPI_Cut(a,b).Shape()

def write(root,name,shape,spec):
    w=STEPControl_Writer()
    if w.Transfer(shape,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(root/(name+'.step')))!=IFSelect_RetDone:
        raise ValueError('STEP export failed')
    (root/(name+'.json')).write_text(json.dumps(spec,indent=2,ensure_ascii=False)+'\n','utf8')

def housing(root):
    W=150.25
    p=join(box(10,0,0,W-20,90,16),box(0,10,0,W,70,16))
    for x in (10,W-10):
        for y in (10,80):
            p=join(p,cylinder(x,y,0,10,16))
    p=join(p,cylinder(75,45,16,34,14))
    p=join(p,cylinder(75,45,30,24,11))
    for x in (14,W-14):
        for y in (14,76):
            p=cut(cut(p,cylinder(x,y,-1,4,18)),cylinder(x,y,10,7,7))
    for i in range(8):
        a=math.pi*i/4
        p=cut(p,cylinder(75+29*math.cos(a),45+29*math.sin(a),-1,2.75,32))
    p=cut(cut(p,cylinder(75,45,-1,12,43)),cylinder(75,45,24,18,20))
    for x in (31,119):
        plug=join(box(x-4,31,-1,8,28,20),cylinder(x,31,-1,4,20))
        p=cut(p,join(plug,cylinder(x,59,-1,4,20)))
    axes=[[1,0,0],[0,1,0],[0,0,1]]
    for mode,path in [('offset',[[-8,14],[39,14],[39,45],[112,45],[112,76],[158,76]]),
                      ('aligned',[[-8,45],[75,45],[129,99]])]:
        write(root,mode,p,dict(name='Flanged housing',number='HOUSING-'+mode.upper(),revision='A',
           note='SOFTWARE DEMO   /   TEST VALUES ONLY',legend='DIMENSIONS IN mm   /   CHECK SECTION INTENT',
           route=dict(kind=mode,axes=axes,path=path),datums={'A':[0,35]},
           gdt=[dict(kind='perpendicularity',target='right face',point_mm=[W,45],basis='test only',value_mm=.02,datums=['A']),
                dict(kind='flatness',target='upper face',point_mm=[60,90],basis='test only',value_mm=.015)]))

def assembly(root):
    b=BRep_Builder();model=TopoDS_Compound();b.MakeCompound(model)
    rows=[]
    def row(level,part,conf,description,parts=()):
        rows.append(dict(item=str(len(rows)+1),part=part,configuration=conf,description=description,qty=len(parts) or 1,level=level))
        for item in parts:b.Add(model,item)
    def wheel(x,r,w,bore=9):
        return cut(cylinder(x,0,55,r,w,True),cylinder(x-1,0,55,bore,w+2,True))
    row(1,'Bench rig','A','Assembly')
    plate=box(-90,-40,0,180,80,10)
    for x in (-78,78):
        for y in (-29,29):
            plate=cut(plate,cylinder(x,y,-1,4,12))
    row(2,'Base plate','A','Mount',[plate])
    for x,config,depth in [(-65,'Default',14),(49,'Rev-B',16)]:
        row(2,'Support unit',config,'As installed')
        support=join(box(x,-19,10,depth,38,45),cylinder(x,0,55,19,depth,True))
        support=cut(support,cylinder(x-1,0,55,14,depth+2,True))
        row(3,'Bearing bracket',config,'Support',[support])
        row(3,'Sleeve',config,'Plain bush',[wheel(x,14,depth)])
        row(3,'Hold down','M6','Socket cap',[cylinder(x+depth/2,y,10,4.5,5) for y in (-27,27)])
    row(2,'Drive unit','A','Axle group')
    row(3,'Shaft','A','Through shaft',[cylinder(-82,0,55,9,164,True)])
    row(3,'Rotor','A','Web',[wheel(-13,26,26)])
    row(3,'Rotor rim','A','Ring',[wheel(-13,31,26,26)])
    row(3,'Flange','Left','Pulley side',[wheel(-17,35,4)])
    row(3,'Flange','Right','Pulley side',[wheel(13,35,4)])
    row(3,'Axle spacer','A','Left',[wheel(-51,12,34)])
    row(3,'Axle spacer','B','Right',[wheel(17,12,32)])
    row(3,'Clamp','Left','Thin',[wheel(-72,15,7)])
    row(3,'Clamp','Right','Thick',[wheel(65,15,9)])
    row(3,'Stop','Left','Axle end',[wheel(-79,13,7)])
    row(3,'Stop','Right','Axle end',[wheel(74,13,5)])
    row(2,'Mount washer','M8','Corner seats',
        [cut(cylinder(x,y,10,7,2),cylinder(x,y,9,4,4)) for x in (-78,78) for y in (-29,29)])
    write(root,'assembly',model,dict(name='Bench rig',number='RIG-01',revision='A',bom_basis='Synthetic hierarchy A',
          caption='PARTS LIST',bom=rows,note='SYNTHETIC ASSEMBLY   /   QUANTITIES PER PARENT',legend='LV = LEVEL    /    CONFIG = CONFIGURATION'))

def main():
    root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=False)
    housing(root);assembly(root)

if __name__=='__main__':main()
