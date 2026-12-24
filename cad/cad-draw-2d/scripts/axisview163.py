"""True shape of the support face and a registered section through the same axis.
An isolated component view never implies that all assembly features are visible."""
from pathlib import Path
import math
import numpy as np,shapely as sh
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.gp import gp_Dir,gp_Pnt,gp_Ax2,gp_Pln
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopoDS import TopoDS
from OCP.BRepCheck import BRepCheck_Analyzer
from draft_sheet import Page,centre,ratio
from layout158 import choose as scale
from draft_sources import require,paths
from layout156 import dimension
from model157 import exact_ring
from face160 import _outline,_frame
from repair_views import lines
from section156 import resolved
from incline163 import load,g,unit,faces_of,outward,basis
from native14 import digest
from shapely.ops import polylabel


def trim(f,F):
    ow=BRepTools.OuterWire_s(f)
    P=sh.Polygon(exact_ring(ow,f,F[:2].T),
                 [exact_ring(w,f,F[:2].T) for w in g.sub(f,TopAbs_WIRE,TopoDS.Wire) if not w.IsSame(ow)])
    require(P.is_valid and P.area>1.e-8,'INVALID_WIRE')
    return P


def cut(body,point,F,background):
    u,v,n=F;level=point@n
    box=np.array(g.bbox(body)).reshape(2,3);R=np.linalg.norm(box[1]-box[0])*2+5
    plane=gp_Pln(gp_Pnt(*point),gp_Dir(*n))
    tool=BRepBuilderAPI_MakeFace(plane,-R,R,-R,R).Face()
    common=BRepAlgoAPI_Common(body,tool)
    require(common.IsDone(),'SECTION_INTERSECT')
    polygons=[trim(f,F) for f in faces_of(common.Shape())]
    require(polygons,'EMPTY_SLICE')
    material=sh.union_all(polygons,grid_size=.000001)
    require(material.is_valid and material.area>.000001,'MATERIAL')
    half=material.boundary;trace=paths(half)
    rings=[dict(outer=np.array(p.exterior.coords),holes=[np.array(t.coords) for t in p.interiors],
                item=1,hatch=[45.,math.sqrt(2)*2.15]) for p in sh.get_parts(material) if p.geom_type=='Polygon']
    rear=[]
    if background:
        frame=gp_Ax2(gp_Pnt(*(point-R*(u+v+n))),gp_Dir(*n),gp_Dir(*u))
        block=BRepPrimAPI_MakeBox(frame,2*R,2*R,R).Shape()
        op=BRepAlgoAPI_Common(body,block)
        require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'SECTION_VOLUME')
        visible=resolved(op.Shape(),n,u)
        require(not visible.is_empty,'NO_RETAINED_INK')
        # Use the true cut boundary once. Distinct projected edges remain separate.
        avoid=half.buffer(.0012)
        for edge in lines(sh.line_merge(visible.difference(half))):
            if edge.length>.00001 and edge.difference(avoid).length>.000001:
                rear.append(np.array(edge.coords))
    return dict(name='A-A',paths=trace+rear,tags=['CUT']*len(trace)+['BACK']*len(rear),
                rings=rings,proof=dict(level=level,material=material.area))


