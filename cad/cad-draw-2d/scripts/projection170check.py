"""Plate audit from trimmed wires, wall extents and directional depth jumps.
No HLR, input request, creator paths, proof.json or draft DXF are used as a geometry oracle.
"""
from pathlib import Path
import math,re
import ezdxf
import numpy as np
import shapely as sh
from OCP.BRepAdaptor import BRepAdaptor_Curve,BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Line,GeomAbs_Circle,GeomAbs_Plane,GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_EDGE,TopAbs_WIRE,TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from oracle156 import _shapes
from oracle157 import _scene,_bounds
from native14 import read,digest
from audit156 import on,poly
from intent_marks import dims
from sizecheck157 import verify_table

EPS=1.e-5


def check(test,reason):
    if not test:raise ValueError('CHECK170_'+reason)


def same(a,b):
    return np.max(abs(np.subtract(a,b)))<EPS


def _lines(items):
    return sh.union_all([sh.LineString(q) for q in items],grid_size=1.e-7)


def _closed(wire):
    """Read straight edges and the centre/radius/midpoint of true semicircles."""
    straight=[];rounds=[]
    for edge in _shapes(wire,TopAbs_EDGE):
        curve=BRepAdaptor_Curve(TopoDS.Edge(edge))
        a,b=curve.FirstParameter(),curve.LastParameter()
        if curve.GetType()==GeomAbs_Line:
            straight.append(np.array([curve.Value(u).Coord()[:2] for u in (a,b)]))
        else:
            check(curve.GetType()==GeomAbs_Circle,'TRIMMED_CURVE')
            c=curve.Circle()
            x,y=c.Location().Coord()[:2]
            check(abs(c.Axis().Direction().Z())>1.-1.e-9,'SKEW_ROUND')
            if abs(b-a-math.tau)<1.e-7:rounds.append([x,y,c.Radius()])
            else:
                check(abs(b-a-math.pi)<1.e-7,'ARC_SPAN')
                mid=curve.Value((a+b)/2).Coord()[:2]
                rounds.append([x,y,c.Radius(),*mid])
    return straight,rounds


