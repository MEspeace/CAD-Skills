"""Independent verifier using trimmed analytic faces, full-model material
witnesses, a solid/plane Boolean, a mesh silhouette and native AutoCAD data.
Does not import the recognizer, sheet writer or fixture generator."""
from pathlib import Path
import math,re
import ezdxf
import numpy as np
import shapely as sh
from OCP.BRepAdaptor import BRepAdaptor_Surface,BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace,BRepBuilderAPI_Transform
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Cylinder,GeomAbs_Plane,GeomAbs_Line
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.TopAbs import TopAbs_FACE,TopAbs_EDGE,TopAbs_IN,TopAbs_OUT,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt,gp_Pln,gp_Dir,gp_Trsf
from native14 import digest,read
from audit156 import on,poly
from oracle157 import _scene,_bounds,view
from oracle156 import _shapes
from draft_sources import projection
from repair_views import uncovered
from draft_check import extra_geometry,plotted
from legibility157 import analyze
from borecheck162 import dimension_clearance
from sizecheck157 import verify_table
from display import block_texts
from print163 import voids


def demand(ok,tag):
    if not ok:raise ValueError('CHECK163_'+tag)


def unit(x):return x/np.linalg.norm(x)


def near(a,b,tol=.00002):return np.max(abs(np.array(a)-b))<tol


def projected_bounds(solid,frame):
    m=gp_Trsf()
    m.SetValues(*np.column_stack((frame,np.zeros(3))).ravel())
    return _bounds(BRepBuilderAPI_Transform(solid,m,True).Shape())


def support(step,reg,plane):
    demand(digest(step)==reg['sha256'],'SOURCE')
    solids,_,_=_scene(str(step.resolve()),reg['sha256'])
    demand(len(solids)==1,'SINGLE_BODY')
    body=solids[0];faces={i:TopoDS.Face(f) for i,f in enumerate(_shapes(body,TopAbs_FACE),1)}
    selected=[r for r in reg['features'] if r['plane']==plane]
    demand(len(selected)==2 and {r['kind'] for r in selected}=={'slot','boss'},'PAIR')
    slot,boss=sorted(selected,key=lambda r:r['kind'],reverse=True)
    support_face=faces[plane]
    sf=BRepAdaptor_Surface(support_face)
    demand(sf.GetType()==GeomAbs_Plane,'PLANE')
    n=np.array(sf.Plane().Axis().Direction().Coord())*(-1. if support_face.Orientation()==TopAbs_REVERSED else 1.)
    u=np.array(slot['frame'][0]);v=np.cross(n,u);M=np.array([u,v,n])
    demand(near(M,M@M.T@M,1.e-8) and abs(np.linalg.det(M)-1)<1.e-8 and near(M,boss['frame']),'HANDEDNESS')
    lo,hi=projected_bounds(support_face,M)
    demand(near(lo@M,slot['origin'],.0003) and near(lo@M,boss['origin'],.0003),'DATUM')
    tool=BRepClass3d_SolidClassifier(body);samples=0
    def test(pt,expected):
        nonlocal samples
        tool.Perform(gp_Pnt(*pt),.0000001)
        demand(tool.State()==(TopAbs_IN if expected else TopAbs_OUT),'MATERIAL')
        samples+=1
    for feature in (slot,boss):
        is_slot=feature['kind']=='slot'
        center=np.array(feature['center']);h=feature['depth'];r=feature['diameter']/2
        data=[];sidearea=0.
        demand(abs(center@n-lo[2])<.00002 and near((center@M.T-lo)[:2],feature['uv']),'PLACEMENT')
        demand(near(feature['normal'],n) and abs(feature['tilt_deg']-math.degrees(math.acos(np.clip(n[2],-1,1))))<.00001,'NORMAL')
        demand(feature['termination'] in (('blind','through') if is_slot else ('raised',)),'TERMINATION')
        for fid in feature['walls']:
            wall=faces[fid];a=BRepAdaptor_Surface(wall)
            bounds=projected_bounds(wall,M)[:,2]-lo[2]
            demand(near(bounds,[-h,0.] if is_slot else [0.,h]),'WALL_SPAN')
            prop=GProp_GProps();BRepGProp.SurfaceProperties_s(wall,prop)
            sidearea+=prop.Mass()
            if a.GetType()==GeomAbs_Cylinder:
                cylinder=a.Cylinder()
                direction=np.array(cylinder.Axis().Direction().Coord())
                demand(abs(direction@n)>1.-1.e-9 and abs(cylinder.Radius()-r)<.00001,'CYLINDER')
                demand((wall.Orientation()==TopAbs_REVERSED)==is_slot,'CYLINDER_ROLE')
                p=np.array(cylinder.Location().Coord());p+=n*(lo[2]-p@n)
                if not any(near(p,x) for x in data):data.append(p)
        demand(near(np.mean(data,axis=0),center),'CENTER')
        demand(len(data)==(2 if is_slot else 1),'SUPPORT_CENTRES')
        straight=np.linalg.norm(data[-1]-data[0])
        demand(abs(straight+2*r-feature['length'])<.00002,'TRUE_LENGTH')
        demand(abs(sidearea-(2*straight+2*math.pi*r)*h)<.001,'SIDE_AREA')
        if is_slot:
            major=unit(data[1]-data[0]);major*=(-1 if major@u< -1e-8 or (abs(major@u)<=1e-8 and major@v<0) else 1)
            demand(near(major,feature['axis']) and abs(feature['in_plane_deg']-math.degrees(math.atan2(major@v,major@u)))<.00001,'IN_PLANE_AXIS')
        else:
            major=u
            demand(near(n,feature['axis']),'BOSS_AXIS')
        minor=np.cross(n,major)
        # Check both sides of the wall, near its start and end and at mid-height.
        for frac in (.08,.5,.92):
            loc=center+n*h*frac*(-1 if is_slot else 1)
            test(loc,not is_slot)
            for axis,extent in [(major,straight/2+r),(minor,r)]:
                for sign in (-1,1):
                    test(loc+axis*(extent-.0005)*sign,not is_slot)
                    test(loc+axis*(extent+.0005)*sign,is_slot)
        for d in (-.5,0,.5):
            test(center+d*r*minor+(-n if is_slot else n)*(h+.001),feature['termination']=='blind')
    return body,slot,boss,M,samples


