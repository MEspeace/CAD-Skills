"""Supplement the prior review list with per-face STEP evidence, never manufacturing approval."""
from collections import Counter,defaultdict
from pathlib import Path
import math,json,hashlib
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepTools import BRepTools
from OCP.BRepAdaptor import BRepAdaptor_Surface,BRepAdaptor_Curve
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepGProp import BRepGProp
from OCP.GCPnts import GCPnts_AbscissaPoint,GCPnts_QuasiUniformDeflection
from OCP.GProp import GProp_GProps
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_WIRE,TopAbs_EDGE,TopAbs_REVERSED
from OCP.BRepCheck import BRepCheck_Analyzer
from derive14 import load,g
from surface157 import _class,_pairs
from draft_sheet import Page,scale_for
from detail151 import table
from native14 import digest

MODE='FACE EVIDENCE'
HEADER=['FACE','KIND','SIZE','RUN','DEG','EDGE','AREA']
AXES='XYZ'

def need(ok,msg):
    if not ok:raise ValueError('FACE160_'+msg)

def _prior(step,prior):
    if prior is None:
        from size159 import register
        return register(step)
    if isinstance(prior,dict):return prior
    return json.loads(Path(prior).read_text('utf-8-sig'))

def _samples(face,ad):
    result=[]
    for u,v in _pairs(face):
        if not _class(face,u,v):continue
        props=BRepLProp_SLProps(ad,float(u),float(v),1,1e-10)
        if not props.IsNormalDefined():continue
        p=ad.Value(float(u),float(v)).Coord()
        if any(math.dist(r['xyz_mm'],p)<1.e-7 for r in result):continue
        normal=np.asarray(props.Normal().Coord())
        if face.Orientation()==TopAbs_REVERSED:normal=-normal
        result.append(dict(uv=[float(u),float(v)],xyz_mm=list(p),normal=normal.tolist()))
        if len(result)==3:break
    need(result,'NO_VALID_TRIM_INTERIOR')
    return result

def _unit(v):
    a=np.asarray(v,dtype=float);return a/np.linalg.norm(a)

def _feature(face,ad,r,area):
    kind=r['type']
    out=dict(kind='PATCH',axis=None,angle_deg=None,size_mm=None,run_mm=None,
             basis='trim samples only',reason='Confirm surface profile and manufacturing intent.')
    if kind=='Plane':
        n=np.array(ad.Plane().Axis().Direction().Coord())
        p=np.array(ad.Plane().Location().Coord())
        if face.Orientation()==TopAbs_REVERSED:n=-n
        i=int(np.abs(n).argmax())
        out.update(kind='SLOPE',axis=n.tolist(),axis_ref=AXES[i],normal_offset_mm=float(p@n),
                   angle_deg=math.degrees(math.acos(min(1.,abs(n[i])))),basis='analytic plane',
                   reason='Slope measured. Confirm whether a bevel or a functional face is intended.')
    elif kind in ('Cylinder','Cone'):
        s=ad.Cylinder() if kind=='Cylinder' else ad.Cone()
        a=np.array(s.Axis().Direction().Coord())
        p=np.array(s.Location().Coord())
        k=int(np.abs(a).argmax());axis_aligned=np.linalg.norm(np.delete(a,k))<1e-6
        u,v,l,h=map(float,BRepTools.UVBounds_s(face))
        endpoint=[];radius=[]
        for t in (l,h):
            point=np.array(ad.Value(u,t).Coord())
            endpoint.append(float(point@a))
            radius.append(float(np.linalg.norm(np.cross(point-p,a))))
        run=abs(endpoint[1]-endpoint[0])
        out.update(axis=a.tolist(),axis_ref=AXES[k] if axis_aligned else 'OBL',
                   line_origin_mm=(p-a*(p@a)).tolist(),end_stations_mm=endpoint,run_mm=run,
                   end_radii_mm=radius,sweep_deg=math.degrees(v-u),
                   side='IN' if face.Orientation()==TopAbs_REVERSED else 'OUT')
        if kind=='Cylinder':
            d=s.Radius()*2
            ratio=area/(math.pi*d*run) if run>1.e-9 else None
            out.update(kind='CYL' if axis_aligned else 'OBLIQUE',size_mm=float(d),
                       angle_deg=math.degrees(math.acos(min(1.,abs(a[k])))),normal_ref=AXES[k],
                       area_fraction=ratio,basis='analytic cylinder',
                       reason='Supporting diameter and trimmed span only. Do not infer a full bore or a cutting depth.')
        else:
            out.update(kind='CONE',size_mm=max(radius)*2,angle_deg=2*abs(math.degrees(s.SemiAngle())),
                       basis='analytic cone',reason='Confirm countersink, entry direction and transition function.')
    elif kind=='Torus':
        t=ad.Torus();out.update(kind='TORUS',size_mm=float(t.MinorRadius()),run_mm=float(t.MajorRadius()))
    elif kind=='Sphere':
        out.update(kind='SPHERE',size_mm=float(ad.Sphere().Radius()))
    elif kind in ('BezierSurface','BSplineSurface'):
        out.update(kind='SPLINE',degrees=[ad.UDegree(),ad.VDegree()],poles=[ad.NbUPoles(),ad.NbVPoles()])
    return out

