"""Mechanical multi-detail readback independent of the layout solver and cutter."""
from pathlib import Path
from collections import defaultdict
from itertools import combinations
import ezdxf,numpy as np,shapely as sh
from audit158 import context,same,check_window,read_fill
from audit156 import poly,on
from native14 import read,digest
from draft_check import check_page
from legibility157 import analyze
from draft_sheet import ratio
from oracle157 import _scene
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Pnt


def need(ok,label):
    if not ok:raise ValueError('JOINT_'+label)


def reference(step,src,layout):
    ctx=context(step,src)
    j=layout.get('parent',1)
    need(j in [0,1,2] and layout['source']==ctx['sha'],'SOURCE')
    if j!=1:
        # Use STEP solid bounds to recover drawing registration. No writer
        # origins, generated view contours or solver scores are used.
        _,boxes,_=_scene(str(step.resolve()),ctx['sha'])
        low=boxes[:,0].min(0);high=boxes[:,1].max(0)
        u,w,v=ctx['frame']
        M=np.array([u,v] if j==0 else [w,v])
        base=np.round(np.sort(np.array([low,high])@M.T,axis=0),6).mean(0)
        doc=ezdxf.readfile(src/'1/native/readback.dxf')
        x=99 if ctx['third'] else 237
        mid=np.array([x if j==0 else 336-x,97 if ctx['third'] else 210])
        origin=mid*doc.header['$LTSCALE']*ctx['f']-base
        ink=defaultdict(list)
        for e in doc.modelspace():
            layer=e.dxf.layer
            if layer.startswith('V0'+str(j+1)):
                ink['HID' if layer.endswith('-HID') else 'FACE'].append(sh.LineString(poly(e)*ctx['f']-origin))
        ctx['ink']=ink
    ctx['parent']=j
    ctx['revision']=read(src/'status.json')['version'].split('-')[0]
    return ctx


def locate_markers(doc,f,ctx,layout):
    data=[t for t in doc.modelspace().query('TEXT') if on(doc,t)]
    edges=[poly(e)*f for e in doc.modelspace().query('LINE') if e.dxf.layer=='fine' and on(doc,e)]
    s=doc.header['$LTSCALE']*f
    origin=np.array([218.,155.])*s
    points=np.vstack([np.array(p.coords) for p in ctx['ink']['FACE']])
    origin-=(points.max(0)+points.min(0))/2
    for i,z in enumerate(layout['zones']):
        letter=chr(66+i)
        hits=[t for t in data if t.dxf.text==letter]
        need(len(hits)==1,'INDEX_LETTER')
        label=np.array(hits[0].dxf.insert)[:2]*f/s+[1.55,1.68]
        win=np.array(z['window']).reshape(2,2)/s+origin/s
        match=False
        for a,b in edges:
            near,far=a/s,b/s
            for k in (0,1):
                expected=win.mean(0);expected[k]=win[1,k]
                if np.linalg.norm(near-expected)<1.e-4 and np.linalg.norm(far+4*np.eye(2)[k]-label)<1.e-4:
                    match=True
        need(match,'LEADER_TARGET')
        for xx in win[:,0]:
            for yy in win[:,1]:
                need(sum(np.linalg.norm(a/s-[xx,yy])<.0001 for a,b in edges)>=2,'INDEX_CORNER')
    return origin


