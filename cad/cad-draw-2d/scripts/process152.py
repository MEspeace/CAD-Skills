"""B-rep based hole-form and operation proposals, distinct from process authorization."""
import math
from collections import Counter,defaultdict
import numpy as np
import shapely as sh
from draft_sources import require,wire_cut
from draft_sheet import Page,scale_for,size
from detail151 import table
from witness151 import section_evidence

def shape_code(stations,end_checks,crossings):
    """Use the trimmed axial chain, never bridge gaps between separate lugs."""
    parts=sorted(stations,key=lambda s:(s['lo'],s['hi']))
    cyl=[t for t in parts if t['kind']=='cylinder']
    require(cyl and all(t['hi']>t['lo'] for t in cyl),'NO_INTERVAL')
    tags=[]
    if crossings:tags.append('CROSS')
    if any(b['lo']-a['hi']>.003 for a,b in zip(parts,parts[1:])):
        tags.append('SPLIT')
    if any(a['hi']-b['lo']>.003 for a,b in zip(parts,parts[1:])):
        tags.append('AMBIG')
    ds=[s['diameter'] for s in cyl]
    if 'SPLIT' not in tags and 'AMBIG' not in tags:
        if any(min(ds[:i])<ds[i]-.003 and min(ds[i+1:])<ds[i]-.003 for i in range(1,len(ds)-1)):
            tags.append('GROOVE')
        elif max(ds)-min(ds)>.003:tags.append('STEP')
    if parts[0]['kind']=='cone' and parts[0]['d0']>parts[0]['d1']+.003:tags.append('TAPER-')
    if parts[-1]['kind']=='cone' and parts[-1]['d1']>parts[-1]['d0']+.003:tags.append('TAPER+')
    if any(t['kind']=='cone' for t in parts) and not any(x.startswith('TAPER') for x in tags):tags.append('CONE')
    if not all(e['full_wall'] for e in end_checks):tags.append('TRIM')
    ends=[end_checks[0]['end_tests'][0]['status'],end_checks[-1]['end_tests'][-1]['status']]
    access=[t['access'] for t in cyl]
    if set(tags)&{'SPLIT','AMBIG','TRIM','CROSS'}:accessibility='CHECK'
    elif all(a=='OPEN' for a in access) and ends==['void','void']:accessibility='OPEN'
    elif len(set(access))==1 and access[0] in ('MINUS','PLUS') and sorted(ends)==['solid','void']:
        accessibility='FLOOR'
    else:accessibility='CHECK'
    if not tags:tags=['PLAIN']
    route='VERIFY'
    if 'CROSS' in tags:route='BREAKOUT'
    elif 'SPLIT' in tags:route='ALIGN'
    elif 'TRIM' in tags or 'AMBIG' in tags:route='VERIFY'
    elif 'GROOVE' in tags:route='RECESS'
    elif 'STEP' in tags:route='SHOULDER'
    elif 'TAPER-' in tags or 'TAPER+' in tags:route='CONE SEAT'
    elif accessibility=='FLOOR':route='DEPTH'
    elif accessibility=='OPEN':route='BORE'
    return tags,accessibility,route