def _edge_evidence(face,ownership):
    outer=BRepTools.OuterWire_s(face)
    result=[];length=0.
    for w in g.sub(face,TopAbs_WIRE,TopoDS.Wire):
        trim=dict(outer=w.IsSame(outer),edges=[])
        for e in g.sub(w,TopAbs_EDGE,TopoDS.Edge):
            if BRep_Tool.Degenerated_s(e):
                trim['edges'].append(dict(degenerate=True));continue
            c=BRepAdaptor_Curve(e);a,b=c.FirstParameter(),c.LastParameter()
            L=float(GCPnts_AbscissaPoint.Length_s(c,1.e-7));pts=[list(c.Value(a+(b-a)*i/4).Coord()) for i in range(5)]
            seam=bool(BRep_Tool.IsClosed_s(e,face))
            if not seam:length+=L
            trim['edges'].append(dict(degenerate=False,curve=c.GetType().name[8:],seam=seam,length_mm=L,
                  owners=sorted(ownership[hash(e)]),xyz_mm=pts))
        result.append(trim)
    return result,length

def _model(step,prior):
    step=Path(step);old=_prior(step,prior)
    need(old['sha256']==digest(step),'SOURCE_MISMATCH')
    _,solids=load(step)
    need(len(solids)==1 and BRepCheck_Analyzer(solids[0]).IsValid(),'SINGLE_SOLID')
    faces=list(g.sub(solids[0],g.TopAbs_FACE,g.TopoDS.Face))
    need(len(faces)==len(old['faces']),'FACE_COUNT')
    pending=old['review_faces']
    need(pending==[f['face'] for f in old['faces'] if not f['evidence']] and len(set(pending))==len(pending),'BAD_PRIOR')
    ownership=defaultdict(set)
    for i,face in enumerate(faces,1):
        for e in g.sub(face,TopAbs_EDGE,TopoDS.Edge):ownership[hash(e)].add(i)
    rows=[]
    for j in pending:
        source=old['faces'][j-1];face=faces[j-1];ad=BRepAdaptor_Surface(face)
        kind=ad.GetType().name[8:]
        need(kind==source['type'] and source['face']==j,'FACE_INDEX')
        pr=GProp_GProps();BRepGProp.SurfaceProperties_s(face,pr)
        area=abs(float(pr.Mass()))
        need(abs(source['area_mm2']-area)<max(1.e-7,area*1.e-9),'PRIOR_AREA')
        rings,L=_edge_evidence(face,ownership)
        row=dict(face=j,type=kind,prior_state=source['state'],ref=source.get('ref'),area_mm2=area,
                 bounds_mm=np.array(g.bbox(face)).reshape(2,3).tolist(),wires=rings,perimeter_mm=L,
                 samples=_samples(face,ad),design_approval=False)
        row.update(_feature(face,ad,row,area));rows.append(row)
    record=dict(sha256=old['sha256'],original_faces=len(faces),original_pending=len(rows),
         original_ids=pending,faces=rows,types=dict(Counter(t['type'] for t in rows)),
         kinds=dict(Counter(t['kind'] for t in rows)),approved=False,unit='mm',revision='1.6.0-local')
    return faces,record

def _frame(normal):
    n=_unit(normal);u=_unit(np.cross(np.eye(3)[np.argmin(abs(n))],n))
    return np.array([u,np.cross(n,u),n])

def _outline(face,frame):
    lines=[]
    for e in g.sub(face,TopAbs_EDGE,TopoDS.Edge):
        if BRep_Tool.Degenerated_s(e) or BRep_Tool.IsClosed_s(e,face):continue
        curve=BRepAdaptor_Curve(e)
        fit=GCPnts_QuasiUniformDeflection(curve,.0003)
        need(fit.IsDone(),'TRIM_CURVE')
        pts=np.array([fit.Value(i+1).Coord() for i in range(fit.NbPoints())])@frame[:2].T
        if len(pts)>1 and max(np.ptp(pts,axis=0))>1.e-6:lines.append(pts)
    return lines

def _choose(faces,rows):
    winner=None
    for r in sorted(rows,key=lambda x:-x['area_mm2'])[:32]:
        frame=_frame(r['samples'][0]['normal'])
        lines=_outline(faces[r['face']-1],frame)
        if not lines:continue
        w,h=np.ptp(np.vstack(lines),axis=0)
        if min(w,h)<1.e-4:continue
        score=min(w,h)/max(w,h)**.5
        if winner is None or score>winner[0]:winner=score,r,frame,lines
    need(winner is not None,'NO_PROJECTABLE_TRIM')
    return winner[1:]