def support(body,record):
    face=faces_of(body)[record['face']-1]
    if record['view']=='AUX':
        normal=outward(face);ff=_frame(normal)
        polygon=trim(face,ff)
        # Principal edge orientation avoids presenting a long flange diagonally.
        P=np.array(polygon.minimum_rotated_rectangle.exterior.coords)
        sides=np.diff(P,axis=0);long=sides[np.argmax(np.linalg.norm(sides,axis=1))]
        u=unit(long@ff[:2])
        if u[np.argmax(abs(u))]<0:u=-u
        ff=np.array([u,np.cross(normal,u),normal])
        polygon=trim(face,ff);L=np.sqrt(polygon.area)
        core=polylabel(polygon,tolerance=max(.01,L*.015))
        yz=np.array(g.BRepAdaptor_Surface(face).Plane().Location().Coord())@normal
        centre=np.array(core.coords[0])@ff[:2]+yz*normal
        record.update(centre=centre.tolist(),normal=normal.tolist(),faceframe=ff.tolist(),
                      direction=(-normal).tolist(),cutframe=[u.tolist(),normal.tolist(),(-ff[1]).tolist()])
    ff=np.array(record['faceframe'])
    paths_=_outline(face,ff)
    # A full circular rim requires the exact four support points, even at 20:1.
    from incline163 import edges_of,BRep_Tool,BRepAdaptor_Curve
    j=0
    for e in edges_of(face):
        if BRep_Tool.Degenerated_s(e) or BRep_Tool.IsClosed_s(e,face):continue
        curve=BRepAdaptor_Curve(e)
        if curve.GetType().name=='GeomAbs_Circle' and abs(curve.LastParameter()-curve.FirstParameter()-math.tau)<1.e-7:
            c=curve.Circle()
            angle=np.linspace(0.,math.tau,4*max(32,math.ceil(len(paths_[j])/4))+1)
            paths_[j]=np.array(c.Location().Coord())@ff[:2].T+c.Radius()*np.c_[np.cos(angle),np.sin(angle)]
        j+=1
    return dict(name='FACE',paths=paths_,proof={})


def orientation(t):
    a=np.array(t['direction'])
    polar=math.degrees(math.acos(np.clip(a[2],-1.,1.)))
    az=math.degrees(math.atan2(a[1],a[0]))%360 if np.linalg.norm(a[:2])>1.e-7 else None
    return polar,az


def text_rows(p,t):
    def vector(a):return '   '.join(f'{0 if abs(x)<.000005 else x:.5f}' for x in a)
    def point(a):return '   '.join(p.number(x,5) for x in a)
    def deg(x):return p.number(x*p.factor,4)
    angle,az=orientation(t)
    tip='PLANE NORMAL' if t['view']=='AUX' else 'AXIS'
    rows=['P   XYZ    '+point(t['centre']),tip+'   '+vector(t['direction']),
          'Z ANG   '+deg(angle)+'     AZ   '+('N/A' if az is None else deg(az))+'   DEG']
    if t['view']=='RING':
        rows.extend(['CUT CENTRE   /   NOT AN END','LOCAL LIMITS   /   OPEN CORNERS','ENDS AND DEPTH UNRESOLVED'])
    elif t['view']=='AXIAL':
        rows.extend(['Q   XYZ    '+point(t['end']),'P-Q   '+p.number(t['length'],5)+'   '+p.unit.upper(),
                     'TO FACE NORMAL    '+deg(t['tilt'])+'   DEG'])
    else:
        rows.extend(['U   '+vector(t['faceframe'][0]),'V   '+vector(t['faceframe'][1]),'P   CUT POINT ON FACE' if t['view']=='AUX' else 'P   SECTION CENTRE'])
    return rows