def cross_section(body,slot,boss):
    c=np.array(slot['center']);b=np.array(boss['center']);n=np.array(slot['normal'])
    axis=unit(b-c);sight=np.cross(axis,n)
    # Independent of BRepAlgoAPI_Section used by the writer. Intersect the
    # solid with a broad planar face, then recover the actual material wires.
    cutter=BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*c),gp_Dir(*sight)),-100000,100000,-100000,100000).Face()
    op=BRepAlgoAPI_Common(body,cutter)
    demand(op.IsDone(),'BOOLEAN')
    section=op.Shape();prop=GProp_GProps();BRepGProp.SurfaceProperties_s(section,prop)
    target=[]
    for edge in _shapes(section,TopAbs_EDGE):
        a=BRepAdaptor_Curve(TopoDS.Edge(edge))
        t=GCPnts_QuasiUniformDeflection(a,.00018)
        demand(t.IsDone(),'CUT_CURVE')
        p=np.array([t.Value(i+1).Coord() for i in range(t.NbPoints())])@np.array([axis,n]).T
        if len(p)>1 and np.linalg.norm(np.ptp(p,axis=0))>1.e-7:target.append(sh.LineString(p))
    demand(target and prop.Mass()>0,'CUT_EMPTY')
    return sh.union_all(target),prop.Mass(),axis


def ink(doc,prefix,f,origin):
    found=[];hidden=[]
    for e in doc.modelspace():
        if e.dxf.layer not in (prefix,prefix+'-HID'):continue
        demand(on(doc,e) and e.dxf.linetype=='BYLAYER','VISIBILITY')
        if e.dxftype()=='ARC':
            demand(prefix=='V03' and near(e.dxf.extrusion,np.array([0.,0.,1.])),'ARC_EXTRUSION')
            a=e.dxf.start_angle;b=e.dxf.end_angle
            if b<a:b+=360
            ts=np.deg2rad(np.linspace(a,b,361))
            p=np.array(e.dxf.center)[:2]+np.c_[np.cos(ts),np.sin(ts)]*e.dxf.radius
        else:p=poly(e)
        dest=hidden if e.dxf.layer.endswith('-HID') else found
        dest.append(sh.LineString(p*f-origin))
    for group in (found,hidden):
        demand(abs(sum(a.length for a in group)-sh.union_all(group).length)<.00001,'OVERLAP')
    return sh.union_all(found),sh.union_all(hidden),len(found)+len(hidden)


