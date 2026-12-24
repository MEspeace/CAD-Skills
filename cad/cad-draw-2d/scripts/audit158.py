"""Independent readback checks for B sheets. No focus or layout generator imported."""
from pathlib import Path
import json,copy,argparse
from collections import defaultdict
import ezdxf
import numpy as np
import shapely as sh
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN,TopAbs_ON
from OCP.gp import gp_Pnt
import oracle157
from native14 import read,digest
from audit156 import on,poly
from draft_check import check_page
from legibility157 import analyze


def need(ok,msg):
    if not ok:raise ValueError('B158_'+msg)


def context(step,source):
    audit=read(source/'audit.json');s=read(source/'status.json')
    sha=digest(step)
    need(s['status']=='NATIVE_REVIEW' and sha==s['source_sha256']==audit['source_sha256'],'SOURCE')
    r=read(source/'route.json')
    need(r['source']==sha and len(r['levels'])==len(audit['bands']),'ROUTE')
    for i,(a,b,h) in enumerate(audit['bands']):
        need(abs(h-r['levels'][i])<.000001 and (not i or abs(a-r['turns'][i-1])<.000001),'DEPTH')
    f=25.4 if s['profile']=='US-M' else 1.
    u,n=[np.eye(3)['XYZ'.index(c)] for c in r['axes']]
    frame=np.array([u,-n,np.cross(n,u)])
    solids,boxes,_=oracle157._scene(str(step.resolve()),sha)
    raw=np.vstack([boxes[:,0].min(0),boxes[:,1].max(0)])
    ext=np.sort(raw@frame.T,axis=0)[:,:2]
    master=source/'1/native/readback.dxf'
    need(digest(master)==read(source/'1/checks.json')['readback_hash'],'MASTER_DXF')
    doc=ezdxf.readfile(master)
    third=s['projection']=='third'
    scale=doc.header['$LTSCALE']*f
    # The source layout stores STEP extents to six decimal mm. Quantize ONLY
    # that origin datum; preserve full-precision model, hatch and curve points.
    datum=np.round(ext,6).mean(0)
    orig=np.array([[99,210],[237,210]] if third else [[237,97],[99,97]])*scale-datum
    # Both source views are in exactly the same coordinate system.
    groups=defaultdict(list)
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer[:3] not in ('V02','V04'):continue
        key={'V02':'FACE','V02-HID':'HID','V04-CUT':'CUT','V04-BACK':'BACK'}[layer]
        groups[key].append(sh.LineString(poly(e)*f-orig[int(layer.startswith('V04'))]))
    material=read_fill(doc,f,orig[1])
    return dict(sha=sha,frame=frame,solids=solids,ext=ext,bands=audit['bands'],f=f,
                profile=s['profile'],ink=groups,fill=material,third=third,levels=r['levels'])


def read_fill(doc,f,origin):
    data=[]
    for e in doc.modelspace().query('HATCH'):
        need(on(doc,e),'HIDDEN_FILL')
        rings=[np.array(p.vertices)[:,:2]*f-origin for p in e.paths]
        p=sh.Polygon(rings[0],rings[1:])
        need(p.is_valid and p.area>0,'INVALID_FILL')
        data.append((p,float(e.pattern.lines[0].angle)))
    need(data,'NO_HATCH')
    return data


def check_window(ctx,d):
    frame=sh.box(*d['window'])
    X=np.array(d['window']).reshape(2,2)
    leg=d['leg']
    need(1<=leg<=len(ctx['bands']),'LEG')
    a,b,y=ctx['bands'][leg-1]
    need(a<X[0,0]<X[1,0]<b and abs(ctx['levels'][leg-1]-d['level'])<1.e-9,'DEPTH')
    need(np.all(X[0]>=ctx['ext'][0]-1e-5) and np.all(X[1]<=ctx['ext'][1]+1e-5),'EXTENT')
    need(np.allclose(X.mean(0),d['model_center'],rtol=0,atol=1.e-7) and
         np.allclose(X[1]-X[0],[d['width'],d['height']],rtol=0,atol=1.e-7),'WINDOW')
    cut=sh.Polygon(d['wave']) if 'wave' in d else frame
    need(cut.is_valid and cut.area>0 and frame.covers(cut) and
        (('wave' in d)==(d['mode']=='LOCAL CUT')),'MASK')
    if 'wave' in d:need(cut.boundary.disjoint(frame.boundary),'BREAK_WINDOW')
    return frame,cut


