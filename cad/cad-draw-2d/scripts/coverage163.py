"""Independent STEP face census and explicit evidence ledger.

Body and face numbers follow derive14.load and mc_geo.sub, both one-based.
Wall classification is geometric. No bore purpose or production approval is inferred.
"""
import hashlib,math,re
from pathlib import Path
from collections import Counter
from numbers import Integral

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT,TopAbs_ON
from OCP.gp import gp_Pnt,gp_Pnt2d
from derive14 import load
import mc_geo as g

STATES=('DRAWN','IDENTIFIED','UNSUPPORTED')
TWO_PI=2.*math.pi

def _need(test,reason):
    if not test:raise ValueError('COVERAGE163_'+reason)

def _digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _positive(x):
    return isinstance(x,Integral) and not isinstance(x,bool) and x>0

def _sha(x):
    return isinstance(x,str) and re.fullmatch('[0-9a-fA-F]{64}',x) is not None

def _face_contains(face,u,v,edge=False):
    status=BRepClass_FaceClassifier(face,gp_Pnt2d(float(u),float(v)),1.e-8).State()
    return status==TopAbs_IN or (edge and status==TopAbs_ON)

def _probe(face,ad,classifier,axis,origin,radius):
    """Check trimmed-domain samples against material on either side of a wall."""
    tol=max(1.e-7,BRep_Tool.Tolerance_s(face))
    u0,u1,v0,v1=ad.FirstUParameter(),ad.LastUParameter(),ad.FirstVParameter(),ad.LastVParameter()
    samples=[]
    for x,y in ((.47,.51),(.73,.37),(.29,.68),(.49,.23),(.56,.85),(.1,.5),(.9,.5),(.5,.1),(.5,.9)):
        u=u0+x*(u1-u0);v=v0+y*(v1-v0)
        if not _face_contains(face,u,v):continue
        p=np.array(ad.Value(u,v).Coord())
        tangent=p-origin
        radial=tangent-axis*(tangent@axis)
        if abs(np.linalg.norm(radial)-radius)>max(5*tol,1.e-6):continue
        radial/=radius
        for step in (max(20*tol,min(.0002,radius*1e-4)),max(5*tol,min(.00002,radius*1e-5))):
            if step>=radius/20:continue
            states=[]
            for sign in (-1,1):
                classifier.Perform(gp_Pnt(*(p+sign*step*radial)),tol)
                states.append(classifier.State())
            if states in ([TopAbs_OUT,TopAbs_IN],[TopAbs_IN,TopAbs_OUT]):
                samples.append(dict(point_mm=p.tolist(),offset_mm=float(step),
                                    material='INNER' if states[0]==TopAbs_OUT else 'OUTER'))
                break
        if len(samples)>=2:break
    sides={s['material'] for s in samples}
    return (samples[0]['material'] if len(samples)>=2 and len(sides)==1 else 'UNKNOWN'),samples

def _cylinder(face,ad,classifier,row):
    c=ad.Cylinder();axis=np.array(c.Axis().Direction().Coord());origin=np.array(c.Location().Coord())
    r=float(c.Radius());k=int(np.argmax(abs(axis)))
    _need(r>0 and math.isfinite(r),'RADIUS')
    side,witnesses=_probe(face,ad,classifier,axis,origin,r)
    sign=1 if axis[k]>0 else -1
    n=axis*sign
    base=origin-(origin@n)*n
    bounds=sorted(float(origin@n+sign*v) for v in (ad.FirstVParameter(),ad.LastVParameter()))
    tilt=float(math.degrees(math.atan2(np.linalg.norm(np.delete(n,k)),abs(n[k]))))
    row.update(axis=n.tolist(),axis_point_mm=base.tolist(),radius_mm=r,axial_range_mm=bounds,
               tilt_deg=tilt,principal='XYZ'[k] if np.linalg.norm(np.delete(n,k))<=1.e-7 else None,
               u_span_deg=float(math.degrees(abs(ad.LastUParameter()-ad.FirstUParameter()))),
               material=side,probes=witnesses,scope=side+'_PATCH',ring_faces=[],sampled_ring=False)
    return dict(row=row,n=n,o=origin,p=base,r=r,f=face,a=ad,
                x=np.array(c.XAxis().Direction().Coord()),y=np.array(c.YAxis().Direction().Coord()),s=sign)

