"""Build a fresh cut solid from the normalized brief. The STEP is a review witness."""
from pathlib import Path
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
from brief161parse import need


def model(req,path):
    path=Path(path)
    need(not path.exists(),'MODEL_EXISTS')
    L,W,H=req['stock_mm']
    body=BRepPrimAPI_MakeBox(L,W,H).Shape()
    def block(a,b,c,d):
        return BRepPrimAPI_MakeBox(gp_Pnt(a,b,-1.),gp_Pnt(c,d,H+1.)).Shape()
    def bore(x,y,r,z=-1.):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),r,H+1.-z).Shape()
    for row in req['features']:
        kind,x,y,a,b,depth=[row[k] for k in ('kind','x','y','a','b','depth')]
        if kind in ('corner','notch'):
            cutters=[block(x-1 if x==0 else x,y-1 if y==0 else y,
                       x+a+1 if x+a>L-1.e-7 else x+a,y+b+1 if y+b>W-1.e-7 else y+b)]
        elif kind in ('through','blind','counterbore'):
            cutters=[bore(x,y,a/2,H-depth if kind=='blind' else -1.)]
            if kind=='counterbore':cutters.append(bore(x,y,b/2,H-depth))
        elif kind in ('slot_x','slot_y'):
            r=b/2;d=(a-b)/2
            dx,dy=(d,0.) if kind=='slot_x' else (0.,d)
            rect=block(x-d,y-r,x+d,y+r) if dx else block(x-r,y-d,x+r,y+d)
            cutters=[rect,bore(x-dx,y-dy,r),bore(x+dx,y+dy,r)]
        else:raise ValueError('UNSUPPORTED_CUT')
        for tool in cutters:
            op=BRepAlgoAPI_Cut(body,tool)
            need(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'INVALID_CUT '+row['id'])
            body=op.Shape()
    merge=ShapeUpgrade_UnifySameDomain(body,True,True,False)
    merge.Build();body=merge.Shape()
    need(BRepCheck_Analyzer(body).IsValid(),'INVALID_BODY')
    writer=STEPControl_Writer()
    need(writer.Transfer(body,STEPControl_AsIs)==IFSelect_RetDone and writer.Write(str(path))==IFSelect_RetDone,'STEP_WRITE')
    return body