def _model(step):
    solids,boxes,_=_scene(str(step.resolve()),digest(step))
    check(len(solids)==1 and same(boxes[0,0],[0.,0.,0.]),'STOCK')
    L,W,T=boxes[0,1]
    ends={};walls=[];floors=[]
    for obj in _shapes(solids[0],TopAbs_FACE):
        face=TopoDS.Face(obj)
        s=BRepAdaptor_Surface(face)
        if s.GetType()==GeomAbs_Cylinder:
            cylinder=s.Cylinder()
            check(abs(cylinder.Axis().Direction().Z())>1.-1.e-9 and
                  face.Orientation()==TopAbs_REVERSED,'CYLINDER_DIRECTION')
            lo,hi=_bounds(face)
            walls.append([*cylinder.Location().Coord()[:2],cylinder.Radius(),lo[2],hi[2]])
            continue
        check(s.GetType()==GeomAbs_Plane,'UNSUPPORTED_SURFACE')
        n=np.array(s.Plane().Axis().Direction().Coord())
        if face.Orientation()==TopAbs_REVERSED:n=-n
        check(max(abs(n))>1.-1.e-9,'SKEW_PLANE')
        if abs(n[2])<.5:continue
        z=s.Plane().Location().Z()
        if EPS<z<T-EPS:
            check(n[2]>.99,'REAR_FLOOR')
            floors.append(z);continue
        key=int(n[2]>.5)
        check(abs(z-key*T)<EPS and key not in ends,'END_FACE')
        ends[key]=face
    check(set(ends)=={0,1},'BOTH_ENDS')
    top=ends[1];outer=BRepTools.OuterWire_s(top)
    rim,arcs=_closed(outer)
    back,other=_closed(BRepTools.OuterWire_s(ends[0]))
    boundary=_lines(rim)
    check(not arcs and not other and boundary.equals(_lines(back)),'OUTER_PROFILE')
    check(all(min(abs(line[1]-line[0]))<EPS for line in rim),'NON_AXIAL_EDGE')
    plate=sh.build_area(boundary)
    check(plate.geom_type=='Polygon' and same(plate.bounds,[0,0,L,W]),'FRONT_BOUNDS')
    cuts=[];lines=list(rim);curves=[]
    for edge in sh.get_parts(sh.box(0,0,L,W).difference(plate)):
        if edge.is_empty:continue
        x,y,X,Y=edge.bounds
        check(edge.equals(sh.box(x,y,X,Y)),'RECTANGULAR_EDGE')
        corners=any(same(p,0) for p in (x,L-X)) and any(same(p,0) for p in (y,W-Y))
        cuts.append(('STEP' if corners else 'EDGE',x,y,X-x,Y-y,T))
    def take(ring):
        hits=[i for i,a in enumerate(walls) if same(a[:3],ring[:3]) and abs(a[4]-T)<EPS]
        check(len(hits)==1,'TRIMMED_WALL')
        return walls.pop(hits[0])[3]
    for wire in _shapes(top,TopAbs_WIRE):
        if wire.IsSame(outer):continue
        segs,rings=_closed(wire)
        lines.extend(segs);curves.extend(rings)
        if len(rings)==2 and len(segs)==2 and all(len(a)==5 for a in rings):
            u,v=rings
            check(abs(u[2]-v[2])<EPS and abs(take(u))+abs(take(v))<EPS,'SLOT_DEPTH')
            dx,dy=abs(np.subtract(u[:2],v[:2]))
            check(min(dx,dy)<EPS<max(dx,dy),'SLOT_AXIS')
            mid=np.mean([u[:2],v[:2]],axis=0)
            for c in (u,v):
                check(np.dot(c[3:]-mid,c[:2]-mid)>0,'SLOT_ARC')
            cuts.append(('S-X' if dx>dy else 'S-Y',*mid,max(dx,dy)+2*u[2],2*u[2],T))
        else:
            check(len(rings)==1 and len(rings[0])==3 and not segs,'OPENING')
            x,y,r=rings[0]
            z=take(rings[0])
            if abs(z)<EPS:cuts.append(('THRU',x,y,2*r,None,T))
            else:
                hits=[i for i,wall in enumerate(walls) if same(wall[:2],[x,y])]
                found=[i for i,k in enumerate(floors) if abs(k-z)<EPS]
                check(found,'NO_FLOOR');floors.pop(found[0])
                if hits:
                    check(len(hits)==1,'AMBIGUOUS_BORE')
                    _,_,r2,a,b=walls.pop(hits[0])
                    check(abs(a)<EPS and abs(b-z)<EPS and r2<r,'BORE_STEP')
                    cuts.append(('CB',x,y,2*r2,2*r,T-z));curves.append([x,y,r2])
                else:cuts.append(('BLIND',x,y,2*r,None,T-z))
    check(not walls and not floors,'UNACCOUNTED_WALL_OR_FLOOR')
    refs=[(_lines(lines),sh.LineString())]
    for axis in (0,1):
        # Side-view depth discontinuities come from the foremost segment in each
        # open interval. A back notch must not appear as a visible shoulder.
        edges=[q[:,[axis,1-axis]] for q in rim]
        stations=sorted(set(round(float(p[0]),7) for q in edges for p in q))
        depths=[]
        for a,b in zip(stations,stations[1:]):
            pos=(a+b)/2
            depths.append(max(q[0,1] for q in edges if min(q[:,0])<pos<max(q[:,0])))
        seen=[stations[0],stations[-1]]+[stations[i] for i in range(1,len(stations)-1)
                                           if abs(depths[i]-depths[i-1])>EPS]
        def point(x,z):return [x,-z] if axis==0 else [-z,x]
        def vertical(x,z1=0.,z2=T):return [point(x,z1),point(x,z2)]
        def cap(x1,x2,z):return [point(x1,z),point(x2,z)]
        visible=_lines([vertical(x) for x in seen]+[cap(stations[0],stations[-1],z) for z in (0,T)])
        hidden=[vertical(x) for x in stations if x not in seen]
        for k,x,y,a,b,d in cuts:
            if k in ('STEP','EDGE'):continue
            c=(x,y)[axis]
            length=b if k in ('CB',('S-Y','S-X')[axis]) else a
            hidden.extend(vertical(c+t*length/2,T-d,T) for t in (-1,1))
            if k in ('BLIND','CB'):hidden.append(cap(c-length/2,c+length/2,T-d))
            if k=='CB':hidden.extend(vertical(c+t*a/2,0,T-d) for t in (-1,1))
        refs.append((visible,sh.difference(_lines(hidden),visible,grid_size=1.e-7)))
    return (L,W,T),refs,curves,cuts


def _compare(actual,expected,tag):
    got=_lines(actual)
    check(abs(sum(sh.LineString(p).length for p in actual)-got.length)<EPS,'DUPLICATE_'+tag)
    missing=expected.difference(got.buffer(EPS)).length
    extra=got.difference(expected.buffer(EPS)).length
    check(max(missing,extra)<EPS,tag+f' missing={missing:.7g} extra={extra:.7g}')
    return float(missing),float(extra)