def _coax(a,b):
    return (abs(a['r']-b['r'])<1.e-5 and np.linalg.norm(np.cross(a['n'],b['n']))<1.e-7
            and np.linalg.norm(np.cross(a['n'],a['o']-b['o']))<1.e-5)

def _ring_test(group,level):
    """Sample an actual common section. Reject uncovered angles; never add arc lengths."""
    origin=group[0]['p']+level*group[0]['n']
    ux,uy=group[0]['x'],group[0]['y']
    for i in range(48):
        angle=(i+.39)*TWO_PI/48
        p=origin+group[0]['r']*(math.cos(angle)*ux+math.sin(angle)*uy)
        for w in group:
            d=p-w['o']
            ad=w['a']
            raw=math.atan2(d@w['y'],d@w['x'])
            u=raw+TWO_PI*round((.5*(ad.FirstUParameter()+ad.LastUParameter())-raw)/TWO_PI)
            v=(d@w['n'])*w['s']
            if _face_contains(w['f'],u,v,edge=True):break
        else:return False
    return True

def _mark_walls(walls):
    for target in walls:
        row=target['row'];side=row['material']
        if side=='OUTER':
            row['scope']='OUTER_CYLINDER'
            continue
        # Coincident support does not suffice. Use only overlapping axial domains,
        # and record the component containing the current trimmed wall.
        low,high=row['axial_range_mm']
        candidates=[w for w in walls if w['row']['material']!='OUTER' and _coax(w,target)
                    and w['row']['axial_range_mm'][1]>low+1.e-7 and w['row']['axial_range_mm'][0]<high-1.e-7]
        cuts=sorted({low,high}|{z for w in candidates for z in w['row']['axial_range_mm'] if low<z<high})
        for a,b in zip(cuts,cuts[1:]):
            if b-a<1.e-7:continue
            mid=(a+b)*.5
            active=[w for w in candidates if w['row']['axial_range_mm'][0]<mid<w['row']['axial_range_mm'][1]]
            if sum(w['row']['u_span_deg'] for w in active)<359.999:continue
            # Full UV support can include trims, slots or transverse openings.
            # It signals possible lost coverage even without a complete sampled ring.
            row['scope']=side+'_RING_CANDIDATE'
            row['ring_faces']=[w['row']['face'] for w in active]
            for t in (mid,.75*a+.25*b,.25*a+.75*b):
                if _ring_test(active,t):
                    row.update(sampled_ring=True,ring_station_mm=float(t))
                    break
            if row['sampled_ring']:break

def _slot_pairs(walls,planes):
    # A single half wall is insufficient. Require two opposing tangent planes
    # shared along actual B-rep edges by two distinct semicylinders.
    ends=[]
    patches=[w for w in walls if w['row']['scope']=='INNER_PATCH' and w['row']['u_span_deg']<=180.0001]
    edges={w['row']['face']:list(g.sub(w['f'],g.TopAbs_EDGE,g.TopoDS.Edge)) for w in patches}
    while patches:
        w=patches.pop();segment=[w];boundary=edges[w['row']['face']].copy()
        # A seam can split one slot end into two quarter-cylinders. Merge only
        # connected pieces with equal axis limits on the same support.
        for seed in segment:
            for j in range(len(patches)-1,-1,-1):
                v=patches[j]
                if not _coax(w,v):continue
                if max(abs(x-y) for x,y in zip(w['row']['axial_range_mm'],v['row']['axial_range_mm']))>2.e-5:continue
                other=edges[v['row']['face']]
                if any(e.IsSame(t) for e in edges[seed['row']['face']] for t in other):
                    segment.append(patches.pop(j));boundary.extend(other)
        if abs(sum(v['row']['u_span_deg'] for v in segment)-180)>1.e-4:continue
        sides={}
        for ix,(normal,point,plane_edges) in planes.items():
            if abs(normal@w['n'])>1.e-7:continue
            offset=normal@(point-w['o'])
            if abs(abs(offset)-w['r'])>2.e-5:continue
            if any(e.IsSame(t) for e in boundary for t in plane_edges):sides[ix]=normal*offset
        ends.append((w,sides,segment))
    for index,(w,tangents,left_end) in enumerate(ends):
        for other,pair,right_end in ends[:index]:
            if abs(w['r']-other['r'])>2.e-5 or np.linalg.norm(np.cross(w['n'],other['n']))>1.e-7:continue
            if np.linalg.norm(np.cross(w['n'],other['o']-w['o']))<.001:continue
            left,right=w['row'],other['row']
            if max(abs(x-y) for x,y in zip(left['axial_range_mm'],right['axial_range_mm']))>2.e-5:continue
            common=sorted(tangents.keys() & pair.keys())
            if len(common)!=2:continue
            i,j=common
            if np.linalg.norm(tangents[i]+tangents[j])>2.e-5:continue
            if np.linalg.norm(pair[i]+pair[j])>2.e-5:continue
            for side,opposite in ((left_end,right_end),(right_end,left_end)):
                for patch in side:
                    a=patch['row'];a.update(scope='SLOT_END_CANDIDATE')
                    a.setdefault('slot_partners',[]).extend(sorted(b['row']['face'] for b in opposite))

