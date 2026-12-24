"""Reopen and unfold the DWG witness without trusting the author's cut location.
The semantic verifier consumes only STEP, exported geometry and native measurements.
"""
from pathlib import Path
import re,math
import numpy as np,shapely as sh,ezdxf
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Common
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from display import block_texts
from audit156 import poly,on
from oracle156 import _shapes
from oracle157 import _scene,_bounds,view
from native14 import digest,read
from draft_sources import projection
from repair_views import uncovered
from draft_check import check_geometry,plotted
from legibility157 import analyze


def require(test,code):
    if not test:raise ValueError('SHAFT159_'+code)


def mass(body):
    p=GProp_GProps();BRepGProp.VolumeProperties_s(body,p)
    return abs(p.Mass())


def uniform(solid,u,start,end,radius):
    """An exact volumetric witness over the *entire* interval, including both shoulders."""
    require(radius>0 and end-start>radius*2,'BREAK_TOO_SHORT')
    index=int(np.argmax(u))
    bounds=_bounds(solid)
    center=bounds.mean(0)
    lo,hi=bounds[0]-1,bounds[1]+1
    lo[index]=start;hi[index]=end
    # Any face other than the full external cylinder disqualifies omission.
    count=0
    for raw in _shapes(solid,TopAbs_FACE):
        face=TopoDS.Face(raw)
        left,right=_bounds(face)[:,index]
        if left>=end or right<=start:continue
        s=BRepAdaptor_Surface(face)
        require(s.GetType()==GeomAbs_Cylinder and abs(s.Cylinder().Radius()-radius)<1.e-5 and
                abs(np.array(s.Cylinder().Axis().Direction().Coord())@u)>.999999999,'FEATURE_IN_BREAK')
        count+=1
    require(count==1,'NOT_A_SINGLE_BARREL')
    bbox=BRepPrimAPI_MakeBox(gp_Pnt(*lo),gp_Pnt(*hi)).Shape()
    pos=center.copy();pos[index]=start
    cylinder=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*pos),gp_Dir(*u)),radius,end-start).Shape()
    op=BRepAlgoAPI_Common(solid,bbox)
    require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'BREAK_INTERSECTION')
    actual=op.Shape();residual=[]
    for a,b in ((actual,cylinder),(cylinder,actual)):
        op=BRepAlgoAPI_Cut(a,b)
        require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'BREAK_VOLUME')
        residual.append(mass(op.Shape()))
    require(max(residual)<max(1.e-5,mass(cylinder)*1.e-10),'BREAK_VOLUME_MISMATCH')
    return residual


def gaps(projected):
    merged=[]
    for a,b in sorted((float(q[:,0].min()),float(q[:,0].max())) for q in projected):
        if not merged or a>merged[-1][1]+.00001:merged.append([a,b])
        else:merged[-1][1]=max(merged[-1][1],b)
    require(len(merged)==2,'BREAK_COUNT')
    return np.asarray(merged).ravel()