def same(source,observed,tag):
    # Compare with multiplicity as well as point sets. Exact duplicate ink
    # disappears under union and must be caught before evaluating coverage.
    length=sum(x.length for x in source)
    actual=sum(x.length for x in observed)
    need(abs(length-actual)<.00002+1.e-9*length,'LENGTH_'+tag)
    if length<1.e-7:return
    A=sh.union_all(source);B=sh.union_all(observed)
    need(not B.is_empty and A.difference(B.buffer(.000006)).length<.00001,'GAP_'+tag)
    need(B.difference(A.buffer(.000006)).length<.00001,'EXTRA_'+tag)


def check_ink(ctx,d,doc,ordinal):
    unit=ctx['f']
    need(doc.units==(4 if unit==1 else 1),'UNITS')
    scale=doc.header['$LTSCALE']*unit
    view,mask=check_window(ctx,d)
    h=bool(ordinal==2)
    text=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    need('REV   1.5.8' in text and any(t.startswith('SOURCE   '+ctx['sha'][:12].upper()) for t in text),'SOURCE_ID')
    need(any(t.startswith(('THIRD' if ctx['third'] else 'FIRST')+' ANGLE') for t in text),'PROJECTION')
    if h:
        match=[t for t in text if t.startswith('LEG '+str(d['leg'])+'   V = ')]
        need(len(match)==1 and abs(float(match[0].split('=')[1].split()[0].replace(',','.'))*unit-d['level'])<.0000051*unit,'DEPTH_TEXT')
        need(any(t.startswith('B2   /   '+d['mode']+'   A-A   L'+str(d['leg'])) for t in text),'B2_LABEL')
        vertical=any(t.startswith('B2 ') and e.dxf.insert.y*unit/scale<200 for e in doc.modelspace().query('TEXT') for t in [e.dxf.text])
        anchors=[[220,204],[220,95]] if vertical else [[122.5,149],[317.5,149]]
        origins=np.array(anchors)*scale-np.array(d['model_center'])
    else:
        origpts=np.vstack([np.array(z.coords) for z in ctx['ink']['FACE']])
        origins=[np.array([226,157])*scale-(origpts.min(0)+origpts.max(0))/2]
    groups=defaultdict(list);edges=0
    for e in doc.modelspace():
        layer=e.dxf.layer
        if not layer.startswith('V'):continue
        j=int(layer[1:3])-1
        need(0<=j<len(origins) and on(doc,e),'UNEXPECTED_INK')
        key=layer[4:] or 'FACE'
        need(key in ('FACE','HID','CUT','BACK'),'UNCLASSIFIED')
        groups[j,key].append(sh.LineString(poly(e)*unit-origins[j]));edges+=1
    need(edges>0,'NO_STROKES')
    for j in range(len(origins)):
        for layer in ('FACE','HID','CUT','BACK'):
            area=None
            cut_layer=layer in ('CUT','BACK')
            src=ctx['ink'].get(layer,[])
            if j==0 and cut_layer:src=[]
            if h:area=view if not j else mask if cut_layer else view.difference(mask)
            expected=[z.intersection(area) if area is not None else z for z in src]
            same(expected,groups[j,layer],str(j+1)+'_'+layer)
    # Native definition points must be actual geometry, not an override or
    # an endpoint introduced by the clipping rectangle or break line.
    dims=list(doc.modelspace().query('DIMENSION'))
    need(h or len(dims)>=2,'LOCATOR_SIZE')
    for e in dims:
        need(e.dxf.text in ('','<>') and abs((e.override().get('dimlfac',1.) or 0)-1)<1.e-9,'DIM_OVERRIDE')
        xy=np.array([e.dxf.defpoint2,e.dxf.defpoint3])[:,:2]*unit
        ok=False
        for j,o in enumerate(origins):
            ink=groups[j,'FACE']+groups[j,'CUT']+groups[j,'BACK']
            if not ink:continue
            points=[sh.Point(z-o) for z in xy]
            # Overall dimensions reference exact STEP support planes. A
            # tessellated arc can fall just inside that plane. Apply the
            # chordal bound only when BOTH stations are exact STEP extrema.
            distances=[min(a.distance(b) for a in ink) for b in points]
            axis=int(round(e.dxf.angle/90))%2
            exact=(not h and max(abs(np.sort((xy-o)[:,axis])-ctx['ext'][:,axis]))<.000002)
            if max(distances)<.0002 or (exact and max(distances)<=.00066):
                need(not h or all(view.boundary.distance(a)>.0001 and (j==0 or mask.boundary.distance(a)>.0001) for a in points),'CROP_DIMENSION')
                ok=True;break
        need(ok,'DIMENSION_ANCHOR')
    details=dict(edges=edges,dimensions=len(dims),paper_scale=scale)
    if not h:return details
    waves=[e for e in doc.modelspace().query('LWPOLYLINE') if e.closed and e.dxf.layer=='fine' and len(e)>10]
    need(len(waves)==int('wave' in d),'BREAK_COUNT')
    if waves:
        boundary=sh.Polygon(np.array(waves[0].get_points('xy'))*unit-origins[1])
        need(boundary.is_valid and boundary.symmetric_difference(mask).area<1.e-6 and on(doc,waves[0]),'BREAK_SHAPE')
    actual=read_fill(doc,unit,origins[1])
    expected=[(p.intersection(mask),a) for p,a in ctx['fill']]
    for angle in set(round(a,4) for p,a in actual+expected):
        A=sh.union_all([p for p,a in actual if round(a,4)==angle])
        E=sh.union_all([p for p,a in expected if round(a,4)==angle])
        need(A.symmetric_difference(E).area<max(1e-6,E.area*1.e-8),'HATCH_LOCATION')
    # Inverse-map independent sample points into the actual STEP bodies.
    probes=0;inside=0
    classifiers=[BRepClass3d_SolidClassifier(s) for s in ctx['solids']]
    ink=sh.union_all([p for p,a in actual])
    x,y,X,Y=mask.bounds
    for u in np.linspace(x,X,10)[1:-1]:
        for v in np.linspace(y,Y,10)[1:-1]:
            pt=sh.Point(u,v)
            if not mask.contains(pt) or ink.boundary.distance(pt)<.003:continue
            pos=gp_Pnt(*(np.array([u,v,d['level']])@ctx['frame']))
            verdict=[]
            for c in classifiers:
                c.Perform(pos,1.e-6);verdict.append(c.State())
            if TopAbs_ON in verdict:continue
            need((TopAbs_IN in verdict)==ink.contains(pt),'STEP_HATCH')
            probes+=1;inside+=int(TopAbs_IN in verdict)
    # An 8 x 8 grid can miss a thin wall entirely. Add one interior
    # witness per connected hatch cell, distinct from grid points.
    witnesses=0
    for region,_ in actual:
        if region.area<1.e-8:continue
        point=region.representative_point()
        if region.boundary.distance(point)<.0001:continue
        pos=gp_Pnt(*(np.array([point.x,point.y,d['level']])@ctx['frame']))
        supported=False
        for c in classifiers:
            c.Perform(pos,1.e-6)
            if c.State()==TopAbs_IN:supported=True;break
        need(supported,'STEP_MATERIAL_WITNESS')
        probes+=1;inside+=1;witnesses+=1
    need(probes>0 and inside>0 and witnesses>0,'NO_MATERIAL_PROBE')
    details['witnesses']=witnesses
    details.update(hatch_mm2=ink.area,probes=probes,material_points=inside)
    return details


def audit(step,source,folder):
    ctx=context(step,source)
    d=read(folder/'focus.json');rep=[]
    for i in [1,2]:
        page=folder/str(i);n=page/'native'
        ck=read(page/'checks.json')
        for f,t in [('sheet.dwg','dwg_hash'),('sheet.pdf','pdf_hash'),('readback.dxf','readback_hash')]:
            need(digest(n/f)==ck[t],'ARTIFACT_CHANGED')
        out=check_ink(ctx,d,ezdxf.readfile(n/'readback.dxf'),i)
        manifest=read(page/'proof.json')
        need(manifest['source']==ctx['sha'] and manifest['profile']==ctx['profile'],'PROFILE')
        status=check_page(n,manifest,True)
        readout=analyze(page)
        need(not readout['flags'],'READABILITY')
        out.update(ink_samples=status['plot']['visible_samples'],layout=manifest['notes'],paper=readout)
        rep.append(out)
    need(rep[0]['paper_scale']>rep[1]['paper_scale'],'GAIN')
    return dict(status='REVIEW',approved=False,source=ctx['sha'],profile=ctx['profile'],mode=d['mode'],pages=rep)