def cones_and_edges(body):
    import mc_geo as g
    from OCP.GeomAbs import GeomAbs_Cone,GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    faces=list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))
    edges=defaultdict(list);surfaces={};cones=defaultdict(list)
    for i,f in enumerate(faces,1):
        ad=g.BRepAdaptor_Surface(f);t=ad.GetType()
        if t not in (GeomAbs_Cone,GeomAbs_Cylinder) or f.Orientation()!=TopAbs_REVERSED:continue
        shape=ad.Cone() if t==GeomAbs_Cone else ad.Cylinder()
        normal=np.array(shape.Axis().Direction().Coord())
        surfaces[i]=normal
        for edge in g.sub(f,g.TopAbs_EDGE,g.TopoDS.Edge):
            edges[hash(edge)].append((i,edge))
        if t!=GeomAbs_Cone:continue
        j=int(np.argmax(abs(normal)))
        if abs(normal[j])<1-1.e-9:continue
        p=np.array(shape.Location().Coord());centre=np.delete(p,j)
        lo,hi=np.array(g.bbox(f)).reshape(2,3)[:,j]
        if hi-lo<.0001:continue
        slope=math.tan(shape.SemiAngle())*normal[j]
        d0,d1=2*np.abs(shape.RefRadius()+slope*(np.array([lo,hi])-p[j]))
        key=tuple(np.round([j,*centre,lo,hi,d0,d1],5))
        cones[key].append((i,abs(ad.LastUParameter()-ad.FirstUParameter()),abs(2*math.degrees(shape.SemiAngle()))))
    cross=defaultdict(set)
    for group in edges.values():
        for i,e in group:
            for j,o in group:
                if i!=j and e.IsSame(o) and abs(float(surfaces[i]@surfaces[j]))<.99999:cross[i].add(j)
    return [dict(axis=int(k[0]),centre=k[1:3],lo=k[3],hi=k[4],d0=k[5],d1=k[6],
            kind='cone',angle=a[0][2],faces=[t[0] for t in a])
            for k,a in cones.items() if abs(sum(t[1] for t in a)-math.tau)<.0001],cross

def classify(body,reg,guard):
    cones,cross=cones_and_edges(body)
    checks={k['id']:k for k in guard}
    result=[]
    for axis in reg['axes']:
        k='XYZ'.index(axis['axis']);origin=np.array(reg['origins_mm'])
        xy=np.delete(origin,k)+axis['offset_mm']
        members=sorted([q for q in reg['holes'] if q['group']==axis['key']],key=lambda q:q['from_mm'])
        stations=[dict(kind='cylinder',id=t['id'],diameter=t['diameter_mm'],access=t['access'],faces=t['faces'],
              lo=t['from_mm']+origin[k],hi=t['to_mm']+origin[k]) for t in members]
        for q in cones:
            if q['axis']!=k or np.linalg.norm(np.subtract(q['centre'],xy))>.0001:continue
            if any((abs(q['hi']-s['lo'])<.003 and abs(q['d1']-s['diameter'])<.01) or
                   (abs(q['lo']-s['hi'])<.003 and abs(q['d0']-s['diameter'])<.01) for s in stations if s['kind']=='cylinder'):
                stations.append(q)
        crossings=sorted({(i,j) for s in stations for i in s['faces'] for j in cross.get(i,[])})
        tags,end,route=shape_code(stations,[checks[t['id']] for t in members],crossings)
        result.append(dict(key=axis['key'],axis=axis['axis'],centre=xy,segments=stations,edges=crossings,
                      forms=tags,access=end,operation=route,thread='unspecified',authorized=False))
    return result

def section_of_interest(parts,forms):
    candidates=sorted(forms,key=lambda t:-(3*('STEP' in t['forms'])+4*('CROSS' in t['forms'])+2*len(t['segments'])))
    tried=[]
    for a in candidates:
        j='XYZ'.index(a['axis'])
        for i in [0,1]:
            origin=np.zeros(3)
            remain=[h for h in range(3) if h!=j]
            origin[remain]=a['centre']
            u=np.eye(3)[remain[i]]
            n=np.eye(3)[j];v=np.cross(n,u)
            try:
                rings,proof=wire_cut(parts[0],[u,v,n],float(v@origin))
                pp=[p for r in rings for p in [r['outer']]+r['holes']]
                return dict(name='AXIAL MATERIAL',paths=pp,rings=rings,proof=proof),dict(key=a['key'],
                    axis=a['axis'],coordinate=float(u@origin),frame=[u,v,n],offset=float(v@origin),rejected=tried)
            except Exception as e:tried.append([a['key'],str(e)[:75]])
    raise ValueError('NO_VERIFIED_AXIS_CUT '+str(tried[:3]))

