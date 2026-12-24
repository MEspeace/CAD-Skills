"""Bound diameter evidence from real solids, without inferring a cutter or process approval."""
import math
import numpy as np
from collections import Counter
from draft_sources import require
from draft_sheet import Page
from detail151 import table

def volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    pr=GProp_GProps();BRepGProp.VolumeProperties_s(shape,pr,1.e-8,True,False)
    return abs(float(pr.Mass()))

def intersection(a,b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepCheck import BRepCheck_Analyzer
    op=BRepAlgoAPI_Common(a,b)
    require(op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid(),'INCOMPLETE_BOOLEAN')
    return op.Shape()

def gauge(part,axis,centre,d,lo,hi):
    from derive14 import g
    from OCP.gp import gp_Pnt,gp_Dir,gp_Ax2
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    origin=np.insert(centre,axis,lo)
    require(hi>lo and d>.0001,'PROBE_EXTENT')
    tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*origin),gp_Dir(*np.eye(3)[axis])),d/2,hi-lo).Shape()
    common=intersection(part,tool)
    solids=list(g.sub(common,g.TopAbs_SOLID,g.TopoDS.Solid))
    vol=volume(common);limits=[]
    for s in solids:
        b=np.array(g.bbox(s)).reshape(2,3)
        limits.append(b[:,axis].tolist())
    require(math.isfinite(vol) and (limits or vol<1.e-9),'INVALID_GAUGE')
    return dict(d_mm=d,interval_mm=[lo,hi],occupied_mm3=vol,obstructions_mm=sorted(limits))

def outcome(result):
    s=result['sweep'];lo,hi=result['zone_mm']
    tol=1.e-5
    ob=s['obstructions_mm']
    left=any(a<lo-tol for a,b in ob)
    right=any(b>hi+tol for a,b in ob)
    inside=any(min(b,hi)-max(a,lo)>tol for a,b in ob)
    if inside:return 'RESTRICTED'
    if not left and not right:return 'PASS'
    if left and right:return 'CAPTIVE'
    return 'FROM +' if left else 'FROM -'

def probe(part,ext,row,reference):
    k='XYZ'.index(row['axis'])
    cyl=sorted((s for s in row['segments'] if s['kind']=='cylinder'),key=lambda s:s['lo'])
    lo=min(t['lo'] for t in cyl);hi=max(t['hi'] for t in cyl)
    dia=min(t['diameter'] for t in cyl)
    # Modelling guard, stored explicitly. Never a fit allowance.
    guard=min(.001,dia*.0005)
    x=dict(key=row['key'],axis=row['axis'],centre=row['centre'],previous=row['access'],
        minimum_mm=dia,radial_guard_mm=guard,zone_mm=[lo,hi],permitted=False,diameters=[],gaps=[])
    origin=row['centre']
    a,b=ext[:,k]+[-.25,.25]
    for d in sorted(set(t['diameter'] for t in cyl)):
        x['diameters'].append(gauge(part,k,origin,d-2*guard,a,b))
    x['sweep']=x['diameters'][0]
    # A solid inside the centre-line must be found by the full cylindrical intersection.
    for u,v in reference['material_mm']:
        require(any(min(v,n)-max(u,m)>1.e-6 for m,n in x['sweep']['obstructions_mm']),'SOLID_PROBE_DISAGREEMENT')
    x['passage']=outcome(x)
    tags=[]
    if row['edges']:tags.append('CROSS')
    stations=sorted(row['segments'],key=lambda s:s['lo'])
    for t,r in zip(stations,stations[1:]):
        u=t['hi'];v=r['lo']
        if v-u<=.003:continue
        pad=min(.001,(v-u)/20)
        outer=max(dia,t.get('diameter',t.get('d1')),r.get('diameter',r.get('d0')))
        test=gauge(part,k,origin,outer+2*min(.25,.08*outer),u+pad,v-pad)
        test['span_mm']=[u,v]
        if any(min(q,v)-max(p,u)>.00001 for p,q in x['sweep']['obstructions_mm']):kind='WEB'
        elif not test['obstructions_mm']:kind='AIR GAP'
        else:kind='TRANSITION'
        test['kind']=kind;tags.append(kind);x['gaps'].append(test)
    for side,t in zip(('-', '+'),(stations[0],stations[-1])):
        end=t['lo'] if side=='-' else t['hi']
        ray=reference['material_mm']
        if any(abs(edge-end)<1.e-5 for span in ray for edge in span):tags.append('BASE'+side)
    if 'STEP' in row['forms']:tags.append('STEP')
    if any(t['kind']=='cone' for t in stations):tags.append('CONE')
    if 'TRIM' in row['forms']:tags.append('TRIM')
    x['tags']=list(dict.fromkeys(tags)) or ['PLAIN']
    x['ray_mm']=reference['material_mm']
    x['unresolved_ray_mm']=reference['ambiguous_mm']
    return x

