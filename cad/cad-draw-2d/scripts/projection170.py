"""STEP-first plate projections. The request only names measured cuts and supplies sheet metadata."""
from pathlib import Path
import math, subprocess
import ezdxf
import numpy as np
import shapely as sh
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape,HLRBRep_Sharp,HLRBRep_OutLine
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.GeomAbs import GeomAbs_Circle,GeomAbs_Line,GeomAbs_Plane
from brief161parse import footprint
from draft_sheet import Page,ratio,scale_for
from draft_sources import paths
from native14 import backend,digest
from detail151 import table
from draft154 import save
from derive14 import g,load
from oracle157 import _bounds


def need(ok,code):
    if not ok:raise ValueError('PROJECTION170_'+code)


def _measure(cut,stock):
    """Each disconnected void touching the front is a single candidate in this language."""
    lo,hi=_bounds(cut)
    ext=hi-lo
    L,W,T=stock
    need(abs(hi[2]-T)<1.e-6,'REAR_CUT')
    x,y=(lo[:2]+hi[:2])/2
    a,b,depth=ext
    walls=[]
    for face in g.sub(cut,g.TopAbs_FACE,g.TopoDS.Face):
        s=g.BRepAdaptor_Surface(face)
        if s.GetType()==GeomAbs_Plane:continue
        need(s.GetType()==g.GeomAbs_Cylinder and abs(s.Cylinder().Axis().Direction().Z())>.999999999,'NOT_AXIAL')
        walls.append((s.Cylinder().Radius(),_bounds(face)))
    if not walls:
        x,y=lo[:2]
        touch=sum(int(abs(k)<1.e-6) for k in [x,y,L-hi[0],W-hi[1]])
        need(touch in (1,2) and abs(depth-T)<1.e-6,'INTERIOR_OR_PARTIAL_STEP')
        kind='corner' if touch==2 else 'notch'
        vol=a*b*depth
    elif abs(a-b)>1.e-6:
        kind='slot_x' if a>b else 'slot_y'
        a,b=max(a,b),min(a,b)
        need(abs(depth-T)<1.e-6 and all(abs(r*2-b)<1.e-6 for r,_ in walls),'SLOT_WALL')
        vol=(math.pi*b*b/4+(a-b)*b)*T
    else:
        diam=sorted(set(round(2*r,8) for r,_ in walls))
        need(len(diam)<=2 and abs(diam[-1]-a)<1.e-6,'BORE_WALL')
        if len(diam)==2:
            kind='counterbore'
            a,b=diam
            need(abs(depth-T)<1.e-6,'BLIND_COUNTERBORE')
            depth=T-min(q[0,2] for r,q in walls if abs(r*2-b)<1.e-6)
            vol=math.pi*(a*a*T+(b*b-a*a)*depth)/4
        else:
            kind='through' if abs(depth-T)<1.e-6 else 'blind'
            b=None
            vol=math.pi*a*a*depth/4
    prop=GProp_GProps();BRepGProp.VolumeProperties_s(cut,prop,1.e-9,True,False)
    need(abs(prop.Mass()-vol)<max(.000001,vol*1.e-8),'VOID_VOLUME')
    return dict(kind=kind,x=x,y=y,a=a,b=b,depth=depth)


def _bind(req,solid):
    """Measure stock and features first. A stale ID table must stop the run before plotting."""
    lo,stock=_bounds(solid)
    need(max(abs(lo))<1.e-6 and max(abs(stock-req['stock_mm']))<1.e-6,'STOCK')
    op=BRepAlgoAPI_Cut(BRepPrimAPI_MakeBox(*stock).Shape(),solid)
    need(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'VOID_BOOLEAN')
    voids=[_measure(c,stock) for c in g.sub(op.Shape(),g.TopAbs_SOLID,g.TopoDS.Solid)]
    bound=[]
    def close(a,b):
        if a is None or b is None:return a is b
        return abs(a-b)<1.e-6
    for f in req['features']:
        hits=[i for i,v in enumerate(voids) if v['kind']==f['kind'] and
              all(close(v[key],f[key]) for key in ('x','y','a','b','depth'))]
        need(len(hits)==1,'NO_UNIQUE_VOID '+f['id'])
        bound.append(dict(voids.pop(hits[0]),id=f['id']))
    need(not voids and len({v['id'] for v in bound})==len(bound),'UNREGISTERED_OR_DUPLICATE')
    return dict(stock_mm=stock.tolist(),features=bound)