def process_pages(file,key,title,meta,reg,start):
    from derive14 import load
    body,parts=load(file)
    shapes=classify(body,reg,section_evidence(file,reg))
    require(shapes,'NO_CYLINDRICAL_AXIS_WITH_EVIDENCE')
    pages=[]
    for start_at in range(0,len(shapes),14):
        batch=shapes[start_at:start_at+14]
        view,cut=section_of_interest(parts,batch)
        scale=scale_for(max(max(size(view)/[144,123]),1 if len(batch)>=13 else .5),key)
        p=Page(key,title,scale,meta,'HOLE FORM REVIEW',start+len(pages))
        p.line(220,36,220,269)
        p.text(33,257,'AXIAL SECTION   /   '+cut['key']+'    AXIS '+cut['axis'])
        q=p.locate(view,[128,166])
        p.dimension(q,0,-9);p.dimension(q,1,-9)
        x=(cut['coordinate']+q['origin'][0])/scale
        y0,y1=q['bounds'][:,1]/scale
        p.line(x,y0-3,x,y1+3,'center')
        p.routes.append(cut);p.items=batch
        p.text(32,71,'SOLID SECTION   /   MATERIAL ONLY')
        p.text(32,58,'AREA   '+p.number(cut_area(view)/p.factor,5)+' '+p.unit.upper()+'2')
        p.text(32,46,'NO THREAD OR FIT ASSUMED',2.6)
        rows=[]
        for a in batch:
            rows.append([a['key'],a['axis'],str(len(a['segments'])),a['forms'][0],a['access'],a['operation']])
        table(p,'PROCESS REVIEW',['ID','AX','N','FORM','ENDS','CHECK'],rows,[19,16,12,42,41,47],229,249)
        p.text(229,257,'SECTION AND HOLE REGISTER',3)
        p.text(229,80,'N   /   CYLINDRICAL AND CONICAL INTERVALS',2.6)
        p.text(229,65,'SPLIT   /   SEPARATE SPANS. CHECK ALIGNMENT.',2.6)
        p.text(229,50,'CONFIRM TOOL ACCESS AND BOTTOM FORM.',2.6)
        pages.append(p)
    reg['forms']=shapes
    return pages

def cut_area(view):
    return sum(sh.Polygon(r['outer'],r['holes']).area for r in view['rings'])

def audit_forms(reg,witness):
    expect={t['id']:t for t in reg['holes']}
    checks={x['id']:x for x in witness['segments']}
    emitted=[]
    for row in reg['forms']:
        group=[t for t in row['segments'] if t['kind']=='cylinder']
        for t in group:
            prior=expect[t['id']]
            require(prior['group']==row['key'] and prior['axis']==row['axis'],'WRONG_AXIS_REF')
            require(abs(prior['diameter_mm']-t['diameter'])<.00001 and
                    abs(t['hi']-t['lo']-prior['span_mm'])<.00001,'CYLINDER_DRIFT')
            origin=reg['origins_mm']['XYZ'.index(row['axis'])]
            require(abs(t['lo']-origin-prior['from_mm'])<1.e-5 and abs(t['hi']-origin-prior['to_mm'])<1.e-5
                    and prior['faces']==t['faces'] and t['access']==prior['access'],'AXIAL_POSITION')
            emitted.append(t['id'])
        tags,access,op=shape_code(row['segments'],[checks[t['id']] for t in group],row['edges'])
        require(row['forms']==tags and row['operation']==op and row['access']==access and not row['authorized'],'FORM_CONFLICT')
    require(sorted(emitted)==sorted(expect),'AXIS_COVERAGE')
    return dict(axes=len(reg['forms']),forms=dict(Counter(t for r in reg['forms'] for t in r['forms'])),ends=dict(Counter(r['access'] for r in reg['forms'])))