def tokens(ctx,layout,doc,which):
    f=ctx['f']
    need(doc.units==(1 if f>1 else 4),'UNITS')
    sc=doc.header['$LTSCALE']*f
    need(abs(sc-layout['scale' if which==2 else 'locator_scale'])<1e-8,'SCALE')
    labels=[e for e in doc.modelspace().query('TEXT') if on(doc,e)]
    words=[e.dxf.text for e in labels]
    need(('REV   '+ctx['revision']) in words and any(t.startswith('SOURCE   '+ctx['sha'][:12].upper()) and t.endswith('/     '+ratio(layout['scale' if which==2 else 'locator_scale'])) for t in words),'DOCUMENT')
    need(any(t.startswith(('THIRD' if ctx['third'] else 'FIRST')+' ANGLE') for t in words),'PROJECTION')
    zones=layout['zones']
    minimum=1 if which==2 and ctx['revision']=='1.6.1' else 2
    need(minimum<=len(zones)<=3 and ctx['parent']==layout.get('parent',1),'COUNT')
    views=[];masks=[];areas=[];samples=0
    for i,z in enumerate(zones):
        need(z['letter']==chr(i+66),'IDENTITY')
        part=sh.box(*z['window']);x,y,w,h=z['slot']
        need(x>=25 and y>=48 and x+w<=415.00001 and y+h<=269.00001,'PANEL_LIMIT')
        slot=sh.box(x,y,x+w,y+h)
        need(all(part.disjoint(p) for p in views) and all(slot.intersection(a).area<1.e-6 for a in areas),'OVERLAP')
        need(np.max(abs(np.array(part.centroid.coords[0])-z['model_center']))<.000001,'CENTRE')
        need(np.allclose(np.ptp(np.array(z['window']).reshape(2,2),axis=0),[z['width'],z['height']],rtol=0,atol=1.e-7),'CROP_SIZE')
        views.append(part);areas.append(slot)
        if z['mode']=='EXTERIOR':masks.append(sh.Polygon())
        else:
            need(i==0 and ctx['parent']==1,'CUT_VIEW')
            masks.append(check_window(ctx,z)[1])
    if which==1:
        origins=[locate_markers(doc,f,ctx,layout)]
        need(any(t.startswith(['FRONT','TOP','RIGHT'][ctx['parent']]+'   /   INDEX') for t in words),'PARENT')
    else:
        origins=[]
        for i,z in enumerate(zones):
            x,y,w,h=z['slot']
            need(z['width']/sc<w-30 and z['height']/sc<h-38,'NO_MARGIN')
            origins.append(np.array([x+w/2,y+(h-12)/2])*sc-z['model_center'])
            name=z['letter']+'   /   '+z['mode']
            actual=[np.array(t.dxf.insert)[:2]*f/sc for t in labels if t.dxf.text==name]
            need(len(actual)==1 and np.max(abs(actual[0]-[x+6,y+h-10]))<.0001,'LABEL_POSITION')
            if not masks[i].is_empty:
                tag='L'+str(z['leg'])+'  V=';depth=[t[len(tag):] for t in words if t.startswith(tag)]
                need(len(depth)==1 and abs(float(depth[0].replace(',','.'))*f-z['level'])<=.0000051*f,'DEPTH_LABEL')
        cut=next((i for i,p in enumerate(masks) if not p.is_empty),None)
        waves=[e for e in doc.modelspace().query('LWPOLYLINE') if e.closed and len(e)>10]
        need(len(waves)==sum('wave' in z for z in zones),'BREAK_COUNT')
        if waves:
            p=sh.Polygon(np.array(waves[0].get_points('xy'))*f-origins[cut])
            need(on(doc,waves[0]) and p.is_valid and p.symmetric_difference(masks[cut]).area<1e-6,'BREAK')
        if cut is not None:
            fill=read_fill(doc,f,origins[cut]);mask=masks[cut];z=zones[cut]
            for angle in {round(a,4) for p,a in fill+ctx['fill']}:
                src=sh.union_all([p for p,a in ctx['fill'] if round(a,4)==angle]).intersection(mask)
                dst=sh.union_all([p for p,a in fill if round(a,4)==angle])
                need(src.symmetric_difference(dst).area<max(.000001,src.area*1.e-8),'HATCH')
            tests=[BRepClass3d_SolidClassifier(s) for s in ctx['solids']]
            for cell,_ in fill:
                q=cell.representative_point()
                if q.distance(cell.boundary)<.0001:continue
                a=gp_Pnt(*(np.array([q.x,q.y,z['level']])@ctx['frame']))
                for classifier in tests:
                    classifier.Perform(a,1.e-6)
                    if classifier.State()==TopAbs_IN:break
                else:need(False,'MATERIAL')
                samples+=1
            need(samples>0,'NO_WITNESS')
        else:need(not len(doc.modelspace().query('HATCH')),'FALSE_FILL')
    actual=defaultdict(list)
    for e in doc.modelspace():
        name=e.dxf.layer
        if not name.startswith('V'):continue
        i=int(name[1:3])-1;role=name[4:] or 'FACE'
        need(0<=i<len(origins) and role in ('FACE','HID','BACK','CUT') and on(doc,e),'INK')
        actual[i,role].append(sh.LineString(poly(e)*f-origins[i]))
    counts=[]
    for i in range(len(origins)):
        for role in ('FACE','HID','CUT','BACK'):
            source=ctx['ink'].get(role,[])
            rear=role in ('CUT','BACK')
            if which==1:expected=[] if rear else source
            else:
                mask=masks[i] if rear else views[i].difference(masks[i])
                expected=[g.intersection(mask) for g in source]
            same(expected,actual[i,role],str(i+1)+'_'+role)
        n=sum(len(v) for (j,k),v in actual.items() if i==j)
        need(n>0,'EMPTY')
        counts.append(n)
    spans=set()
    for dim in doc.modelspace().query('DIMENSION'):
        need(dim.dxf.text in ('<>','') and abs((dim.override().get('dimlfac',1.) or 0)-1)<1.e-8,'DIMENSION')
        pts=np.array([dim.dxf.defpoint2,dim.dxf.defpoint3])[:,:2]*f
        ok=False
        for i,o in enumerate(origins):
            edge=actual[i,'FACE']+actual[i,'BACK']+actual[i,'CUT']
            if not edge:continue
            qs=[sh.Point(t) for t in pts-o]
            if not all(min(p.distance(q) for p in edge)<(.0007 if which==1 else .00001) for q in qs):continue
            if which==2:
                need(all(q.distance(views[i].boundary)>.0001 for q in qs),'CROP_DATUM')
                if not masks[i].is_empty:need(all(q.distance(masks[i].boundary)>.0001 for q in qs),'BREAK_DATUM')
            k=tuple(np.round((pts-o).flatten(),5))
            need(k not in spans,'DUPLICATE_DIMENSION');spans.add(k);ok=True;break
        need(ok,'DATUM')
    return dict(paths=counts,dimensions=len(spans),witnesses=samples)


def check(step,source,folder):
    layout=read(folder/'layout.json')
    ctx=reference(step,source,layout)
    result=[]
    for j in [1,2]:
        page=folder/str(j);n=page/'native';ck=read(page/'checks.json')
        for f,t in [('sheet.dwg','dwg_hash'),('readback.dxf','readback_hash'),('sheet.pdf','pdf_hash')]:
            need(digest(n/f)==ck[t],'HASH')
        row=tokens(ctx,layout,ezdxf.readfile(n/'readback.dxf'),j)
        info=check_page(n,read(page/'proof.json'),True)
        r=analyze(page);need(not r['flags'],'PAPER')
        row.update(printed=info['plot']['visible_samples'],readability=r)
        result.append(row)
    need(layout['scale']<layout['locator_scale'],'GAIN')
    return dict(status='REVIEW',approved=False,source=ctx['sha'],profile=ctx['profile'],pages=result)