def _views(doc,f,origins,refs,curves):
    circles=sum(len(c)==3 for c in curves)
    arcs=len(curves)-circles
    pending=curves.copy();reports=[]
    strokes=[[[],[]] for i in range(3)]
    for e in doc.modelspace():
        d=e.dxf;name=d.layer.upper()
        if not name.startswith('V'):continue
        check(re.fullmatch(r'V0[123](-HID)?',name),'UNKNOWN_VIEW')
        i=int(name[2])-1;hidden=name.endswith('-HID')
        check(on(doc,e) and d.color==256 and d.linetype.upper()=='BYLAYER','VISIBILITY')
        layer=doc.layers.get(d.layer)
        check(layer.dxf.linetype.upper()==('SHORT-HIDDEN' if hidden else 'CONTINUOUS'),'LINETYPE')
        check(layer.dxf.lineweight==(13 if hidden else 25) and layer.dxf.color==7 and
              d.lineweight==-1 and abs(d.ltscale-1.)<EPS,'STROKE_STYLE')
        if hidden:
            pattern=doc.linetypes.get(layer.dxf.linetype).pattern_tags.tags
            dash=[t.value for t in pattern if t.code==49]
            check(len(dash)==2 and same(dash,[2.9,-1.1]),'DASH_PATTERN')
        check(not d.hasattr('extrusion') or d.extrusion.isclose((0,0,1)),'EXTRUSION')
        if e.dxftype() in ('CIRCLE','ARC'):
            check(i==0 and not hidden and abs(d.center.z)<EPS,'ROUND_LAYER')
            x,y=np.array(d.center)[:2]*f-origins[0]
            data=[x,y,d.radius*f]
            if e.dxftype()=='ARC':
                check(abs((d.end_angle-d.start_angle)%360.-180.)<EPS,'SWEEP')
                mid=math.radians(d.start_angle+90.)
                data.extend([x+data[2]*math.cos(mid),y+data[2]*math.sin(mid)])
            hit=[j for j,c in enumerate(pending) if len(c)==len(data) and same(c,data)]
            check(len(hit)==1,'WRONG_ROUND_OR_SWEEP')
            pending.pop(hit[0])
        else:
            check(e.dxftype() in ('LINE','LWPOLYLINE'),'NONLINEAR_ENTITY')
            if e.dxftype()=='LINE':check(abs(d.start.z)+abs(d.end.z)<EPS,'ELEVATION')
            else:check(abs(d.elevation)<EPS,'ELEVATION')
            strokes[i][int(hidden)].append(poly(e)*f-origins[i])
    check(not pending,'MISSING_NATIVE_ROUND')
    for i,((a,b),(v,h)) in enumerate(zip(strokes,refs)):
        mv,ev=_compare(a,v,'VISIBLE_'+str(i+1))
        mh,eh=_compare(b,h,'HIDDEN_'+str(i+1))
        reports.append(dict(visible=len(a)+(len(curves) if not i else 0),hidden=len(b),missing_mm=mv,extra_mm=ev,
                   hidden_missing_mm=mh,hidden_extra_mm=eh,linear_mm=v.length,hidden_mm=h.length))
    return dict(views=reports,circles=circles,arcs=arcs)


def _mask(cut):
    k,x,y,a,b,d=cut
    if k in ('STEP','EDGE'):return sh.box(x,y,x+a,y+b)
    if k in ('S-X','S-Y'):
        delta=np.array([a-b,0] if k=='S-X' else [0,a-b])/2.
        return sh.LineString([[x,y]-delta,[x,y]+delta]).buffer(b/2,quad_segs=96)
    return sh.Point(x,y).buffer((b if k=='CB' else a)/2,quad_segs=96)