def equal_ink(a,b,tol,code):
    demand(a.difference(b.buffer(tol)).length<.0001 and b.difference(a.buffer(tol)).length<.0001,code)


def check_angles_and_lengths(doc,f,s,measured,expected,angles,section,origin):
    live={row['id']:row for row in measured if row['kind']=='DIM'}
    native=list(doc.modelspace().query('DIMENSION'))
    demand(len(native)==len(live)==11,'NATIVE_COUNT')
    def plain(t):
        return re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','D',t.strip().replace('\\U+00B0','°'))
    checked=[]
    for e in native:
        row=live[e.dxf.handle];q=e.override()
        demand(on(doc,e) and e.dxf.text in ('<>','','%%c<>','%%C<>') and abs(q.get('dimlfac',1.)-1)<1.e-9,'OVERRIDE')
        value=e.get_measurement()
        demand([plain(x) for x in block_texts(e)]==[plain(x) for x in row['values']] and len(row['values'])==1,'CACHE')
        display=plain(row['values'][0]);amount=float(display.rstrip('°').lstrip('D').replace(',','.'))
        first,second=[np.array(x)[:2]*f for x in (e.dxf.defpoint2,e.dxf.defpoint3)]
        if e.dxf.dimtype&7==5:
            center=np.array(e.dxf.defpoint4)[:2]*f
            slot=abs(center[0]/s-272.)<.0001
            key='slot-angle' if slot else 'tilt-angle'
            demand(key in angles,'ANGLE_COUNT')
            bearing,cw=angles.pop(key)
            delta=101. if cw else (55. if bearing>65 else 64.)
            demand(near(center/s,[272. if slot else 346.,delta]),'ANGLE_ANCHOR')
            demand(abs(value-bearing)<.00001 and abs(math.degrees(row['measure'])-bearing)<.00001,'ANGLE')
            fixed,tilted=(second,first) if cw else (first,second)
            t=math.radians(-bearing if cw else bearing)
            demand(near((fixed-center)/s,[36.,0.]) and near((tilted-center)/s,36*np.array([math.cos(t),math.sin(t)])),'ANGLE_WITNESS')
            demand(display.endswith('°') and abs(amount-bearing)<.00501,'ANGLE_DISPLAY')
        else:
            demand(e.dxf.dimtype&7==0 and abs(value-row['measure'])<.000001,'LINEAR')
            axis=round(e.dxf.angle/90)%2
            candidates=[]
            for name,(ax,target,a,b) in expected.items():
                if ax!=axis or abs(value*f-target)>.00003:continue
                if name=='slot-depth':
                    if all(sh.Point(pt-origin).distance(section)<.00005 for pt in (first,second)):candidates.append(name)
                elif min(np.linalg.norm(np.array([a,b])-[first,second]),np.linalg.norm(np.array([b,a])-[first,second]))<.00005:
                    candidates.append(name)
            demand(len(candidates)==1,'DIMENSION_BINDING')
            key=candidates[0];expected.pop(key)
            demand((key=='boss-dia')==display.startswith('D') and abs(amount-value)<(.0000501 if f>1 else .00501),'DIMENSION_VALUE')
        checked.append(dict(kind=key,display=display))
    demand(not expected and not angles,'MISSING_DIM')
    return checked