def dimensions(doc,measures,front,top,scale,f,length,span,key,body,u,bounds):
    native={d['id']:d for d in measures if d['kind']=='DIM'}
    entities=list(doc.modelspace().query('DIMENSION'))
    require(len(entities)==len(native)>=3,'DIMENSION_COUNT')
    seen=0;data=[]
    for d in entities:
        require(on(doc,d) and d.dxf.handle in native,'DIMENSION_HIDDEN')
        record=native[d.dxf.handle]
        marker=d.dxf.text
        require(marker in ('','<>','%%c<>','%%C<>'),'TEXT_OVERRIDE')
        a,b=np.array([d.dxf.defpoint2,d.dxf.defpoint3])[:,:2]*f
        axis=round(d.dxf.angle/90)%2
        require(abs(math.sin(2*math.radians(d.dxf.angle)))<1.e-7 and d.dxf.dimtype&7==0,'DIMENSION_ANGLE')
        model=abs(a[axis]-b[axis])
        require(abs(model-d.get_measurement()*f)<1e-5,'WITNESS')
        full=not axis and abs(model-span)<1.e-5
        actual=float(d.override().get('dimlfac',1.))
        corrected=length if full else model
        require(abs(model*actual-corrected)<.00001,'DIMENSION_FACTOR')
        require(abs(record['measure']*f-corrected)<.00001,'NATIVE_MEASUREMENT')
        require(len(record['values'])==1,'MULTIPLE_VALUES')
        def clean(text):
            return re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','D',text.strip())
        cached=[clean(t) for t in block_texts(d)]
        val=clean(record['values'][0])
        require(cached==[val] and bool(axis)==val.startswith('D'),'CACHED_DISPLAY')
        digits=4 if f>1 else 2
        require(d.override().get('dimdec',2)==digits,'PRECISION')
        sep=',' if key=='DE-M' else '.'
        require(re.fullmatch('D?[0-9]*(['+sep+'][0-9]+)?',val) and
                abs(float(val.lstrip('D').replace(',','.'))-corrected/f)<=.50001*10**(-digits)+1.e-7,'NATIVE_TEXT')
        target=front if full or axis else top
        require(max(sh.Point(z).distance(target) for z in (a,b))<.00002,'ENDPOINT')
        if full:
            seen+=1
            require(abs(min(a[0],b[0])-front.bounds[0])<1.e-5 and abs(max(a[0],b[0])-front.bounds[2])<1.e-5,
                    'LENGTH_ANCHORS')
        else:require(abs(actual-1)<1.e-10,'UNEXPECTED_FACTOR')
        if axis:
            endidx=0 if abs(a[0]-front.bounds[0])<1.e-5 else 1
            x=(bounds@u)[endidx]
            require(abs(a[0]-b[0])<1e-5 and abs(a[0]-front.bounds[2*endidx])<1e-5,'DIAMETER_STATION')
            # A projected end height alone must not be marked as a diameter.
            ok=False
            for raw in _shapes(body,TopAbs_FACE):
                face=TopoDS.Face(raw);cyl=BRepAdaptor_Surface(face)
                if cyl.GetType()!=GeomAbs_Cylinder or face.Orientation()==TopAbs_REVERSED:continue
                if abs(np.array(cyl.Cylinder().Axis().Direction().Coord())@u)<.999999999:continue
                if abs((_bounds(face)@u)[endidx]-x)<1.e-5 and abs(cyl.Cylinder().Radius()*2-corrected)<1.e-5:
                    ok=True;break
            require(ok,'END_DIAMETER')
        elif not full:
            require(max(a[0],b[0])<gaps([np.array(line.coords) for line in sh.get_parts(top)])[1]+.00001 or
                    min(a[0],b[0])>gaps([np.array(line.coords) for line in sh.get_parts(top)])[2]-.00001,
                    'UNAPPROVED_CROSS_BREAK')
        data.append(dict(true_span=bool(full),model_mm=model,dimlfac=actual,value_mm=corrected,text=val))
    require(seen==1,'FULL_LENGTH_MISSING')
    return data