def _markers(doc,raw,f,origins,s,cuts,refs,T):
    tables=[t['rows'] for t in raw if t['kind']=='TABLE']
    check(len(tables)==1,'TABLE')
    table=tables[0];verify_table(doc,table)
    check(len(table)==len(cuts)+2 and table[1]==['REF','TYPE','X','Y','A','B','Z'],'FEATURE_COUNT')
    check(table[0][0]=='LOWER LEFT   /   '+('IN' if f>1 else 'MM'),'TABLE_DATUM')
    masks=[_mask(cut) for cut in cuts]
    labels={};pending=set(range(len(cuts)))
    for e in doc.modelspace().query('TEXT'):
        if not re.fullmatch(r'F[0-9]+',e.dxf.text):continue
        check(e.dxf.text not in labels and on(doc,e) and abs(e.dxf.rotation)<EPS,'LABEL_VISIBILITY')
        labels[e.dxf.text]=e
    check(len(labels)==len(cuts),'LABEL_COUNT')
    supported=[]
    def match(cut,values):
        for a,b in zip(cut[1:],values,strict=True):
            if a is None:
                if b!='-':return False
            elif not re.fullmatch(r'[0-9]+(?:[,.][0-9]+)?',b) or abs(a-f*float(b.replace(',','.')))>f*(.0000051 if f>1 else .000051):
                return False
        return True
    for ref,kind,*values in table[2:]:
        hits=[i for i in pending if cuts[i][0]==kind and match(cuts[i],values)]
        check(len(hits)==1 and ref in labels,'TABLE_SUPPORT '+ref)
        i=hits[0];pending.remove(i)
        d=labels.pop(ref).dxf
        evidence=[t for t in raw if t['kind']=='TEXT' and t['text']==ref]
        check(len(evidence)==1 and same(np.array(d.insert)[:2]*f,np.array(evidence[0]['box'][:2])*f),'LABEL_POSITION')
        bb=np.array(evidence[0]['box']).reshape((2,2))*f-origins[0]
        anchor=sh.Point(bb.mean(0))
        dist=masks[i].distance(anchor)/s
        # Compare actual ink centre with all competing features.
        check(dist<19. and all(m.distance(anchor)>dist*s for j,m in enumerate(masks) if j!=i),'WRONG_FEATURE_LABEL '+ref)
        supported.append(dict(id=ref,type=kind,distance_mm_on_paper=round(dist,4)))
    check(not labels and not pending,'LABEL_ORPHAN')
    expected=[]
    for (k,x,y,a,b,d),mask in zip(cuts,masks):
        if k in ('STEP','EDGE'):continue
        x0,y0,x1,y1=mask.bounds
        expected.extend([origins[0]+[[x0-1.8*s,y],[x1+1.8*s,y]],origins[0]+[[x,y0-1.8*s],[x,y1+1.8*s]]])
    for view in (1,2):
        axes={}
        for cut in cuts:
            if cut[0] not in ('THRU','BLIND','CB'):continue
            c=cut[view];axes[c]=max(axes.get(c,0.),cut[5] if cut[0]=='BLIND' else T)
        for c,depth in axes.items():
            uv=np.array([[c,-T-1.6*s],[c,depth-T+1.6*s]])
            if view==2:uv=uv[:,::-1]
            if sh.LineString(uv).intersection(sh.union_all(refs[view])).length>EPS:continue
            expected.append(uv+origins[view])
    actual=[]
    for e in doc.modelspace():
        if e.dxf.layer.lower() in ('center','short_axis'):
            check(on(doc,e) and e.dxftype()=='LINE' and e.dxf.linetype.upper()=='BYLAYER','CENTRE_STYLE')
            actual.append(poly(e)*f)
    _compare(actual,_lines(expected),'CENTRE_SUPPORT')
    check(len(expected)==len(actual),'CENTRE_COUNT')
    return dict(supported_labels=supported,axes=len(actual))


def _foreign(doc,f,origins,refs):
    """Unexpected linework on a frame or ad hoc layer can still spoil a drawing."""
    regions=[]
    for (v,_),origin in zip(refs,origins,strict=True):
        regions.append(sh.box(*(np.array(v.bounds)+np.tile(origin,2))))
    for e in doc.modelspace():
        if e.dxf.layer.upper().startswith('V') or e.dxf.layer.lower() in ('center','short_axis'):continue
        if e.dxftype() in ('TEXT','DIMENSION','ACAD_TABLE'):continue
        if e.dxftype()=='LINE':pts=poly(e)
        elif e.dxftype()=='LWPOLYLINE' and not (e.has_arc or e.has_width):
            pts=np.array(e.get_points('xy'))
            if e.closed:pts=np.vstack([pts,pts[0]])
        else:raise ValueError('CHECK170_UNMANAGED_ENTITY')
        stroke=sh.LineString(pts*f)
        check(all(not q.intersects(stroke) for q in regions),'UNMANAGED_STROKE')


