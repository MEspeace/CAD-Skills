"""Dimension schedules for one STEP solid. No drawing-side values act as verification input."""
from collections import defaultdict, Counter
import math
from pathlib import Path

import numpy as np
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepCheck import BRepCheck_Analyzer
from derive14 import load, g
from draft_sheet import Page, scale_for
from draft_sources import require
from detail151 import table
from layout156 import dimension
from native14 import digest

TITLE='FEATURE DIMENSIONS'
AXES='XYZ'
CAPACITY=18

def _extract(step):
    body,parts=load(step)
    require(len(parts)==1 and BRepCheck_Analyzer(body).IsValid(),'SIZE157_SINGLE_VALID_SOLID')
    body=parts[0];lo,hi=np.array(g.bbox(body),float).reshape(2,3)
    plane=[defaultdict(list) for i in range(3)]
    candidates=defaultdict(list);uncertain=[];covered=set()
    for i,face in enumerate(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face),1):
        ad=g.BRepAdaptor_Surface(face)
        typ=ad.GetType()
        if typ not in (GeomAbs_Plane,GeomAbs_Cylinder):
            uncertain.append([i,typ.name.replace('GeomAbs_','')]);continue
        surface=ad.Plane() if typ==GeomAbs_Plane else ad.Cylinder()
        direction=np.array(surface.Axis().Direction().Coord())
        k=int(np.argmax(np.abs(direction)))
        if np.linalg.norm(np.delete(direction,k))>1e-6:
            uncertain.append([i,'oblique '+typ.name.replace('GeomAbs_','')]);continue
        pos=np.array(surface.Location().Coord())
        if typ==GeomAbs_Plane:
            # A near-axis plane's arbitrary reference origin may lie well off the trim.
            # Use the middle of the trimmed axial span. The independent reader uses
            # the area centroid. Ambiguous station chains must remain on hold.
            face_box=np.array(g.bbox(face)).reshape(2,3)
            lo_face,hi_face=face_box[:,k]
            if hi_face-lo_face>1.e-5:
                uncertain.append([i,'inclined plane']);continue
            # Intersect a line parallel to the station axis through the trim
            # centre with the actual plane, BEFORE rounding the coordinate.
            centre=face_box.mean(0)
            station=centre[k]-np.dot(centre-pos,direction)/direction[k]
            plane[k][round(float(station),6)].append(i);covered.add(i);continue
        role='I' if face.Orientation()==g.TopAbs_REVERSED else 'O'
        a,b=np.array(g.bbox(face)).reshape(2,3)[:,k]
        gp=GProp_GProps();BRepGProp.SurfaceProperties_s(face,gp)
        key=(k,role,*[round(float(q),6) for q in (*np.delete(pos,k),surface.Radius()*2,a,b)])
        candidates[key].append((i,abs(ad.LastUParameter()-ad.FirstUParameter()),abs(gp.Mass())))
    count=i
    planes=[]
    for k,bins in enumerate(plane):
        for val in [lo[k],hi[k]]:
            if not bins or min(abs(z-val) for z in bins)>1e-5:bins[float(val)]=[]
        rows=[];previous=float(lo[k])
        for j,(x,ids) in enumerate(sorted(bins.items())):
            if abs(x-lo[k])<1e-5:x=float(lo[k])
            if abs(x-hi[k])<1e-5:x=float(hi[k])
            if rows and x==previous:
                rows[-1]['faces'].extend(ids);continue
            rows.append(dict(id=AXES[k]+str(len(rows)).zfill(2),offset_mm=x-float(lo[k]),delta_mm=x-previous,faces=ids))
            previous=x
        require(abs(sum(a['delta_mm'] for a in rows)-(hi[k]-lo[k]))<2e-5,'SIZE157_OPEN_CHAIN')
        planes.append(rows)
    sizes=defaultdict(list)
    for (k,role,x,y,d,a,b),items in sorted(candidates.items()):
        angular=sum(t[1] for t in items);area=sum(t[2] for t in items);length=b-a
        # A full parameter interval alone does not prove a complete cylindrical wall.
        if abs(angular-math.tau)>1e-5 or length<.0001 or abs(area-math.pi*d*length)>max(.0001,math.pi*d*length*.00002):
            uncertain.extend([i,'trimmed or partial cylinder'] for i,_,_ in items);continue
        ids=[t[0] for t in items];covered.update(ids)
        uv=np.array([x,y])-np.delete(lo,k)
        sizes[(k,role,d,a,b)].append(dict(uv_mm=uv.tolist(),faces=ids))
    cylinders=[]
    for j,((k,role,d,a,b),points) in enumerate(sorted(sizes.items()),1):
        cylinders.append(dict(id=AXES[k]+role+str(j).zfill(2),axis=AXES[k],role=role,
                              dia_mm=d,from_mm=a-float(lo[k]),to_mm=b-float(lo[k]),span_mm=b-a,
                              qty=len(points),locations=sorted(points,key=lambda p:p['uv_mm'])))
    require(covered.isdisjoint({r[0] for r in uncertain}) and len(covered)+len(uncertain)==count,'SIZE157_FACE_ACCOUNTING')
    return dict(sha256=digest(step),origin_mm=lo.tolist(),overall_mm=(hi-lo).tolist(),planes=planes,
                groups=cylinders,faces=count,indexed_faces=len(covered),review_faces=sorted(uncertain),
                review_counts=dict(Counter(x[1] for x in uncertain)),approved=False,
                notes=['XYZ minima are geometric origins only','Cylinder span is not drill depth',
                       'Confirm material, datum selection, tolerances, fit, finish, threads and tooling'])