def inventory(step):
    """Read STEP independently. Every face occurrence is scoped by its solid."""
    path=Path(step);source=_digest(path)
    root,solids=load(path)
    faces=[];body_counts=[]
    for body,solid in enumerate(solids,1):
        _need(BRepCheck_Analyzer(solid).IsValid(),'INVALID_SOLID_'+str(body))
        classifier=BRepClass3d_SolidClassifier(solid)
        classifier.PerformInfinitePoint(1.e-7)
        _need(classifier.State()==TopAbs_OUT,'INVERTED_OR_OPEN_'+str(body))
        walls=[];planes={};count=0
        for count,face in enumerate(g.sub(solid,g.TopAbs_FACE,g.TopoDS.Face),1):
            ad=g.BRepAdaptor_Surface(face)
            kind=ad.GetType().name.removeprefix('GeomAbs_')
            mass=g.GProp_GProps();g.BRepGProp.SurfaceProperties_s(face,mass)
            area=float(abs(mass.Mass()))
            _need(math.isfinite(area) and area>0,'FACE_AREA')
            row=dict(body=body,face=count,kind=kind,area_mm2=area,scope='SURFACE',
                     centroid_mm=list(mass.CentreOfMass().Coord()))
            if kind=='Cylinder':walls.append(_cylinder(face,ad,classifier,row))
            if kind=='Plane':
                plane=ad.Plane()
                planes[count]=(np.array(plane.Axis().Direction().Coord()),np.array(plane.Location().Coord()),
                               list(g.sub(face,g.TopAbs_EDGE,g.TopoDS.Edge)))
            faces.append(row)
        _need(count>0,'EMPTY_BODY')
        body_counts.append(count)
        _mark_walls(walls)
        _slot_pairs(walls,planes)
    _need(sum(1 for _ in g.sub(root,g.TopAbs_FACE,g.TopoDS.Face))==len(faces),'FREE_FACE')
    _need(sum(1 for _ in g.sub(root,g.TopAbs_EDGE,g.TopoDS.Edge))==
          sum(1 for s in solids for _ in g.sub(s,g.TopAbs_EDGE,g.TopoDS.Edge)),'FREE_EDGE')
    _need(_digest(path)==source,'SOURCE_CHANGED')
    return dict(sha256=source,bodies=len(solids),total=len(faces),body_faces=body_counts,
                kinds=dict(Counter(f['kind'] for f in faces)),faces=faces,approved=False,
                area_mm2=math.fsum(f['area_mm2'] for f in faces))

