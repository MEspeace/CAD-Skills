"""Assembly interface measurements. Match coaxial inside/outside cylinders over an axial interval."""
import numpy as np
from collections import Counter
from draft_sources import require
from draft_sheet import Page
from detail151 import table

def seats(part):
    from derive14 import g
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    found=[]
    for i,face in enumerate(g.sub(part,g.TopAbs_FACE,g.TopoDS.Face),1):
        surface=g.BRepAdaptor_Surface(face)
        if surface.GetType()!=GeomAbs_Cylinder:continue
        cyl=surface.Cylinder()
        axis=np.array(cyl.Axis().Direction().Coord());p=np.array(cyl.Location().Coord())
        if axis[np.argmax(abs(axis))]<0:axis=-axis
        axis=np.round(axis,11)
        limits=sorted([float(p@axis+sign*v) for v in (surface.FirstVParameter(),surface.LastVParameter())
                       for sign in [np.sign(axis@np.array(cyl.Axis().Direction().Coord()))]])
        if limits[-1]-limits[0]<.001:continue
        found.append(dict(face=i,axis=axis,origin=p-axis*(p@axis),interval=limits,inside=face.Orientation()==TopAbs_REVERSED,
             radius_mm=float(cyl.Radius()),sweep=float(surface.LastUParameter()-surface.FirstUParameter())))
    return found

def mate(a,b):
    if a['inside']==b['inside'] or np.linalg.norm(np.cross(a['axis'],b['axis']))>1.e-7:return
    if np.linalg.norm(np.subtract(a['origin'],b['origin']))>.001:return
    lo=max(a['interval'][0],b['interval'][0]);hi=min(a['interval'][1],b['interval'][1])
    if hi-lo<=.001:return
    hole,pin=(a,b) if a['inside'] else (b,a)
    delta=2*(hole['radius_mm']-pin['radius_mm'])
    return dict(a_face=a['face'],b_face=b['face'],inside='A' if a['inside'] else 'B',axis=a['axis'],point_mm=a['origin'],
             pin_mm=2*pin['radius_mm'],bore_mm=2*hole['radius_mm'],delta_mm=delta,station_mm=[lo,hi],length_mm=hi-lo,
             result='RADIAL OVERLAP' if delta<-.00001 else 'DIAMETER GAP' if delta>.00001 else 'NOMINAL MATCH',
             partial=bool(min(a['sweep'],b['sweep'])<2*np.pi-.00001))

def candidates(r,cyl):
    rows=[]
    for p in r['pairs']:
        i,j=p['a'],p['b'];fits=[]
        for a in cyl[i-1]:
            for b in cyl[j-1]:
                q=mate(a,b)
                if q:fits.append(q)
        # Record all axis candidates. The closest nominal pair is only a drawing reference.
        fits.sort(key=lambda t:(abs(t['delta_mm']),-t['length_mm'],t['a_face'],t['b_face']))
        if fits or p['relation']!='separated':
            rows.append(dict(a=i,b=j,relation=p['relation'],matches=fits,allowance=None,authorized=False))
    return rows

def register(file,r):
    from derive14 import load
    _,parts=load(file);cyl=[seats(p) for p in parts]
    return dict(cylinders=cyl,items=candidates(r,cyl),total=len(r['pairs']))

def tabledata(t):
    m=t['matches'];a=m[0] if m else {}
    return [str(t['a'])+'-'+str(t['b']),t['relation'].upper(),str(len(m)),a.get('pin_mm'),a.get('bore_mm'),a.get('delta_mm'),a.get('length_mm'),a.get('result','CHECK CONTACT')]

def pages(key,title,meta,r,start):
    out=[];rows=r['interfaces']['items']
    for i in range(0,len(rows),14):
        p=Page(key,title,1,meta,'INTERFACE REVIEW',start+len(out))
        batch=rows[i:i+14];p.items=batch
        p.text(33,257,'ASSEMBLY INTERFACES    /    VERIFY MATING SURFACES')
        data=[[x if isinstance(x,str) else '-' if x is None else p.number(x,6) for x in tabledata(t)] for t in batch]
        table(p,'CLOSEST COAXIAL CANDIDATE   /   '+p.unit.upper(),['PAIR','SOLIDS','N','OUTER D','INNER D','DELTA D','SPAN','PROFILE'],data,[26,67,19,43,43,43,43,86],34,244)
        for j,text in enumerate(['N INCLUDES PARTIAL CYLINDERS.   DIMENSIONS REFER TO THE FIRST CANDIDATE.',
             'DELTA D   /   INNER MINUS OUTER.   AXIAL SPAN FROM SURFACE LIMITS.',
             'CHECK ALIGNMENT, CONTACT AND FIT BEFORE SELECTING A FINISHING OPERATION.']):
            p.text(34,83-j*16,text,2.6)
        out.append(p)
    return out

def verify(r,plans,f):
    from proof151 import quantitative
    q=r['interfaces'];rows=q['items']
    require(len(q['cylinders'])==len(r['occurrences']) and q['total']==len(r['pairs']),'PAIR_SOURCES')
    require(candidates(r,q['cylinders'])==rows,'AXIAL_PAIR_DRIFT')
    require([x for p in plans for x in p['linked_items']]==rows,'INTERFACE_REGISTER')
    quantitative([x for p in plans for x in p['native']['rows'][2:]],[tabledata(t) for t in rows],f,6)
    return dict(interfaces=len(rows),coaxial=sum(bool(t['matches']) for t in rows))