def make(step,key,title,feature,number=1,background=None):
    root,models=load(step);body=models[feature['body']-1];t=dict(feature)
    if background is None:background=(len(models)==1 and t['view']=='AXIAL')
    require(not background or len(models)==1,'NO_ASSEMBLY_BACKGROUND')
    t['background']=bool(background)
    if t['view']=='RING':
        left=cut(body,np.array(t['centre']),np.array(t['faceframe']),False)
        left['name']='NORMAL SLICE'
    else:left=support(body,t)
    frame=np.array(t['cutframe']);pt=np.array(t['centre'])
    right=cut(body,pt,frame,background)
    if t['view']=='RING':
        from focus158 import clip
        # Clip contours before the fill. Never convert a crop boundary into a part edge.
        radius=3.4*t['radius'];t['crop']=radius;t['index_on_crop']=True
        def local(view,F):
            mid=F[:2]@pt
            part=clip(view,sh.box(*(mid-radius),*(mid+radius)))
            require(part['paths'] and part['rings'],'EMPTY_CROP')
            return part
        left=local(left,np.array(t['faceframe']));right=local(right,frame)
    boxes=[np.vstack(x['paths']) for x in (left,right)]
    spans=[np.ptp(q,axis=0) for q in boxes]
    s=scale(max(max(w/139,h/117) for w,h in spans),key)
    if 'crop' in t:s=scale(t['crop']*2/117,key)
    t['scale']=s
    t['thin']=[i+1 for i,span in enumerate(spans) if min(span)/s<8 or max(span)/s<26]
    if t['view']!='AUX':require(2*t['radius']/s>=1.7,'DIAMETER_NEEDS_DETAIL')
    require(min(min(a)/s for a in spans)>1.95,'SLENDER_VIEW_NEEDS_DETAIL')
    p=Page(key,title,s,dict(sha256=digest(step)),'AXIS STUDY' if t['view']!='AUX' else 'AUXILIARY',number)
    p.job['purpose']='Mechanical A3 review'
    for e in p.entities:
        if e.get('value')=='REV   1.5.4':e['value']='REV   1.6.3'
    p.notes=['REV   1.6.3' if x=='REV   1.5.4' else x for x in p.notes]
    p.line(220,36,220,269);p.line(25,84,415,84)
    p.text(33,256,('LOCAL SLICE' if t['view']=='RING' else 'TRUE FACE')+'   /   '+t['id'],3.5)
    p.text(228,256,'A-A    /    '+('SECTION' if background else 'REMOVED SECTION'),3.5)
    p.text(350,256,'BODY  '+str(t['body']),3.3)
    # Coordinates in model units. A-A is rotated to put the specimen axis upright.
    def place(view,F,xy):
        if 'crop' not in t:return p.locate(view,xy)
        mid=F[:2]@pt
        placed=p.locate(view,np.array(xy)+(centre(view)-mid)/s)
        from multi159 import corner
        offset=t['crop']
        corner(p,placed['origin'],[*list(mid-offset),*list(mid+offset)],4.,2.5)
        return placed
    a=place(left,np.array(t['faceframe']),[125,170]);b=place(right,frame,[315,170])
    o=a['origin'];O=b['origin']
    u,v,n=np.array(t['faceframe'])
    c=(np.array([pt@u,pt@v])+o)/s;lo,hi=a['bounds']/s
    require(np.all(c>=lo-.01) and np.all(c<=hi+.01),'CENTRE_NOT_ON_SUPPORT')
    if 'crop' in t:lo[0],hi[0]=125-t['crop']/s,125+t['crop']/s
    p.line(lo[0]-5,c[1],hi[0]+5,c[1],'center')
    for x in (lo[0]-5,hi[0]+5):
        p.line(x,c[1]-3.5,x,c[1]+2,'outline')
        for d in (-1.,1.):p.line(x,c[1]+2,x+d,c[1]-.7,'fine')
        lift=4.2
        if t['view']=='AUX' and abs(hi[1]-c[1]-6)<6.7:lift=max(lift,hi[1]-c[1]+3.5)
        p.text(x-1.4,c[1]+lift,'A',3.4)
    p.line(c[0],c[1]-3,c[0],c[1]+3,'center')
    q=frame[:2]@pt+O
    low,high=b['bounds']/s
    p.line(q[0]/s,low[1]-3,q[0]/s,high[1]+3,'center')
    if t['view']=='AUX':
        p.dimension(a,0,-15);p.dimension(a,1,-14)
    else:
        # Witnesses are points on the two real generators, not on the projected ellipse.
        z=q-[0,t['witness']];delta=np.array([t['radius'],0])
        dimension(p,'V02',z-delta,z+delta,[z[0],b['bounds'][0,1]-15*s],0,'diameter',True)
        start=np.array([pt@u,pt@v])+o;ink=boxes[0]+o
        for k in ([] if 'crop' in t else range(2)):
            limits=a['bounds'][:,k]
            side=int(start[k]-limits[0]<min(18*s,np.ptp(limits)/2))
            subset=ink[abs(ink[:,k]-limits[side])<.00001];point=subset[np.argmin(subset[:,1-k])]
            if abs(point[k]-start[k])/s<9:continue
            base=(start+point)*.5
            base[1-k]=a['bounds'][0,1-k]-s*(15 if k==0 else 16)
            dimension(p,'V01',point,start,base,k,'location')
    rows=text_rows(p,t)
    for i,label in enumerate(rows):p.text(32+195*(i//3),72-(i%3)*13,label,3.2)
    p.routes.append(t)
    return p,t