def _plot(pdf,s,origins,refs,curves):
    """Sample the STEP topology, not the proposed drawing, on the actual print."""
    from draft_check import plotted
    evidence=dict(scale=s,views=[])
    for j,((v,h),o) in enumerate(zip(refs,origins,strict=True)):
        name=f'V{j+1:02d}'
        visible=[np.array(g.coords) for g in sh.get_parts(v) if g.length>EPS]
        hidden=[np.array(g.coords) for g in sh.get_parts(h) if g.length>EPS]
        if j==0:
            for c in curves:
                x,y,r=c[:3]
                if len(c)==3:start,span=0.,math.tau
                else:start,span=math.atan2(c[4]-y,c[3]-x)-math.pi/2,math.pi
                steps=max(64,math.ceil(span*math.sqrt(r/(.008*s))))
                angles=np.linspace(start,start+span,steps+1)
                visible.append([x,y]+np.c_[np.cos(angles),np.sin(angles)]*r)
        evidence['views'].append(dict(layer=name,origin=o,paths=visible,layers=[name]*len(visible),hidden=hidden))
    result=plotted(pdf,evidence)
    check(not result['failures'],'PLOT_FROM_STEP '+str(result['examples'][:3]))
    return result


def inspect(step,doc,raw,key,projection,pdf=None):
    """Inspect a reopened drawing. No geometry arguments apart from the STEP."""
    step=Path(step)
    check(key in ('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M') and projection in ('first','third'),'SETTINGS')
    size,refs,curves,cuts=_model(step)
    L,W,T=size
    f=25.4 if key=='US-M' else 1.
    check(doc.units==(1 if f>1 else 4),'UNITS')
    s=float(doc.header['$LTSCALE'])*f
    check(.01<s<1000,'SCALE')
    anchors=np.array([[170,175],[170,77],[47,175]] if projection=='first' else [[135,122],[135,219],[257,122]])
    origins=anchors*s-.5*np.array([[L,W],[L,-T],[-T,W]])
    texts=[e for e in doc.modelspace().query('TEXT') if on(doc,e)]
    report=_views(doc,f,origins,refs,curves)
    for prefix in ['REV   1.7.0','SOURCE   '+digest(step)[:12].upper(),key+'   /   01',projection.upper()+' ANGLE']:
        check(sum(e.dxf.text.startswith(prefix) for e in texts)==1,'HEADER '+prefix)
    for i,(label,offset) in enumerate([('01    FRONT',[-L/2,W/2+10*s]),
                 ('02    TOP',[-L/2,T/2+9*s]),('03  RIGHT',[-12*s,W/2+10*s])]):
        items=[e for e in texts if e.dxf.text==label]
        check(len(items)==1 and same(np.array(items[0].dxf.insert)[:2]*f,anchors[i]*s+offset),'VIEW_LABEL '+label)
    report.update(_markers(doc,raw,f,origins,s,cuts,refs,T))
    marks=dims(doc,f)
    check(len(marks)==3 and all(on(doc,e) for e in doc.modelspace().query('DIMENSION')),'DIMENSIONS')
    for amount,axis,view in ((L,0,0),(W,1,0),(T,0,2)):
        def supports(m):
            return (m['axis']==axis and abs(m['amount']-amount)<EPS and
                    all(sh.Point(m[name]-origins[view]).distance(refs[view][0])<EPS for name in ('a','b')))
        hits=[i for i,m in enumerate(marks) if supports(m)]
        check(len(hits)==1,'SIZE_OR_DATUM')
        marks.pop(hits[0])
    _foreign(doc,f,origins,refs)
    if pdf is not None:
        report['step_plot']=_plot(pdf,s,origins,refs,curves)
        report['pdf_sha256']=digest(pdf)
    report.update(profile=key,projection=projection,stock_mm=list(map(float,size)),dimensions=3,
                  status='REVIEW',approved=False,method='trimmed wires, wall depths, directional depth changes')
    return report


def audit(step,folder,key,projection):
    """Read native files only. Verify the PDF against STEP paths when supplied."""
    folder=Path(folder);step=Path(step)
    if (folder/'page').is_dir():folder=folder/'page'
    n=folder/'native'
    source=digest(step)
    pdf=n/'sheet.pdf'
    report=inspect(step,ezdxf.readfile(n/'readback.dxf'),read(n/'measured.json'),key,projection,pdf if pdf.is_file() else None)
    report['plot_checked']=pdf.is_file()
    check(source==digest(step),'SOURCE_CHANGED')
    report.update(step_sha256=source,dwg_sha256=digest(n/'sheet.dwg'),dxf_sha256=digest(n/'readback.dxf'))
    return report