def axial(file,reg,meta):
    from derive14 import load
    _,solids=load(file)
    require(len(solids)==1,'SINGLE_BODY_REQUIRED')
    refs={r['key']:r for r in reg['axes']}
    return [probe(solids[0],np.array(meta['box']).reshape(2,3),row,refs[row['key']]) for row in reg['forms']]

def validate(reg):
    rows=reg['gauges']
    require([g['key'] for g in rows]==[f['key'] for f in reg['forms']],'MISSING_GAUGE')
    for x,f,r in zip(rows,reg['forms'],reg['axes'],strict=True):
        cyl=[t for t in f['segments'] if t['kind']=='cylinder']
        require(r['key']==x['key'] and x['axis']==f['axis'] and np.allclose(x['centre'],f['centre'],rtol=0,atol=1.e-6)
                and x['previous']==f['access'] and not x['permitted'],'GAUGE_LINK')
        ds=sorted(set(t['diameter'] for t in cyl))
        require(len(ds)==len(x['diameters']) and abs(x['minimum_mm']-ds[0])<.000001 and
                abs(x['radial_guard_mm']-min(.001,ds[0]*.0005))<1.e-8,'GAUGE_SIZE')
        require([min(t['lo'] for t in cyl),max(t['hi'] for t in cyl)]==x['zone_mm'],'GAUGE_ZONE')
        for d,t in zip(ds,x['diameters']):
            require(abs(t['d_mm']+2*x['radial_guard_mm']-d)<1.e-6 and t['occupied_mm3']>=0,'WRONG_PROBE')
            require(t['interval_mm'][0]<x['zone_mm'][0] and t['interval_mm'][1]>x['zone_mm'][1],'SHORT_SWEEP')
        require(x['sweep']==x['diameters'][0] and x['passage']==outcome(x) and r['material_mm']==x['ray_mm'],'ACCESS_CONFLICT')
    return dict(Counter(g['passage'] for g in rows))

def report(key,title,meta,rows,start):
    pages=[]
    for offset in range(0,len(rows),14):
        batch=rows[offset:offset+14]
        p=Page(key,title,1,meta,'BORE VERIFICATION',start+len(pages));p.items=batch
        p.text(33,256,'VOLUMETRIC CHECK   /   COAXIAL CYLINDER AGAINST SOURCE MATERIAL')
        data=[]
        for g in batch:
            data.append([g['key'],g['axis'],p.number(g['minimum_mm'],6),p.number(g['sweep']['d_mm'],6),
                  str(len(g['diameters'])),g['passage'],str(len(g['gaps'])),' '.join(g['tags'][:3])])
        table(p,'AXIAL PROBES   /   '+p.unit.upper(),['ID','AXIS','MIN D','PROBE D','SIZES','PASSAGE','GAPS','EVIDENCE'],data,[22,24,45,45,27,48,25,132],35,244)
        for i,s in enumerate(['PASS   /   SMALLEST PROBE CLEARS THE FULL MODEL.    FROM + OR -   /   ONE CLEAR ENTRY SIDE.',
              'AIR GAP MEANS LOCAL CLEARANCE ONLY.   LARGER DIAMETERS ARE TESTED SEPARATELY.',
              'PROBE CLEARANCE IS COMPUTATIONAL ONLY.   CONFIRM FIT, TOOL AND PROCESS.']):p.text(34,83-15*i,s,2.8)
        pages.append(p)
    return pages