def check(step,key,reg,plane,doc,measured):
    body,slot,boss,M,samples=support(step,reg,plane)
    u,v,n=M;f=25.4 if key=='US-M' else 1.;s=doc.header['$LTSCALE']*f
    demand(doc.units==(1 if f>1 else 4),'UNITS')
    words=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    demand('REV   1.6.3' in words and any(t.startswith('SOURCE   '+reg['sha256'][:12].upper()) for t in words)
           and any(t.startswith(key+'   /') for t in words),'IDENTITY')
    row=next(q for q in measured if q['kind']=='TABLE')['rows'];verify_table(doc,row)
    demand([x[0] for x in row[2:]]==['P0','U','N'],'DATUM_HEADERS')
    for i,ref in enumerate([np.array(slot['origin'])/f,u,n]):
        data=np.array([float(t.replace(',','.')) for t in row[2+i][1:]])
        demand(near(data,ref,.00000501 if not i else .000000501),'DATUM_TABLE')
    box=projected_bounds(body,M)[:,:2]
    a_origin=np.array([143.,199.])*s-box.mean(0)
    A,h1,count1=ink(doc,'V01',f,a_origin)
    report=view(step,M,A)
    actual=projection(body,n,u,hidden=True);outside=projection(body,n,u)
    target=sh.union_all(uncovered(actual,outside,.003)) if not actual.is_empty else sh.LineString()
    equal_ink(h1,target,.018,'HIDDEN_EDGE')
    section,area,e=cross_section(body,slot,boss)
    b_origin=np.array([143.,84.])*s-np.array(section.bounds).reshape(2,2).mean(0)
    B,h2,count2=ink(doc,'V02',f,b_origin)
    demand(h2.is_empty,'SECTION_HIDDEN')
    equal_ink(B,section,.001,'SECTION_EDGE')
    polygons=[]
    for h in doc.modelspace().query('HATCH'):
        demand(on(doc,h) and h.dxf.layer=='CUT-FILL','HATCH_LAYER')
        pts=[np.array(a.vertices)[:,:2]*f-b_origin for a in h.paths]
        poly0=sh.Polygon(pts[0],pts[1:]);demand(poly0.is_valid,'HATCH_INVALID')
        polygons.append(poly0)
    demand(polygons and abs(sum(p.area for p in polygons)-area)<max(.001,area*.000002),'HATCH_AREA')
    equal_ink(sh.union_all([p.boundary for p in polygons]),section,.001,'HATCH_LOCATION')
    c_origin=np.array([331.,227.])*s
    C,h3,count3=ink(doc,'V03',f,c_origin)
    L=slot['length'];r=slot['diameter']/2;run=L/2-r
    capsule=sh.LineString([[-run,0],[run,0]]).buffer(r,quad_segs=180)
    equal_ink(C,capsule.boundary,.0005,'SLOT_ARCS')
    demand(h3.is_empty and count3==4,'TRUE_SHAPE')
    expected={}
    for item,label,idx in ((slot,'slot',0),(boss,'boss',1)):
        point=M[:2]@item['center']+a_origin
        for axis in (0,1):
            corner=box[0].copy();corner[1-axis]=box[idx,1-axis]
            expected[label+'-'+'UV'[axis]]=(axis,item['uv'][axis],corner+a_origin,point)
    origin=M[:2]@slot['center']+a_origin
    support_center=np.array([e@boss['center'],n@boss['center']])+b_origin
    top=support_center+[0.,boss['depth']];offset=np.array([boss['diameter']/2,0.])
    expected['boss-dia']=(0,boss['diameter'],top-offset,top+offset)
    expected['boss-height']=(1,boss['depth'],support_center+offset,top+offset)
    expected['slot-depth']=(1,slot['depth'],None,None)
    expected['slot-length']=(0,L,c_origin-[L/2,0],c_origin+[L/2,0])
    expected['slot-width']=(1,2*r,c_origin+[run,-r],c_origin+[run,r])
    phi=math.degrees(math.acos(min(1,abs(u@slot['axis']))))
    beta=math.degrees(math.acos(min(1,abs(n[2]))))
    negative=v@slot['axis']<0
    angles={'slot-angle':(90-phi if phi<8 else phi,not negative if phi<8 else negative),
            'tilt-angle':(90-beta if beta<8 else beta,False)}
    dims=check_angles_and_lengths(doc,f,s,measured,expected,angles,B,b_origin)
    return dict(profile=key,views=[count1,count2,count3],material_samples=samples,cut_mm2=area,dimensions=dims,visibility=report)


def audit(step,folder,key,plane):
    folder=Path(folder);native=folder/'native'
    doc=ezdxf.readfile(native/'readback.dxf');m=read(native/'measured.json')
    reg=read(folder/'registration.json')
    evidence=check(step,key,reg,plane,doc,m)
    p=read(folder/'proof.json')
    extra_geometry(p,doc);dimension_clearance(doc,m)
    page=analyze(folder)
    demand(not page['flags'],'PAPER_COLLISION')
    plot=plotted(native/'sheet.pdf',p)
    demand(not plot['failures'],'PLOT_MISSING '+str(plot['examples'][:2]))
    gaps=voids(doc,native/'sheet.pdf')
    return dict(**evidence,status='REVIEW',approved=False,paper=page,plot=plot,voids=gaps,sha256=digest(step),
        dwg=digest(native/'sheet.dwg'),pdf=digest(native/'sheet.pdf'),dxf=digest(native/'readback.dxf'))
