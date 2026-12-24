"""Geometry of parallel, offset sections. Millimetres; orthonormal frame rows U,V,N."""
from pathlib import Path
from collections import defaultdict,Counter
import itertools,math
import numpy as np,shapely as sh
from OCP.BRep import BRep_Builder,BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepTools import BRepTools,BRepTools_WireExplorer
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopoDS import TopoDS,TopoDS_Compound
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Pnt
from derive14 import load,g
from draft_sources import bores,features,require,paths
from section156 import resolved
from section152 import assign
from repair_views import lines,uncovered
from native14 import digest

def frame_of(code):
    require(len(code)==2 and all(x in 'XYZ' for x in code) and code[0]!=code[1],'AXES')
    u,n=[np.eye(3)['XYZ'.index(x)] for x in code]
    return np.array([u,np.cross(n,u),n])
def bounds(box,frame):
    center=box.mean(0)@frame.T;r=np.abs(frame)@(box[1]-box[0])*.5
    return np.array([center-r,center+r])
def inventory(step):
    src=Path(step);source=digest(src)
    body,solids=load(src)
    require(0<len(solids)<=30 and all(BRepCheck_Analyzer(s).IsValid() for s in solids),'STEP_INVALID')
    boxes=np.array([g.bbox(s) for s in solids]).reshape(-1,2,3)
    box=np.vstack([boxes[:,0].min(0),boxes[:,1].max(0)])
    kinds=Counter(g.BRepAdaptor_Surface(f).GetType().name.replace('GeomAbs_','') for f in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))
    return body,solids,boxes,box,dict(sha256=source,solids=len(solids),box=box,boxes=boxes,surfaces=dict(kinds),faces=sum(kinds.values()))
def plan(source,variant=0,count=3):
    """Suggest a route from axial features and occupied component envelopes. No validation output is read."""
    body,solids,boxes,box,info=source
    require(2<=count<=6,'LEG_COUNT')
    cyl=bores(body);rows=[]
    for u,n in itertools.permutations('XYZ',2):
        frame=frame_of(u+n);extent=bounds(box,frame);w,h,d=extent[1]-extent[0]
        if min(w,h,d)<.1:continue
        holes=features(cyl,frame)
        score=np.log(w/h)*.3+np.log(w*d)*.25+np.log(w*h)*.35+.22*np.log(1+len(holes))-.45*abs(np.log(h/d))
        rows.append((score,u+n,holes,extent))
    _,code,holes,ext=sorted(rows,reverse=True)[variant%len(rows)]
    frame=frame_of(code)
    bx=np.array([bounds(b,frame) for b in boxes]);lo,hi=ext;w,h,_=hi-lo
    stations=[lo[0]+w*((i+.034*(-1)**i)/count) for i in range(1,count)]
    levels=[];reasons=[]
    for j,(a,b) in enumerate(zip([lo[0]]+stations,stations+[hi[0]])):
        pos=(a+b)/2
        levels0=[item['uv'][1] for item in holes if a+.015*w<item['uv'][0]<b-.015*w]
        depth=lo[1]+h*([.375,.59,.436,.662,.392,.545][j])
        near=[p for p in bx if p[0,0]<pos<p[1,0]]
        opts=[]
        for y in levels0+[depth,lo[1]+h*.5]+[q[:,1].mean() for q in near]:
            if min(abs(y-lo[1]),abs(y-hi[1]))<h*.056 or (levels and abs(y-levels[-1])<.066*h):continue
            if np.min(abs(bx[:,:,1]-y))<.0003:continue
            span=sum(q[0,1]<y<q[1,1] for q in near)
            score=span+1.25*levels0.count(y)-abs(y-depth)/h
            opts.append((score,float(y),'bore' if y in levels0 else 'envelope'))
        if not opts:
            y=lo[1]+h*(.34 if levels[-1]>lo[1]+h*.5 else .67);reason='envelope'
        else:_,y,reason=max(opts)
        levels.append(round(float(y),6));reasons.append(reason)
    return dict(axes=code,turns=[round(float(a),6) for a in stations],levels=levels,choice=reasons,source=info['sha256'])