def verify(step,doc,measures,key,angle):
    """Decode the gap from real strokes, unfold both views and check the source model."""
    step=Path(step).resolve()
    sha=digest(step);parts,boxes,_=_scene(str(step),sha)
    require(len(parts)==1,'ASSEMBLY')
    body=parts[0];box=boxes[0];c=box.mean(0)
    i=int(np.argmax(np.ptp(box,axis=0)))
    u=np.eye(3)[i];v=np.eye(3)[(i+1)%3];n=np.cross(u,v)
    true_length=box[1,i]-box[0,i]
    f=25.4 if key=='US-M' else 1.
    require(doc.units==(1 if f>1 else 4),'UNITS')
    scale=doc.header['$LTSCALE']*f
    require(scale>.01 and scale<5000,'SCALE')
    texts=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    require('REV   1.5.9' in texts and any(t.startswith('SOURCE   '+sha[:12].upper()) for t in texts),'VERSION')
    require(any(t.startswith(key+'   /') for t in texts) and any(t.startswith(('FIRST' if angle=='first' else 'THIRD')+' ANGLE') for t in texts),'PROFILE')
    waves=[np.array(e.get_points('xy'))*f for e in doc.modelspace().query('LWPOLYLINE') if not e.closed and e.dxf.layer=='fine' and len(e)>5 and on(doc,e)]
    require(len(waves)==4,'BREAK_MARK_COUNT')
    check=[];witness=[];figures=[]
    for num,axis in enumerate((n,v),1):
        tag='V0'+str(num)
        ink=[];hidden=[]
        for e in doc.modelspace():
            if not e.dxf.layer.startswith(tag):continue
            require(on(doc,e),'INVISIBLE')
            target=hidden if e.dxf.layer==tag+'-HID' else ink
            target.append(poly(e)*f)
        stroke=sh.union_all([sh.LineString(a) for a in ink])
        figures.append(stroke)
        require(abs(stroke.length-sum(sh.LineString(z).length for z in ink))<.00001,'DUPLICATE')
        lo,a,b,hi=gaps(ink)
        span=hi-lo
        require(abs(span/scale-300)<1.e-4 and abs((b-a)/scale-12)<1.e-4,'GAP_POSITION')
        fy=211. if (num==1)==(angle=='first') else 102.
        mid=fy*scale
        endpoints=np.vstack([np.array([z[0],z[-1]]) for z in ink])
        r=[]
        for bound in (a,b):
            ends=np.sort(endpoints[abs(endpoints[:,0]-bound)<.00001,1])
            require(len(ends)==2 and abs(ends.mean()-mid)<.00001,'BREAK_SUPPORT')
            r.append((ends[1]-ends[0])*.5)
            matches=[w for w in waves if np.max(abs(w[[0,-1],0]-bound))<.00001 and
                     np.max(abs(np.sort(w[[0,-1],1])-ends))<.00001]
            require(len(matches)==1 and sh.LineString(matches[0]).is_simple and
                    np.max(abs(matches[0][:,0]-bound))>scale*.5,'WAVE')
        require(abs(r[0]-r[1])<1.e-5,'UNEQUAL_BREAK')
        x0=box[0,i]+a-lo;x1=box[1,i]-(hi-b)
        witness.append([x0,x1,r[0]])
        up=np.cross(axis,u)
        def restore(groups):
            seg=[]
            for pts in groups:
                require(pts[:,0].max()<=a+1e-5 or pts[:,0].min()>=b-1e-5,'CROSS_BREAK')
                q=pts-[lo,mid]+[box[0,i],c@up]
                if pts[:,0].min()>=b-1e-5:q[:,0]+=true_length-span
                seg.append(sh.LineString(q))
            return seg
        bridge=[sh.LineString([(x0,c@up+h),(x1,c@up+h)]) for h in (r[0],-r[0])]
        whole=sh.union_all(restore(ink)+bridge)
        report=view(step,np.array([u,up,axis]),whole)
        # A second edge extractor uses projected 2-D curves, unlike the 3-D
        # interval construction in the writer. Verify the retained hidden ink.
        visible=projection(body,axis,u)
        other=projection(body,axis,u,hidden=True)
        reference=sh.union_all(uncovered(other,visible,.003)) if not other.is_empty else sh.LineString()
        found=sh.union_all(restore(hidden))
        missing=reference.difference(found.buffer(.025)).length
        extra=found.difference(reference.buffer(.025)).length
        require(max(missing,extra)<.00001,'HIDDEN_EDGES')
        check.append(dict(visible=len(ink),hidden=len(hidden),gap_mm=report['missing_mm'],
                        extra_mm=report['extra_mm'],missing_hidden_mm=missing,extra_hidden_mm=extra))
    require(np.max(abs(np.subtract(*witness)))<.00001,'VIEW_ALIGNMENT')
    residual=uniform(body,u,*witness[0])
    x0,x1,r=witness[0]
    length=dimensions(doc,measures,*figures,scale,f,true_length,span,key,body,u,box)
    number=[s for s in texts if s.startswith('OMITTED ')]
    require(len(number)==1 and abs(float(number[0].split()[1].replace(',','.'))*f-(x1-x0))<.0000051*f,'OMITTED_LABEL')
    return dict(sha256=sha,profile=key,projection=angle,axis='XYZ'[i],unit='in' if f>1 else 'mm',views=check,
             dimensions=length,length_mm=true_length,display_span_mm=span,removed_mm=x1-x0,break_gap_mm=b-a,
             omission_mm=[x0,x1],diameter_mm=2*r,boolean_difference_mm3=residual,approved=False)


def audit(step,root,key,angle):
    root=Path(root);n=root/'native';p=read(root/'proof.json')
    live=ezdxf.readfile(n/'readback.dxf');record=read(n/'measured.json')
    proof=verify(step,live,record,key,angle)
    proof['geometry']=check_geometry(p,live)
    proof['paper']=analyze(root)
    require(not proof['paper']['flags'],'READABILITY')
    proof['plot']=plotted(n/'sheet.pdf',p)
    require(not proof['plot']['failures'],'PLOT_STROKE')
    proof.update(dwg_sha256=digest(n/'sheet.dwg'),pdf_sha256=digest(n/'sheet.pdf'),dxf_sha256=digest(n/'readback.dxf'),status='REVIEW')
    return proof