def _projection(body,name,n,u,concealed=False):
    """Exact 3D HLR intervals, mapped to the local view. No request or feature input."""
    engine=HLRBRep_Algo()
    engine.Add(body)
    engine.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*n),gp_Dir(*u))))
    engine.Update();engine.Hide()
    result=HLRBRep_HLRToShape(engine)
    rot=np.array([u,np.cross(n,u)]).T
    lines=[];rounds=[]
    for visible in (True,False):
        runs=[];circles={}
        for kind in (HLRBRep_Sharp,HLRBRep_OutLine):
            obj=result.CompoundOfEdges(kind,visible,True)
            if obj.IsNull():continue
            for edge in g.sub(obj,g.TopAbs_EDGE,g.TopoDS.Edge):
                c=g.BRepAdaptor_Curve(edge)
                low,high=c.FirstParameter(),c.LastParameter()
                ends=np.array([c.Value(t).Coord() for t in (low,high)])@rot
                if c.GetType()==GeomAbs_Circle:
                    ring=c.Circle()
                    normal=np.array(ring.Axis().Direction().Coord())
                    if abs(normal@n)>.99999999:
                        need(name=='FRONT','SIDE_ROUND')
                        centre=np.array(ring.Location().Coord())@rot
                        sweep=math.degrees(high-low)
                        angles=None
                        if abs(sweep-360.)>1.e-6:
                            if normal@n<0:ends=ends[::-1]
                            angles=tuple(round(math.degrees(math.atan2(y,x))%360.,8)%360. for x,y in ends-centre)
                            need(abs((angles[1]-angles[0])%360.-sweep)<1.e-6,'ARC_DIRECTION')
                        key=(*np.round(centre,7),round(ring.Radius(),7),angles)
                        circles[key]=(centre,ring.Radius(),angles)
                        continue
                    # An edge-on arc may turn back between its two ends. Include
                    # its exact stationary parameters even if HLR did not split it.
                    need(abs(normal@n)<1.e-9,'OBLIQUE_ARC')
                    basis=ring.Position()
                    ab=np.array([basis.XDirection().Coord(),basis.YDirection().Coord()])@rot
                    axis=int(np.argmax(np.linalg.norm(ab,axis=0)))
                    t0=math.atan2(ab[1,axis],ab[0,axis])
                    start=math.ceil((low-t0)/math.pi)
                    last=math.floor((high-t0)/math.pi)
                    for j in range(start,last+1):
                        t=t0+j*math.pi
                        ends=np.vstack([ends,np.array(c.Value(t).Coord())@rot])
                    ends=ends[[np.argmin(ends[:,axis]),np.argmax(ends[:,axis])]]
                else:need(c.GetType()==GeomAbs_Line,'NONLINEAR_PROFILE')
                if np.max(abs(ends[1]-ends[0]))>1.e-7:runs.append(sh.LineString(ends))
        lines.append(sh.union_all(runs,grid_size=1.e-8))
        rounds.append(circles)
    rear=[v for k,v in rounds[1].items() if k not in rounds[0]]
    need(concealed or not rear,'REAR_ONLY_CURVE')
    # Priority is exact line support, not a buffered band cutting off adjoining strokes.
    hid=sh.difference(lines[1],lines[0],grid_size=1.e-8)
    need(concealed or name!='FRONT' or hid.is_empty,'UNEXPECTED_REAR_STROKE')
    def chains(g):
        return paths(sh.line_merge(g).simplify(1.e-8,preserve_topology=False)) if not g.is_empty else []
    out=dict(name=name,paths=chains(lines[0]),hidden=chains(hid),proof={'source':'STEP_HLR'})
    if concealed:out['rear']=rear
    return out,list(rounds[0].values())