def decode(source,route):
    frame=frame_of(route['axes']);box=source[3];lo,hi=bounds(box,frame)
    require(route['source']==source[4]['sha256'],'WRONG_STEP')
    edges=[lo[0]-1.,*route['turns'],hi[0]+1.]
    ys=route['levels']
    require(2<=len(ys)<=6 and len(edges)==len(ys)+1 and np.isfinite(edges+ys).all(),'ROUTE_SIZE')
    require(np.all(np.diff(edges)>.08) and all(lo[0]<a<hi[0] for a in edges[1:-1]),'ROUTE_BACKTRACK')
    require(all(lo[1]+.0001<y<hi[1]-.0001 for y in ys) and min(abs(np.diff(ys)))>.01,'DEPTH_CHANGE')
    return frame,[(float(a),float(b),float(y)) for a,b,y in zip(edges,edges[1:],ys)]
def combine(shapes):
    builder=BRep_Builder();out=TopoDS_Compound();builder.MakeCompound(out)
    for shape in shapes:builder.Add(out,shape)
    return out
def exact_ring(w,face,screen):
    chain=[];it=BRepTools_WireExplorer(w,face)
    while it.More():
        edge=it.Current();it.Next()
        if BRep_Tool.Degenerated_s(edge):continue
        sample=GCPnts_QuasiUniformDeflection(g.BRepAdaptor_Curve(edge),.00035)
        require(sample.IsDone() and sample.NbPoints()>=2,'UNSAMPLED_CURVE')
        pts=np.array([sample.Value(i).Coord() for i in range(1,sample.NbPoints()+1)])@screen
        if edge.Orientation()==g.TopAbs_REVERSED:pts=pts[::-1]
        require(not chain or np.linalg.norm(chain[-1]-pts[0])<.006,'DISCONNECTED_WIRE')
        chain.extend(pts if not chain else pts[1:])
    require(len(chain)>2 and np.linalg.norm(chain[-1]-chain[0])<.006,'CUT_WIRE_OPEN')
    chain[-1]=chain[0];return chain
def material(cut,frame,y):
    u,v,n=frame;polys=[];screen=np.array([u,-n]).T
    for f in g.sub(cut,g.TopAbs_FACE,g.TopoDS.Face):
        bs=np.array(g.bbox(f)).reshape((2,3))
        if np.max(abs(bs@v-y))>2.e-5:continue
        ow=BRepTools.OuterWire_s(f)
        poly=sh.Polygon(exact_ring(ow,f,screen),[exact_ring(w,f,screen) for w in g.sub(f,TopAbs_WIRE,TopoDS.Wire) if not ow.IsSame(w)])
        require(poly.is_valid and poly.area>0,'INVALID_CUT_FACE')
        polys.append(poly)
    return sh.union_all(polys,grid_size=.00001) if polys else sh.Polygon()