def _selection(rows,face,limit):
    result=[face];seen={face['kind']}
    ranking=sorted(rows,key=lambda t:(-t['area_mm2'],t['face']))
    for t in ranking:
        if t['kind'] not in seen:
            seen.add(t['kind']);result.append(t)
    result.extend([t for t in ranking if t not in result])
    return result[:limit]

class FacePage(Page):
    def build(self,folder):
        result=super().build(folder)
        with (Path(folder)/'face160.json').open('x',encoding='utf8') as stream:
            json.dump(self.meta,stream,ensure_ascii=False,allow_nan=False,indent=1)
        return result

def pages(step,key,title,start=2,prior=None):
    faces,info=_model(step,prior);rows=info['faces']
    if not rows:
        info.update(pages=0,shown=0,selected=[])
        return [],info
    representative,axes,lines=_choose(faces,rows)
    wh=np.ptp(np.vstack(lines),axis=0)
    s=scale_for(max(.25,max(wh)/90),key)
    # Only reconsider a genuinely undersized example. Preserve the original
    # projection otherwise. Rotate in its own view plane, never change model size.
    turn=0
    if min(wh)/s<15:
        best=None
        for rec in sorted(rows,key=lambda t:-t['area_mm2'])[:32]:
            mat=_frame(rec['samples'][0]['normal']);raw=_outline(faces[rec['face']-1],mat)
            if not raw:continue
            for a in (0,30,45,60):
                z=math.radians(a)
                rot=np.array([[math.cos(z),math.sin(z)],[-math.sin(z),math.cos(z)]])
                span=np.ptp(np.vstack(raw)@rot,axis=0)
                scale=scale_for(max(.1,max(span)/90),key)
                w,b=sorted(span/scale)
                score=(w>=15. and b>=45.,w>=15.,min(w,50.),b)
                if best is None or score>best[0]:
                    oriented=mat.copy();oriented[:2]=rot.T@mat[:2]
                    best=(score,rec,oriented,[x@rot for x in raw],span,scale,a)
        _,representative,axes,lines,wh,s,turn=best
        need(min(wh)/s>=15.,'ENLARGEMENT_REQUIRED')
        info['turn_deg']=turn
    limit=2 if s<.12 else 3 if s<.17 else 4 if s<.24 else 6 if s<.3 else 8 if s<.5 else 10 if s<1 else 14
    selected=_selection(rows,representative,limit)
    info.update(pages=1,shown=len(selected),selected=[t['face'] for t in selected],
                projected_face=representative['face'],frame=axes.tolist(),projection_span_mm=wh.tolist())
    p=FacePage(key,title,s,info,MODE,start)
    for q in p.entities:
        if q.get('value','').startswith('REV   '):q['value']='REV   1.6.0'
    p.notes=['REV   1.6.0' if v.startswith('REV   ') else v for v in p.notes]
    p.line(163,36,163,269)
    p.text(32,257,'TRIM PROJECTION   /   F'+str(representative['face']))
    p.text(32,244,'BOUNDARY ONLY   /   LOCAL UV VIEW',2.8)
    view=p.locate(dict(paths=lines,name='TRIM',proof=dict(face=representative['face'])),[99.,170.])
    p.dimension(view,0,-11);p.dimension(view,1,-11)
    p.text(32,90,'PROJECTED SPANS   /   '+p.unit.upper())
    p.text(32,76,'FACE COUNT   '+str(len(rows))+'   /   '+str(len(faces)),2.8)
    p.text(32,62,'FULL REGISTER   FACE160.JSON',2.8)
    p.text(32,48,'CHECK TOLERANCES AND FUNCTION',2.8)
    p.text(169,257,'SOURCE FACE ID   /   '+str(len(selected))+' SHOWN   /   '+str(len(rows))+' REVIEW')
    def fmt(v):
        if v is None:return '-'
        val=('%0.4f'%v).rstrip('0').rstrip('.')
        return val.replace('.',',') if key=='DE-M' else val
    f=p.factor;data=[]
    for r in selected:
        data.append([str(r['face']),r['kind'],fmt(None if r['size_mm'] is None else r['size_mm']/f),
                     fmt(None if r['run_mm'] is None else r['run_mm']/f),fmt(r['angle_deg']),
                     fmt(r['perimeter_mm']/f),fmt(r['area_mm2']/f**2)])
        p.items.append(dict(face=r['face'],type=r['type']))
    table(p,'TRIMMED FACES    /    '+p.unit.upper()+'    /    AREA '+p.unit.upper()+'2',HEADER,data,[23,34,33,32,33,39,44],169,249)
    p.text(169,81,'CYL AND CONE    SIZE = DIA     RUN = AXIAL SPAN',2.8)
    p.text(169,68,'DEG    CONE INCLUDED     OTHER ANGLES TO NEAREST AXIS',2.8)
    p.text(169,55,'EDGE    TRIM LENGTH EXCLUDING SEAMS',2.8)
    p.text(169,42,'TORUS    MINOR AND MAJOR R     SPHERE    R',2.8)
    return [p],info

def check(step,key,folders,prior=None):
    from face160check import check as verify
    return verify(step,key,folders,prior)
