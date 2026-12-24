"""Seven independent local BRep studies. Explicit operations, dimensions, bodies and source verification."""
import math,sys,itertools,traceback,os
from pathlib import Path
import numpy as np
from draw190build import (gp_Pnt,gp_Ax2,gp_Dir,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeBox,
    BRep_Builder,TopoDS_Compound,BRepAlgoAPI_Common,BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse,
    BRepCheck_Analyzer,STEPControl_AsIs,STEPControl_Writer,IFSelect_RetDone,box,cyl,volume)
from OCP.BRepPrimAPI import BRepPrimAPI_MakeTorus
from derive14 import g
from model157 import inventory
from native14 import read,write,digest
from startup171 import REF

def ring(x,y,z,r,t,nn,phase=0):
    for j in range(nn):
        a=math.radians(360*j/nn+phase)
        yield round(x+r*math.cos(a),8),round(y+r*math.sin(a),8),z,t

def part(label,*ops):
    return dict(role=label,ops=[['base',ops[0]],*[['cut',op[1:]] if op[0]=='cut' else ['union',op] for op in ops[1:]]])
def cut(a):return ['cut',*a]
def dish(label,r,w,bore,z=0):
    return part(label,cyl(0,0,z,r,w),cut(cyl(0,0,z-1,bore,w+2)))

def make_cn():
    # Horizontal trunnion support with a bolted base, profiled feet and bearing bore.
    p=part('TRUNNION',box(-46,-28,0,92,56,11),
        box(-12,-21,9,24,42,28),cyl(-15,0,37,21,30,'x'),
        cut(cyl(-16,0,37,10,32,'x')),cut(cyl(-16,0,37,14,4,'x')),
        cut(cyl(12,0,37,14,4,'x')),cut(cyl(0,0,45,2.5,15)))
    for x,y in itertools.product([-35,35],[-17,17]):
        p['ops'].extend([['cut',cyl(x,y,-1,4.25,13)],['cut',cyl(x,y,6,7.5,6)]])
    for x in [-23,23]:
        for y in [-7,7]:p['ops'].append(['cut',cyl(x,y,-1,4,13)])
        p['ops'].append(['cut',box(x-4,-7,-1,8,14,13)])
    return [p],[92,56,58]
def make_iso():
    # Indexed output wheel, asymmetric keyseat and annular rim cut.
    p=part('INDEX ROTOR',cyl(0,0,0,41,12),cyl(0,0,11,19,17),
           cut(cyl(0,0,-1,9,31)),cut(box(6,-2.5,-1,6,5,31)))
    for x,y,z,r in ring(0,0,-1,29,5.5,9,10):
        p['ops']+= [['cut',cyl(x,y,z,r,14)],['cut',cyl(x,y,9,7,4)]]
    for x,y,z,r in ring(0,0,-1,40,2.5,18,5):
        p['ops'].append(['cut',cyl(x,y,z,r,14)])
    return [p],[82,82,28]
def make_en():
    # Hollow pump cover with captive O-ring and four shoulder studs.
    p=part('PUMP COVER',cyl(0,0,0,42,13),cyl(0,0,12,25,11),
           cut(cyl(0,0,-1,14,25)),cut(cyl(0,0,18,20,6)),
           cut(['torus',0,0,23,22.5,1.25]))
    pieces=[p,part('SEAL',['torus',0,0,23,22.5,1.15])]
    for x,y,z,r in ring(0,0,-1,33,4.2,4,45):
        p['ops']+= [['cut',cyl(x,y,z,r,16)],['cut',cyl(x,y,9,6.5,5)]]
        pieces.append(part('SHOULDER STUD',cyl(x,y,-5,4,16),cyl(x,y,9.1,6.2,3.75),cut(cyl(x,y,10.5,2,3))))
    return pieces,[84,84,29.15]
def make_de():
    # Stepped cross-drilled cam spindle with key and oil ways.
    p=part('CAM SPINDLE',cyl(-54,0,0,9,108,'x'),cyl(-36,0,0,14,62,'x'),
           cyl(-21,4,2,20,14,'x'),cyl(9,-4,-2,20,14,'x'),
           cut(cyl(-55,0,0,4,110,'x')),cut(cyl(-45,0,-11,2.2,22)),cut(cyl(40,0,-11,2.2,22)),
           cut(box(27,-2.5,6,28,5,7)),cut(box(-54,-2.5,6,15,5,7)))
    return [p],[108,48,44]
def make_uk():
    # Asymmetric split flange with independent hollow studs.
    pieces=[]
    for i,z in enumerate([-12,1]):
        p=part('DRIVER' if not i else 'FOLLOWER',cyl(0,0,z,40,11),cyl(0,0,-25 if not i else 11,19,14),
               cut(cyl(0,0,-27,10,55)),cut(box(8,-3,-27,5,6,55)))
        for x,y,d,r in ring(0,0,-14,30,4.4,6):
            p['ops'].append(['cut',cyl(x,y,d,r,29)])
        pieces.append(p)
    for x,y,d,r in ring(0,0,-14,30,4.4,6):
        pieces.append(part('HOLLOW STUD',cyl(x,y,-17,4,34),cyl(x,y,12.1,6.8,6),cut(cyl(x,y,-18,2,40))))
    return pieces,[80,80,50]