def _sets(groups):
    records=[];active=set()
    for g1 in groups:
        for point in g1['locations']:
            if len(records)>=CAPACITY or (g1['id'] not in active and len(active)==6):
                yield records;records=[];active=set()
            active.add(g1['id']);records.append((g1,point))
    if records:yield records

def _page(info,key,title,index,values):
    s=scale_for(max(1.,max(values)/74),key)
    p=Page(key,title,s,info,TITLE,index)
    for a in p.entities:
        if a.get('value','').startswith('REV   '):a['value']='REV   1.5.7'
    p.notes=[('REV   1.5.7' if x.startswith('REV   ') else x) for x in p.notes]
    p.line(165,36,165,269)
    p.text(32,257,'MEASURED SPANS   /   '+p.unit.upper())
    p.text(32,42,'GEOMETRY ONLY   /   APPROVAL PENDING',2.6)
    return p

def _gauge(p,j,label,value,dia=False):
    # Isolated calibrated bars, never a fictional part outline.
    require(value>0.,'SIZE157_ZERO_SPAN')
    s=p.s;cy=235-j*16.1;left,right=108*s-value/2,108*s+value/2
    pts=np.array([[left,cy*s],[right,cy*s]])
    q=p.locate(dict(name=label,paths=[pts],proof=dict(feature=label)),[108,cy])
    p.text(32,cy+2,label,2.8)
    dimension(p,q['layer'],pts[0],pts[1],[108*s,(cy+6)*s],0,label,dia)

def _levels(info,key,title,start):
    chains=info['planes']
    pages=[]
    for off in range(0,max(map(len,chains)),CAPACITY):
        labels=[('XYZ'[k]+' TOTAL',w) for k,w in enumerate(info['overall_mm'])]
        # Additional native ordinates reference the same model minima as the rows.
        for k,rows in enumerate(chains):
            x=rows[off:off+CAPACITY]
            nontrivial=[t for t in x if 1e-5<t['offset_mm']<info['overall_mm'][k]-1e-5]
            for row in nontrivial[:3]:
                labels.append((row['id']+' AT',row['offset_mm']))
        p=_page(info,key,title,start+len(pages),[v for _,v in labels])
        for j,(heading,val) in enumerate(labels):_gauge(p,j,heading,val)
        p.text(172,257,'STATIONS   /   XYZ FROM MODEL MINIMA')
        raw=[]
        for j in range(off,min(off+CAPACITY,max(map(len,chains)))):
            line=[]
            for chain in chains:
                if j>=len(chain):line+=['','',''];continue
                r=chain[j]
                line+=[r['id']+('E' if not r['faces'] else ''),p.number(r['offset_mm'],5),p.number(r['delta_mm'],5)]
                p.items.append(r)
            raw.append(line)
        table(p,'PLANE LOCATIONS AND INCREMENTS',['X','AT','STEP','Y','AT','STEP','Z','AT','STEP'],raw,[19,30,30]*3,172,249)
        p.text(172,56,'E = EXTENT ONLY   /   FUNCTIONAL DATUMS NOT ASSIGNED',2.7)
        p.text(172,43,'CHECK '+str(len(info['review_faces']))+' OTHER FACES   /   SEE FEATURE REGISTER',2.7)
        pages.append(p)
    return pages

def pages(step,key,title,start=2):
    step=Path(step)
    require(key in ['CN-M','ISO-M','EN-M','DE-M','US-M','UK-M','JP-M'],'SIZE157_PROFILE')
    info=_extract(step)
    result=_levels(info,key,title,start)
    info['station_pages']=len(result)
    for items in _sets(info['groups']):
        unique={a['id']:a for a,b in items}
        values=[g1[k] for g1 in unique.values() for k in ('dia_mm','span_mm')]
        p=_page(info,key,title,start+len(result),values)
        raw=[]
        for i,r in enumerate(unique.values()):
            _gauge(p,2*i,r['id']+' DIA',r['dia_mm'],True)
            _gauge(p,2*i+1,r['id']+' LEN',r['span_mm'])
        for g1,pt in items:
            a,b=pt['uv_mm'];raw.append([g1['id'],str(g1['qty']),p.number(a,5),p.number(b,5),
                   *[p.number(g1[k],5) for k in ('dia_mm','from_mm','to_mm','span_mm')]])
            p.items.append(dict(id=g1['id'],**pt))
        p.text(172,257,'I = INNER   /   O = OUTER   /   TOTAL QTY BY GROUP')
        table(p,'AXIAL CYLINDERS FROM MODEL MINIMA',['GROUP','QTY','U','V','DIA','FROM','TO','LEN'],raw,[27,22,31,31,31,31,31,31],172,249)
        p.text(172,56,'AXIS AND U,V    X / Y,Z      Y / X,Z      Z / X,Y',2.8)
        p.text(172,43,'LENGTH IS CYLINDER SPAN   /   CHECK DRILL DEPTH',2.8)
        result.append(p)
    info.update(pages=len(result),native_dimensions=sum(len(p.expected_dims) for p in result),
                cylinders=sum(row['qty'] for row in info['groups']),axes=sorted({row['axis'] for row in info['groups']}))
    return result,info