def views(step):
    """Extract all three projections from a fresh read even if a caller still owns a builder."""
    root,solids=load(Path(step))
    need(len(solids)==1 and BRepCheck_Analyzer(root).IsValid(),'SINGLE_SOLID')
    face,rounds=_projection(root,'FRONT',[0,0,1],[1,0,0])
    top,_=_projection(root,'TOP',[0,1,0],[1,0,0])
    right,_=_projection(root,'RIGHT',[1,0,0],[0,0,-1])
    return solids[0],face,rounds,top,right


def labels(p,measured,q):
    s=p.s;origin=q['origin'];L,W,T=measured['stock_mm']
    masks=[];features=[];axes=[]
    board=sh.box(0,0,L,W)
    for f in measured['features']:
        k=f['kind'];x,y=f['x'],f['y']
        mask=footprint(f)
        masks.append(mask);features.append(f)
        if k in ('corner','notch'):
            board=board.difference(mask);continue
        x0,y0,x1,y1=mask.bounds
        for a,b in [([x0-1.8*s,y],[x1+1.8*s,y]),([x,y0-1.8*s],[x,y1+1.8*s])]:
            p.add('line',p=(origin+a).tolist(),q=(origin+b).tolist(),layer='center')
            axes.append(sh.LineString([a,b]))
    occupied=[];avoid=sh.union_all(axes)
    for k,(f,m) in enumerate(zip(features,masks)):
        x0,y0,x1,y1=m.bounds;x=(x0+x1)/2;y=(y0+y1)/2
        w=(len(f['id'])*3.3+1.)*s;h=4.8*s
        choices=[]
        if f['kind'] in ('corner','notch'):choices.append((x,y))
        for pad in (1.5,4,7):
            for a,b in [(x1,y1),(x0,y1),(x1,y0),(x0,y0)]:
                sign=1 if a>x else -1;up=1 if b>y else -1
                choices.extend([(a+sign*(w/2+s*pad),b+up*h*.15),
                                (a+sign*w*.2,b+up*(h/2+s*pad))])
        for tx,ty in choices:
            box=sh.box(tx-w/2,ty-h/2,tx+w/2,ty+h/2)
            if f['kind'] in ('corner','notch'):
                if not (m.buffer(-.4*s).covers(box) or board.buffer(-.8*s).covers(box)):continue
            elif not board.buffer(-.8*s).covers(box):continue
            if any(t.intersects(box) for i,t in enumerate(masks) if i!=k):continue
            if any(t.intersects(box) for t in occupied) or avoid.intersects(box.buffer(.3*s)):continue
            if f['kind'] not in ('corner','notch') and m.intersects(box):continue
            # A free rectangle is still ambiguous when another feature is nearer.
            point=sh.Point(tx,ty)
            if any(other.distance(point)<m.distance(point)+1.4*s for i,other in enumerate(masks) if i!=k):continue
            occupied.append(box)
            p.text((tx+origin[0]-w*.38)/s,(ty+origin[1])/s-1.5,f['id'],3.)
            break
        else:raise ValueError('BRIEF161_LABEL_NO_SPACE '+f['id'])