def assess(step,rows,sha256,readbacks=None):
    """Account for source faces using evidence from the caller's drawing audit.

    DRAWN means a verified drawing *record* is supplied for this face; this API
    does not open or certify a DWG. Unclaimed source faces stay unsupported.
    """
    _need(_sha(sha256),'SHA256')
    book=inventory(step)
    _need(book['sha256']==sha256.lower(),'REVISION')
    index={(r['body'],r['face']):r for r in book['faces']}
    _need(not isinstance(rows,(str,bytes,dict)) and hasattr(rows,'__iter__'),'ROWS')
    seen=set();pages={}
    if readbacks is not None:_need(isinstance(readbacks,dict),'READBACK_MAP')
    for item in rows:
        _need(isinstance(item,dict),'ROW')
        key=(item.get('body'),item.get('face'))
        _need(all(_positive(x) for x in key) and key in index,'IDENTITY')
        _need(key not in seen,'DUPLICATE')
        seen.add(key)
        face=index[key]
        _need(item.get('kind',face['kind'])==face['kind'],'KIND')
        _need(item.get('sha256',book['sha256'])==book['sha256'],'MIXED_REVISION')
        state=item.get('status')
        _need(state in STATES,'STATUS')
        evidence=item.get('evidence')
        _need(isinstance(evidence,str) and bool(evidence.strip()),'EVIDENCE')
        if state=='DRAWN':
            _need(_positive(item.get('page')) and _sha(item.get('readback_sha256')),'READBACK')
            page=int(item['page']);sha=item['readback_sha256'].lower()
            _need(page not in pages or pages[page]==sha,'PAGE_CONFLICT')
            if readbacks is not None and page not in pages:
                _need(page in readbacks and Path(readbacks[page]).is_file() and _digest(readbacks[page])==sha,'PAGE_DIGEST')
            pages[page]=sha
            face.update(page=page,readback_sha256=sha)
        else:
            _need('readback_sha256' not in item and 'page' not in item,'UNVERIFIED_DRAWING')
        face.update(status=state,evidence=evidence)
    counts=dict.fromkeys(STATES,0)
    for face in book['faces']:
        if 'status' not in face:face.update(status='UNSUPPORTED',evidence='NO_FACE_EVIDENCE')
        counts[face['status']]+=1
    areas={s:math.fsum(f['area_mm2'] for f in book['faces'] if f['status']==s) for s in STATES}
    _need(sum(counts.values())==book['total'] and math.isclose(math.fsum(areas.values()),book['area_mm2']),'BALANCE')
    book.update(status='PARTIAL' if counts['DRAWN']<book['total'] else 'REVIEW',counts=counts,areas_mm2=areas,
                missing=book['total']-len(seen),scope='SUPPLIED_FACE_EVIDENCE',
                complete_design=False,readback_files_verified=bool(pages) and readbacks is not None)
    return book

def legacy_scope(step,register):
    """Legacy 1.6.2 is restricted to validated cardinal walls and paired slot ends.
    This census must be applied in addition to stationcheck160.basis.
    """
    inv=inventory(step)
    _need(inv['bodies']==1,'LEGACY_SINGLE_BODY')
    _need(register.get('sha256')==inv['sha256'],'LEGACY_REVISION')
    active={}
    for feature in register['features']:
        kind=feature['kind']
        if kind!='slot' and not (kind=='chain' and feature.get('role')=='I'):continue
        ids=feature['faces']
        _need(ids and all(_positive(i) and i<=inv['total'] for i in ids),'LEGACY_FACE')
        for i in ids:
            _need(i not in active,'LEGACY_REUSED_FACE')
            active[i]=feature
    problems=[];outside=[]
    for face in inv['faces']:
        i=face['face'];feature=active.get(i);tag=None
        if feature is not None:
            if face['kind']!='Cylinder' or face['material']!='INNER':tag='UNCONFIRMED_WALL'
            elif not face['principal'] or face['principal']!=feature['axis']:tag='AXIS_CONFLICT'
            elif feature['kind']=='chain' and feature.get('state') not in ('CLEAR','STOP +','STOP -'):
                tag='AXIS_VOID_UNRESOLVED'
            elif feature['kind']=='chain' and not face['sampled_ring']:tag='PARTIAL_AS_WHOLE'
            elif feature['kind']=='slot' and (len(feature['faces'])!=2 or
                  set(face.get('slot_partners',()))!=set(feature['faces'])-{i}):tag='SLOT_END_UNCONFIRMED'
        elif face['kind']=='Cylinder' and face['material']!='OUTER':
            if face['material']=='UNKNOWN':tag='MATERIAL_UNKNOWN'
            elif face['principal'] is None:tag='OBLIQUE_UNRESOLVED'
            elif face['ring_faces']:tag='RING_NOT_REGISTERED'
            elif face.get('slot_partners'):tag='SLOT_NOT_REGISTERED'
            elif face['u_span_deg']>180.0001:tag='LARGE_TRIM_UNRESOLVED'
            else:outside.append(i)
        if tag:problems.append(dict(body=1,face=i,reason=tag,scope=face['scope']))
    return dict(status='HOLD' if problems else 'SCOPED_REVIEW',sha256=inv['sha256'],approved=False,
                scope='LEGACY_CARDINAL_BORE_AND_SLOT_LOCATION_ONLY',complete_design=False,total=inv['total'],
                active_faces=sorted(active),unassigned_patches=outside,problems=problems)

def legacy_guard(step,register):
    result=legacy_scope(step,register)
    if result['problems']:
        labels=','.join('F'+str(r['face'])+'/'+r['reason'] for r in result['problems'])
        raise ValueError('COVERAGE163_UNSUPPORTED '+labels)
    return result