def make_us():
    # Inch requirement converted at input only. A recessed gauge shoe.
    f=25.4
    def B(*a):return box(*[round(x*f,8) for x in a])
    def C(*a):return cyl(*[round(x*f,8) for x in a])
    p=part('GAUGE SHOE',B(-2,-1.25,0,4,2.5,.625),
        B(-1.1,-1,.5,2.2,2,.5),cut(C(0,0,-.1,.44,1.2)),cut(C(0,0,.8,.75,.25)),
        cut(B(-.75,-.2,.85,1.5,.4,.25)))
    for x,y in itertools.product([-1.625,1.625],[-.875,.875]):
        p['ops']+= [['cut',C(x,y,-.125,.125,1.)],['cut',C(x,y,.375,.21875,.375)]]
    for x in [-1.5,1.5]:
        p['ops'].append(['cut',C(x,0,-.1,.21875,.85)])
    return [p],[101.6,63.5,25.4]
def make_jp():
    # Stacked guide rail, sliding bridge and guide plungers.
    p=part('BASE',box(-54,-28,0,108,56,9))
    q=part('SLIDE',box(-42,-17,29,84,34,10),cyl(0,0,37,14,11),
           cut(cyl(0,0,28,7,22)),cut(cyl(0,0,44,10,5)))
    items=[p,q]
    for x in [-32,32]:
        p['ops'].append(['cut',cyl(x,0,-1,5.1,11)])
        q['ops'].append(['cut',cyl(x,0,28,5.3,12)])
        items.append(part('GUIDE',cyl(x,0,-2,5,45),cyl(x,0,40,7.5,6),cut(cyl(x,0,41,2,6))))
        items.append(dish_at(x,0,9.1,8,19.8,5.1))
    for x,y in itertools.product([-43,43],[-17,17]):
        p['ops'].extend([['cut',cyl(x,y,-1,3,11)],['cut',cyl(x,y,5,5,5)]])
    return items,[108,56,50]
def dish_at(x,y,z,r,d,b):
    return part('GUIDE BUSH',cyl(x,y,z,r,d),cut(cyl(x,y,z-1,b,d+2)))
NAMES={'CN':make_cn,'ISO':make_iso,'EN':make_en,'DE':make_de,'UK':make_uk,'US':make_us,'JP':make_jp}

def primitive(spec):
    k,*args=spec
    if k=='box':return BRepPrimAPI_MakeBox(gp_Pnt(*args[:3]),*args[3:]).Shape()
    if k=='cylinder':
        x,y,z,r,d,axis=args
        n=gp_Dir(1,0,0) if axis=='x' else gp_Dir(0,0,1)
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),n),r,d).Shape()
    if k=='torus':
        x,y,z,r,b=args
        return BRepPrimAPI_MakeTorus(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),r,b).Shape()
    raise ValueError(k)
def build(h,k):
    dst=h/'samples';dst.mkdir(exist_ok=True);spec=h/'spec';spec.mkdir(exist_ok=True)
    name='P'+k;step=dst/(name+'.step');path=spec/(name+'.json')
    reg=read(REF/'startup171.json')['regional'][k+'-M']
    assert (Path(os.environ['WINDIR'])/'Fonts'/reg['caption']).is_file()
    if not path.exists():
        items,span=NAMES[k]()
        write(path,dict(id=name,profile=k+'-M',edition=reg['basis'],card=digest(REF/reg['card']),scope='REVIEW ONLY',body_unit='mm',display_unit='in' if k=='US' else 'mm',dimensions_mm=span,bodies=items))
    job=read(path)
    builder=BRep_Builder();compound=TopoDS_Compound();builder.MakeCompound(compound)
    built=[];vol=[];ops=0
    for b in job['bodies']:
        for op,shape in b['ops']:
            element=primitive(shape);ops+=1
            if op=='base':q=element
            else:
                assert op in ('union','cut')
                m=(BRepAlgoAPI_Cut if op=='cut' else BRepAlgoAPI_Fuse)(q,element)
                m.SimplifyResult();q=m.Shape()
            assert BRepCheck_Analyzer(q).IsValid(),op
        assert volume(q)>0
        assert all(abs(volume(BRepAlgoAPI_Common(q,old).Shape()))<1.e-5 for old in built),b['role']
        vol.append(volume(q));built.append(q);builder.Add(compound,q)
    if not step.exists():
        writer=STEPControl_Writer()
        assert writer.Transfer(compound,STEPControl_AsIs)==IFSelect_RetDone
        assert writer.Write(str(step))==IFSelect_RetDone
    _,solids,_,bounds,info=inventory(step)
    assert len(solids)==len(built)
    assert np.allclose(np.ptp(bounds,0),job['dimensions_mm'],atol=.0001,rtol=0),(np.ptp(bounds,0),job['dimensions_mm'])
    assert all(abs(a-b)<1.e-4 for a,b in zip(sorted(vol),sorted(map(volume,solids))))
    for i,body in enumerate(built):
        assert np.allclose(g.bbox(body),g.bbox(solids[i]),rtol=0,atol=.0001)
    meta=dict(id=name,repo='MechanicalStudio',file=path.name,source=digest(path),sha256=digest(step),solids=len(solids),faces=info['faces'],surfaces=info['surfaces'],box=bounds.tolist(),volumes=vol,interference_pairs=len(built)*(len(built)-1)//2,operations=ops)
    if not step.with_suffix('.json').exists():write(step.with_suffix('.json'),meta)
    print('BUILT',name,meta['solids'],meta['faces'],meta['operations'],flush=True)
if __name__=='__main__':
    rc=0
    for region in sys.argv[2:] or NAMES:
        try:build(Path(sys.argv[1]),region)
        except Exception:traceback.print_exc();rc=1
    raise SystemExit(rc)