def section(source,route):
    _,solids,boxes,box,info=source
    frame,bands=decode(source,route)
    u,v,n=frame;k=int(np.argmax(abs(v)))
    bnd=bounds(box,frame);cells=defaultdict(list);edges=[];projs=[];stats=[]
    for a,b,y in bands:
        window=sh.box(a,-bnd[1,2]-1,b,-bnd[0,2]+1)
        lo,hi=box+np.array([[-1.],[1.]])
        if v[k]>0:hi[k]=y
        else:lo[k]=-y
        keep=BRepPrimAPI_MakeBox(gp_Pnt(*lo),gp_Pnt(*hi)).Shape()
        retained=[];pieces=[]
        for idx,body in enumerate(solids,1):
            z=np.sort(boxes[idx-1]@v)
            if min(abs(z-y))<.0001:raise ValueError('COINCIDENT_STATION '+str(idx))
            if z[0]>y:continue
            if z[1]<y:retained.append(body);continue
            op=BRepAlgoAPI_Common(body,keep)
            require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'HALF_SPACE_BOOLEAN')
            shape=op.Shape()
            retained.extend(g.sub(shape,g.TopAbs_SOLID,g.TopoDS.Solid))
            mat=material(shape,frame,y)
            if mat.is_empty:continue
            # Only original model edges are strokes. Window edges belong to hatch cells alone.
            trace=mat.boundary.intersection(window)
            portion=mat.intersection(window)
            if trace.length>1e-6:edges.append(trace)
            if portion.area>1e-7:
                for p in sh.get_parts(portion):
                    if p.geom_type=='Polygon' and p.area>1e-7:cells[idx].append(p);pieces.append(p)
        require(pieces and retained,'EMPTY_LEG '+str(round(y,5)))
        whole=combine(retained) if len(retained)>1 else retained[0]
        line=resolved(whole,v,u).intersection(window)
        projs.extend(lines(line))
        stats.append(dict(y=y,area=sum(p.area for p in pieces),count=len(pieces)))
    boundary=sh.union_all(edges,grid_size=1.e-5)
    seen=sh.union_all(projs,grid_size=1.e-5)
    regions={idx:sh.union_all(ps,grid_size=1.e-5) for idx,ps in cells.items()}
    require(len(solids)==1 or len(regions)>1,'ASSEMBLY_CUT_NEEDS_TWO_COMPONENTS')
    styles,_=assign(regions)
    rings=[]
    for idx,geom in regions.items():
        for polygon in sh.get_parts(geom):
            rings.append(dict(outer=np.array(polygon.exterior.coords),holes=[np.array(x.coords) for x in polygon.interiors],item=idx,hatch=styles[idx]))
    cuts=paths(sh.line_merge(boundary))
    background=[]
    cover=boundary.buffer(.0011)
    for chain in lines(sh.line_merge(seen.difference(boundary))):
        if chain.length>1.e-5 and chain.difference(cover).length>1e-6:
            background.append(np.asarray(chain.coords))
    recovered=[]
    if route.get('probe',False):
        from ray157 import reinforce,supports
        image=sh.union_all([sh.LineString(p) for p in cuts+background])
        recovered,tests=reinforce(solids,frame,bands,image,list(regions.values()))
        image=sh.union_all([image]+[sh.LineString(p) for p in recovered])
        recovered.extend(supports(solids,frame,bands,image))
        background.extend(recovered)
    return dict(name='SECTION A-A',paths=cuts+background,rings=rings,tags=['CUT']*len(cuts)+['BACK']*len(background),
                proof=dict(stations=stats,ids=sorted(regions),behind=len(background),probed=len(recovered)))
def single_strokes(rows):
    """One trace per exact path within a view and visibility class. Never snap close vertices."""
    seen=set();out=[]
    for xy in rows:
        key=sh.normalize(sh.LineString(xy)).wkb
        if key in seen:continue
        seen.add(key);out.append(xy)
    return out


def views(source,route):
    body,solids,boxes,box,info=source
    frame,bands=decode(source,route);u,v,n=frame;result=[]
    for name,axis,right in [('FRONT',n,u),('TOP',v,u),('RIGHT',u,-n)]:
        axisframe=np.array([right,np.cross(axis,right),axis])
        hidden=resolved(body,axis,right,hidden=True)
        if route.get('occlusion',False):
            from ray157 import resolve_front
            face,covered,tests=resolve_front(body,axis,right)
            hidden=sh.line_merge(sh.union_all([hidden,covered],grid_size=.00001))
            info.setdefault('occlusion_probes',{})[name]=tests
        else:face=resolved(body,axis,right)
        if route.get('gap160',False):
            from gap160 import recover
            face,evidence=recover(body,solids,axis,right,face,hidden)
            info.setdefault('gap160',{})[name]=evidence
        require(not face.is_empty,'EMPTY_ORTHO')
        dashed=[np.asarray(c.coords) for c in uncovered(hidden,face,.003) if c.length>.002] if not hidden.is_empty else []
        result.append(dict(name=name,paths=single_strokes(paths(face)),hidden=single_strokes(dashed),frame=axisframe,exact_box=bounds(box,axisframe)[:,:2],proof={}))
    result.append(section(source,route))
    return result
