"""B-rep witness for the flanged bush fixtures. The drawing generator itself is 2D.
用独立三维半剖实体消隐投影，双向检查轴向剖视轮廓。单位为毫米。
"""
import math
from pathlib import Path
from functools import lru_cache
import ezdxf
import numpy as np
import shapely as sh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse,BRepAlgoAPI_Common
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from derive14 import projection
from ezdxf import units

@lru_cache(maxsize=16)
def witness(params):
    # The solid is rebuilt from original dimensions, with all off-plane holes.
    od,hub,bore,pcd,num,diam,t,L=params
    def round_body(x,y,z,r,length):
        ax=gp_Ax2(gp_Pnt(x,y,z),gp_Dir(1,0,0),gp_Dir(0,1,0))
        return BRepPrimAPI_MakeCylinder(ax,r,length).Shape()
    flange=round_body(0,0,0,od/2,t)
    boss=round_body(t,0,0,hub/2,L-t)
    body=BRepAlgoAPI_Fuse(flange,boss).Shape()
    body=BRepAlgoAPI_Cut(body,round_body(-1,0,0,bore/2,L+2)).Shape()
    for i in range(num):
        a=i*math.tau/num
        tool=round_body(-1,pcd/2*math.cos(a),pcd/2*math.sin(a),diam/2,L+2)
        body=BRepAlgoAPI_Cut(body,tool).Shape()
    # Retain the half on the far side and perform hidden-line removal, not a planar slice.
    block=BRepPrimAPI_MakeBox(gp_Pnt(-1,-od,-od),L+2,od*2,od).Shape()
    far=BRepAlgoAPI_Common(body,block).Shape()
    lines=projection(far,np.array([0.,0.,1.]),np.array([1.,0.,0.]))
    return sh.union_all([sh.LineString(q) for q in lines],grid_size=1.e-6)

def check(path,params,centre,tol=.001):
    return check_doc(ezdxf.readfile(path),params,centre,tol)

def check_doc(doc,params,centre,tol=.001):
    from outline_guard import compare
    od,h,b,p,n,d,t,l=params
    if len(centre)!=2 or not all(math.isfinite(v) for v in [*params,*centre]) or not (
            float(n).is_integer() and 2<=n<=60 and n%2==0 and d>0 and 0<b<h<p-d<p+d<od and 0<t<l and p*math.sin(math.pi/n)>d):
        raise ValueError('unsupported flanged bush dimensions')
    params=(od,h,b,p,int(n),d,t,l)
    factor=units.conversion_factor(doc.units,units.MM)
    origin=np.array([centre[0]-params[-1]/2,centre[1]])
    reference=witness(tuple(params))
    region=sh.box(-2,-params[0]/2-2,params[-1]+2,params[0]/2+2)
    visible=[]
    for entity in doc.modelspace():
        if entity.dxf.layer!='outline':continue
        if entity.dxftype()=='LINE':
            path=[entity.dxf.start,entity.dxf.end]
        elif entity.dxftype()=='LWPOLYLINE':
            path=entity.get_points('xy')
            if entity.closed:path.append(path[0])
        else:continue
        line=sh.LineString(np.asarray(path)[:,:2]*factor-origin)
        if region.intersects(line):visible.append(line.intersection(region))
    actual=sh.union_all(visible,grid_size=1.e-6)
    from shapely.affinity import translate
    return compare(translate(reference,*origin),translate(actual,*origin),tol,'flanged_bush_section_mm')

def main():
    import argparse,json
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('dxf',type=Path,help='Readback DXF with an outline layer / 含 outline 图层的回读 DXF')
    cli.add_argument('--centre',type=float,nargs=2,required=True,metavar=('X','Y'),help='Section bounding-box centre in model mm')
    cli.add_argument('--bush',type=float,nargs=8,required=True,metavar=('OD','HUB','BORE','PCD','N','HOLE','T','L'))
    args=cli.parse_args()
    od,h,b,p,n,d,t,l=args.bush
    if not all(math.isfinite(v) for v in args.bush+args.centre) or not (
            n.is_integer() and 2<=n<=60 and n%2==0 and 0<d and 0<b<h<p-d<p+d<od and 0<t<l and p*math.sin(math.pi/n)>d):
        cli.error('This checker requires an even, separated, symmetric through-hole pattern and a simple cylindrical hub.')
    result=check(args.dxf,(od,h,b,p,int(n),d,t,l),args.centre)
    print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 3
if __name__=='__main__':raise SystemExit(main())