def prepare(req,step,folder,title):
    key=req['profile'];first=req['projection']=='first'
    need(key in ('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M') and
         req['projection'] in ('first','third'),'PROFILE_OR_PROJECTION')
    folder=Path(folder);sha=digest(step)
    solid,face,curves,top,right=views(step)
    measured=_bind(req,solid)
    L,W,T=measured['stock_mm']
    s=scale_for(max(L/180,W/112,T/21),key)
    need(L/s>=80 and W/s>=42 and T/s>=5,'NO_READABLE_SCALE')
    p=Page(key,title,s,dict(sha256=sha),'PLATE   /   STUDY',1)
    for e in p.entities:
        if e.get('value')=='REV   1.5.4':e['value']='REV   1.7.0'
    p.notes=['REV   1.7.0' if a=='REV   1.5.4' else a for a in p.notes]
    p.text(141,278,('FIRST' if first else 'THIRD')+' ANGLE   /   '+ratio(s),3.5)
    p.line(277,36,277,269,'outline')
    x,y,t,r=(170,175,77,47) if first else (135,122,219,257)
    q=p.locate(face,(x,y));o=q['origin']
    tt=p.locate(top,(x,t))
    rr=p.locate(right,(r,y))
    p.dimension(q,0,-12);p.dimension(q,1,-12);p.dimension(rr,0,-12)
    p.text(x-L/2/s,y+W/2/s+10,'01    FRONT',3.5)
    p.text(x-L/2/s,t+T/2/s+9,'02    TOP',3.5)
    p.text(r-12,y+W/2/s+10,'03  RIGHT',3.5)
    labels(p,measured,q)
    # Project true hole axes through the plate. Merge rows viewed edge-on,
    # and retain visible/hidden edge precedence where a centre would coincide.
    holes=[f for f in measured['features'] if f['kind'] in ('through','blind','counterbore')]
    for view,coord in ((tt,'x'),(rr,'y')):
        ink=sh.union_all([sh.LineString(a) for a in view['paths']+view['hidden']])
        centres={}
        for f in holes:
            depth=f['depth'] if f['kind']=='blind' else T
            centres[f[coord]]=max(depth,centres.get(f[coord],0.))
        for station,depth in sorted(centres.items()):
            pts=np.array([[station,-T-1.6*s],[station,-T+depth+1.6*s]])
            if coord=='y':pts=pts[:,::-1]
            if sh.LineString(pts).intersection(ink).length>.00001:continue
            p.add('line',p=(view['origin']+pts[0]).tolist(),q=(view['origin']+pts[1]).tolist(),layer='center')
    p.text(284,256,'01    /    FEATURE COORDINATES',3.5)
    tag={'through':'THRU','counterbore':'CB','blind':'BLIND','slot_x':'S-X','slot_y':'S-Y','notch':'EDGE','corner':'STEP'}
    rows=[]
    def fmt(n):
        if n is None:return '-'
        t=p.number(n,5 if key=='US-M' else 4)
        need(len(t)<=7,'TABLE_PRECISION')
        return t
    for f in req['features']:
        rows.append([f['id'],tag[f['kind']],*[fmt(f[k]) for k in ('x','y','a','b','depth')]])
    table(p,'LOWER LEFT   /   '+p.unit.upper(),['REF','TYPE','X','Y','A','B','Z'],rows,[12,19,19,19,19,19,19],284,247)
    low=min(133,247-len(p.native['rows'])*9-8)
    p.line(284,low,409,low)
    legend=['XY   FROM STOCK LOWER LEFT','ROUND AND SLOT    /   CENTRE','EDGE AND STEP    /   MIN X Y',
            'EDGE STEP   A = X   B = Y','THRU OR BLIND    A = DIA','BLIND    FLAT FROM FRONT',
            'CB    A = THRU    B = BORE DIA','S-X  S-Y   END TO END BY WIDTH','Z  DEPTH FROM FRONT    '+p.unit.upper()]
    for i,msg in enumerate(legend):p.text(284,low-9-i*9,msg,2.8)
    p.text(32,41,'REFERENCE GEOMETRY   /   MATERIAL AND TOLERANCES NOT SET',2.8)
    proof=p.build(folder)
    dxf=folder/'draft.dxf';doc=ezdxf.readfile(dxf);m=doc.modelspace()
    for pos,radius,ends in curves:
        centre=o+pos
        if ends:
            m.add_arc(centre/p.factor,radius/p.factor,*ends,dxfattribs=dict(layer='V01'))
            start,stop=ends
            if stop<start:stop+=360
        else:
            m.add_circle(centre/p.factor,radius/p.factor,dxfattribs=dict(layer='V01'))
            start,stop=0,360
        angles=np.deg2rad(np.linspace(start,stop,1+int(stop-start)))
        q['paths'].append(np.array(pos)+np.c_[np.cos(angles),np.sin(angles)]*radius)
        q['layers'].append('V01')
    need(sha==digest(step),'SOURCE_CHANGED')
    doc.saveas(dxf);save(folder/'proof.json',proof)
    return proof


def export(req,step,folder,title,dll):
    folder=Path(folder)
    p=prepare(req,step,folder,title)
    n=folder/'native'
    backend(folder/'draft.dxf',n,p['native'],dll)
    subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','2400',n/'sheet.pdf',n/'sheet'],check=True,capture_output=True,timeout=80)



def audit(step,folder,key,projection):
    from projection170check import audit as verify
    return verify(step,folder,key,projection)
