"""Independent checks from specified dimensions, native readback, STEP, DXF and the printed PDF."""
from pathlib import Path
import sys,math,copy,json,re,hashlib,tempfile,subprocess,io
import numpy as np, shapely as sh, ezdxf
from PIL import Image,ImageFilter
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'sw/v154/tools'),str(ROOT/'cad/cad-draw-2d/scripts')]
from requirements155 import read_jobs,require
from reference155 import reference,compare_solid,read,sha
from silhouette import load,project,compare,decompose,gaps
from mc_intersection import section
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.gp import gp_Pnt

def expected(x):
    # Each shown dimension is derived from an input field. Model equations are checked separately.
    names={'CentralDia@BoreCutSketch':'bore'}
    if 'journal' in x:
        names.update({'JournalDia@JournalSketch':'journal','ShoulderDia@ShoulderSketch':'shoulder',
            'CollarDia@CollarSketch':'collar','ShoulderReach@Shoulder':'reach','CollarLength@Collar':'stop','Overall@Journal':'length'})
    else:
        names['Thickness@Base']='thick'
        if 'outer' in x:
            names.update({'Outside@BaseSketch':'outer','BoltDia@BoltCutSketch':'mount','BoltRadius@BoltCutSketch':'radius'})
        else:
            names.update({'Length@BaseSketch':'length','Width@BaseSketch':'width','PitchX@MountCutSketch':'px',
                'PitchY@MountCutSketch':'py','MountDia@MountCutSketch':'mount'})
        if 'hub' in x:
            names.update({'HubDia@HubSketch':'hub','TotalDepth@Hub':'full'})
        if 'counter' in x:
            names.update({'RecessDia@RecessSketch':'counter','SeatDepth@Recess':'seat'})
        if 'pocket_z' in x:
            names.update({'CavityDepth@Cavity':'pocket_z','CavityLength@CavitySketch':'pocket_x','CavityWidth@CavitySketch':'pocket_y'})
    src=dict(x,full=x.get('rise',0)+x.get('thick',0),radius=x.get('pcd',0)/2)
    return {name:src[key] for name,key in names.items()}

def symbol(key,x,us):
    abbr=key.split('@')[0]
    cnt=x.get('count',4) if abbr in ['BoltDia','MountDia','RecessDia'] else 0
    return ((str(cnt)+('X' if us else '-')) if cnt else '')+('Ø' if abbr=='Outside' or 'Dia' in abbr else '')

def normal(z):
    return ''.join(str(z).split()).replace('<MOD-DIAM>','Ø').replace('%%c','Ø').replace(',','.')

def check_value(text,prefix,mm,unit):
    source=normal(text)
    require(source.startswith(prefix),'DIAMETER_OR_MULTIPLICITY')
    value=source[len(prefix):]
    # Strict parsing prevents a quantity in a 4X prefix from passing for a diameter of 4.
    require(re.fullmatch(r'\d*\.?\d+',value) and abs(float(value)-mm/unit)<(.005001 if unit==1 else .00005001),'STALE_DISPLAY')

def dimensions(row,x,name,us,doc):
    unit=25.4 if us else 1.
    target=expected(x);seen={};texts=[]
    candidates=list(doc.modelspace().query('DIMENSION'))
    for ix,v in enumerate(row['views']):
        for dim in v['dimensions']:
            k,owner,model=dim['id'].split('@');key=k+'@'+owner
            require(key in target and key not in seen and model==name+'.Part','MODEL_REFERENCE')
            require(ix==(0 if owner.endswith('Sketch') else 1),'WRONG_VIEW')
            require(dim['visible']==1 and not dim['dangling'] and not dim['manual'],'UNLINKED_OR_OVERRIDE')
            require(dim['unitCode']==(3 if us else 0),'OVERRIDDEN_UNIT')
            mm=target[key]
            require(max(abs(dim[f]-mm) for f in ['linkedMM','mm'])<2e-5,'PARAMETER_VALUE')
            prefix=symbol(key,x,us)
            require(normal(dim['prefix'])==prefix,'PREFIX')
            check_value(''.join(dim['txt']),prefix,mm,unit)
            pos=np.array(dim['position'][:2])*1000
            require(all(np.linalg.norm(pos-xy)>5 for xy in texts),'DUPLICATE_OR_OVERLAPPING')
            texts.append(pos)
            matches=[e for e in candidates if np.linalg.norm(np.array(e.dxf.text_midpoint)[:2]*unit-pos)<.05]
            require(len(matches)==1,'MEASUREMENT_LOCATION '+k)
            ent=matches[0];candidates.remove(ent)
            require(abs(ent.get_measurement()*unit/v['scale']-mm)<.00002,'MEASUREMENT_GEOMETRY')
            require(normal(ent.dxf.text)==prefix.replace('Ø','')+'<>','VALUE_REPLACED')
            printed=''.join(t.dxf.text for t in ent.virtual_entities() if t.dxftype() in ('TEXT','MTEXT'))
            check_value(printed,prefix,mm,unit)
            seen[key]=mm
    require(seen.keys()==target.keys() and not candidates,'INCOMPLETE_DIMENSIONS')
    return seen

def anchors(x):
    pts=[(0.,0.)]
    if 'px' in x:
        pts.extend((sx*x['px']/2,sy*x['py']/2) for sx in (-1,1) for sy in (-1,1))
    if 'pcd' in x:
        pts.extend((math.sin(t)*x['pcd']/2,math.cos(t)*x['pcd']/2) for t in np.arange(x['count'])*math.tau/x['count'])
    return np.array(pts)

def centers(f,x,doc,unit):
    goal=anchors(x)*.5+np.array(f['position'])*1000
    require(all(q['visible']==1 and not q['detached'] and q['lines'] for q in f['marks']),'CENTER_HIDDEN')
    require(sum(m['members'] for m in f['marks'])==len(goal),'CENTER_MEMBERS')
    items=[ent for ent in doc.modelspace().query('INSERT') if ent.dxf.name.startswith('SW_CENTERMARKSYMBOL_')]
    raw=[t for ent in items for t in ent.virtual_entities()]
    require(raw,'MISSING_CENTER')
    rays=np.array([np.array([t.dxf.start,t.dxf.end])[:,:2]*unit for t in raw if t.dxftype()=='LINE'])
    arcs=[e for e in raw if e.dxftype()=='ARC']
    mids=np.array(f['position'])*1000
    for i,pt in enumerate(goal):
        # A circular pattern uses radial strokes crossed by a concentric pitch arc.
        start=rays[np.linalg.norm(rays[:,0]-pt,axis=1)<.003]
        vec=start[:,1]-pt
        require(len(vec)>=2 and np.min(np.linalg.norm(vec,axis=1))>.2,'CENTER_STROKE')
        n=vec/np.linalg.norm(vec,axis=1)[:,None]
        if i and 'pcd' in x and len(vec)==2:
            require(np.min(n@n.T)<-.999 and abs(np.dot(n[0],pt-mids))>np.linalg.norm(pt-mids)-.001,'RADIAL_CENTER')
            def through(a):
                c=np.array(a.dxf.center)[:2]*unit
                if np.linalg.norm(c-mids)>.003 or abs(a.dxf.radius*unit-np.linalg.norm(pt-mids))>.003:return False
                t=math.degrees(math.atan2(*(pt-c)[::-1]))
                return (t-a.dxf.start_angle)%360<=(a.dxf.end_angle-a.dxf.start_angle)%360+.001
            require(any(through(a) for a in arcs),'PITCH_CENTER_ARC')
        else:
            require(len(vec)==4 and np.linalg.norm(n.sum(axis=0))<.001 and np.min(abs(n@n.T))<.001,'CENTER_CROSS')
    return len(goal)

def framing(job,x,row,doc):
    v=row['views'];p=row['properties'];first=job['projection']=='first';us=job['profile']=='US-M'
    require(len(v)==5 and row['profile']==job['profile'] and row['projection']==job['projection'],'CASE_PROFILE')
    require((p[4]!=0)==first and p[0]==(2 if us else 8),'ANGLE_OR_FORMAT')
    require(row['unit']==('in' if us else 'mm') and doc.units==(1 if us else 4),'WRONG_UNITS')
    notes=[' '.join(t.plain_text().split()) for t in doc.modelspace().query('MTEXT')]
    require(notes.count('A')==2 and any(job['profile']+' / '+('FIRST' if first else 'THIRD')+' ANGLE / '+row['unit']+' / 1:2' in s for s in notes),'TITLE_OR_CUT_LABEL')
    a,b,c=[np.array(t['position']) for t in v[:3]]
    require((a[1]>b[1])==first and a[0]<c[0] and abs(a[0]-b[0])+abs(a[1]-c[1])<1e-7,'VIEW_PLACEMENT')
    side=1 if first else -1
    # In first angle, the right-hand cell shows the left face.
    front=[1,0,0,0,1,0,0,0,1];top=[1,0,0,0,0,1,0,-1,0];lateral=[0,0,-side,0,1,0,side,0,0]
    for item,angles in zip(v,[front,top,lateral,None,top]):
        require(item['scale']==(.4 if angles is None else .5),'SCALE')
        if angles:require(np.allclose(item['transform'][:9],angles,atol=1e-7),'VIEW_HANDEDNESS')
    cut=v[4]['section'];level=x.get('py',0)/2 if job['family']=='adapter' else 0
    require(cut['label']=='A' and not cut['partial'] and not cut['surfaceOnly'],'FULL_CUT_REQUIRED')
    require(max(abs(np.array(cut['line'][1::3])*1000-level))<.00002,'STALE_CUT_ELEVATION')
    return level

def arrow_check(row,doc,unit,level):
    v=row['views'];sec=v[4]['section'];expect=np.array(v[0]['position'])*1000
    lines=np.array(sec['line']).reshape(-1,2,3)[:,:,:2]*500+expect
    arrows=np.array(sec['arrows']).reshape(-1,2,3)[:,:,:2]*1000
    require(len(arrows)==2 and all(abs(arr[0,0]-arr[1,0])<.001 and arr[0,1]>arr[1,1]+1 for arr in arrows),'ARROW_DIRECTION')
    y=expect[1]+level/2
    require(all(min(abs(arr[:,1]-y))<.001 for arr in arrows),'ARROW_NOT_AT_CUT')
    targets=list(np.vstack([lines,arrows]));remove=[];tips=list(arrows[:,1])
    for e in doc.modelspace():
        if e.dxf.layer!='0':continue
        if e.dxftype()=='LINE':
            pair=np.array([e.dxf.start,e.dxf.end])[:,:2]*unit
            for i,planned in enumerate(targets):
                if np.max(abs(pair-planned))<.0001:
                    targets.pop(i);remove.append(e);break
        elif e.dxftype()=='MTEXT':
            require(e.plain_text()=='A','EXTRA_TEXT');remove.append(e)
        elif e.dxftype()=='SOLID' or (e.dxftype()=='INSERT' and e.dxf.name in ('_Open30','_Closed')):
            if e.dxftype()=='SOLID':
                tri=np.asarray(e.vertices())[:,:2]*unit
                tip=tri[np.argmin(tri[:,1])]
                require(np.count_nonzero(tri[:,1]>tip[1]+1)==2,'REVERSED_TIP')
            else:
                tip=np.array(e.dxf.insert)[:2]*unit
                vertices=[np.array(t)[:2]*unit for l in e.virtual_entities() for t in [l.dxf.start,l.dxf.end]]
                require(min(p[1] for p in vertices)>tip[1]-.001 and max(p[1] for p in vertices)>tip[1]+1,'OPEN_ARROW')
            indexes=[i for i,pt in enumerate(tips) if np.linalg.norm(pt-tip)<.003]
            require(len(indexes)==1,'ARROW_TIP');tips.pop(indexes[0]);remove.append(e)
    require(not targets and not tips,'MISSING_CUT_SYMBOL')
    return remove

def body_refs(x,kind,level,v):
    target=reference(kind,x)
    L=2*max(x.values())+1
    box=BRepPrimAPI_MakeBox(gp_Pnt(-L,-L,-L),gp_Pnt(L,level,L)).Shape()
    cut=BRepAlgoAPI_Common(target,box)
    require(cut.IsDone(),'HALF_SPACE')
    ref={i:project(cut.Shape() if i==4 else target,v[i]) for i in (0,1,2,4)}
    edges=section(target,[0,1,0],level,[1,0,0],[0,0,-1],sag=.0003)
    hatch=[sh.LineString(np.asarray(l)*.5+np.asarray(v[4]['transform'][9:11])*1000) for l in edges]
    return target,ref,hatch

def fills(v,doc,unit,ref):
    edges=[]
    for h in doc.modelspace().query('HATCH'):
        require(h.dxf.pattern_name and not h.dxf.solid_fill and h.pattern and len(h.pattern.lines)>0,'EMPTY_HATCH')
        for ring in h.paths:
            for e in ring.edges:edges.append(sh.LineString(np.array([e.start,e.end])*unit))
    require(len(doc.modelspace().query('HATCH'))==v[4]['section']['hatches'],'HATCH_FACE_COUNT')
    require(not gaps(ref,edges)[1] and not gaps(edges,ref)[1],'SECTION_CUT_FACE')
    return len(edges)

def contours(rows,ref,v):
    for i in ref:
        q=compare(ref[i],rows[i],v[i]['mode'])
        require(not any(z[1] for z in q.values()),'PROJECTION_'+str(i)+' '+str(q)[:300])

def ink(file,props,rows):
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)/'p'
        subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',file,root],check=True,capture_output=True,timeout=90)
        with Image.open(io.BytesIO(root.with_suffix('.pgm').read_bytes())) as im:
            w,h=im.size;mask=np.asarray(im.filter(ImageFilter.MinFilter(3)))<190
    size=np.array(props[5:7])*10000
    require(max(abs(size-[w,h]))<=2,'PAPER_SIZE')
    count=0
    for ix,row in enumerate(rows):
        for line in row[0]:
            p=np.asarray(line.coords);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            z=np.linspace(0,d[-1],max(3,int(math.ceil(d[-1]/.08))+1))
            x,y=[np.interp(z,d,p[:,k])*10 for k in (0,1)]
            require(x.min()>0 and y.min()>0 and x.max()<w and y.max()<h,'OUTSIDE_SHEET')
            hits=mask[np.floor(size[1]-y).astype(int),np.floor(x).astype(int)]
            require(hits.all(),'INVISIBLE_CONTOUR '+str(ix)+' '+str(np.sum(~hits)))
            count+=len(hits)
    return count

def one(root,job,i,negative=False):
    name=job['id']+'_'+'AB'[i];home=root/name;state=job['states'][i];x=state['mm']
    view=read(home/'views.json');model=read(home/'model.json')
    require(view['part']==name+'.SLDPRT' and model['sourceHash']==job['sourceHash'],'SOURCE')
    us=job['profile']=='US-M';unit=25.4 if us else 1.
    doc=ezdxf.readfile(home/(name+'.dxf'))
    require(all(not e.dxf.invisible and not doc.layers.get(e.dxf.layer).is_off() and not doc.layers.get(e.dxf.layer).is_frozen() and doc.layers.get(e.dxf.layer).dxf.plot for e in doc.modelspace()),'INVISIBLE_ENTITIES')
    if job['family']=='adapter':
        eqs=[s.replace(' ','') for s in model['equations']]
        for axis,key in (('X','px'),('Y','py')):
            driven='Recess'+axis+'@RecessSketch'
            require('"'+driven+'"="Pitch'+axis+'@MountCutSketch"' in eqs and
                    abs(model['dimensions'][driven]-x[key])<2e-5,'UNJUSTIFIED_PITCH_SUPPRESSION')
    v=view['views'];level=framing(job,x,view,doc)
    dim=dimensions(view,x,name,us,doc)
    if i:
        resave=read(home/'resave.json')
        require(dimensions(resave,x,name,us,doc)==dim,'CHANGED_ON_REOPEN')
    count=centers(v[0],x,doc,unit)
    remove=arrow_check(view,doc,unit,level)
    target,ref,hatch=body_refs(x,job['family'],level,v)
    actual,volume=load(home/(name+'.step'))
    solid=compare_solid(target,actual,state['volume'])
    marks=fills(v,doc,unit,hatch)
    for e in remove:doc.modelspace().unlink_entity(e)
    rows=decompose(doc,v);contours(rows,ref,v)
    for e in remove:doc.modelspace().add_entity(e)
    dots=ink(home/(name+'.pdf'),view['properties'],rows)
    faults=challenges(view,doc,job,x,name,us,unit,rows,ref,hatch,level) if negative else []
    files={str(p.name):sha(p) for p in sorted(home.iterdir()) if p.suffix.lower() in ['.step','.slddrw','.sldprt','.pdf','.dxf','.json']}
    require(len(files)==7+i,'MISSING_FILE')
    return dict(name=name,profile=job['profile'],angle=job['projection'],unit=view['unit'],mm=dim,center_count=count,cut_y_mm=level,cut_boundaries=marks,
        face_hatches=v[4]['section']['hatches'],solid=solid,profiled_views=4,visible_samples=dots,rejected=faults,files=files)

def challenges(view,doc,job,x,name,us,unit,rows,ref,hatch,level):
    blocked=[]
    def fails(test,fn,reason):
        try:fn()
        except ValueError as exc:
            require(reason in str(exc),test+' UNRELATED_FAILURE '+str(exc))
            blocked.append(dict(test=test,code=reason));return
        raise AssertionError('MISSED '+test)
    def semantic(change):
        bad=copy.deepcopy(view)
        change(bad)
        return bad
    def dimtest(label,reason,field,value):
        bad=semantic(lambda q:q['views'][0]['dimensions'][0].update({field:value}))
        fails(label,lambda:dimensions(bad,x,name,us,doc),reason)
    dimtest('stale numerical text','STALE_DISPLAY','txt',[view['views'][0]['dimensions'][0]['prefix'],'9999'])
    dimtest('manual override','UNLINKED_OR_OVERRIDE','manual',True)
    dimtest('stale attached model','PARAMETER_VALUE','linkedMM',999)
    dimtest('per-dimension unit','OVERRIDDEN_UNIT','unitCode',0 if us else 3)
    bad=semantic(lambda q:q['views'][0]['dimensions'].pop())
    fails('missing dimension',lambda:dimensions(bad,x,name,us,doc),'INCOMPLETE_DIMENSIONS')
    bad=semantic(lambda q:q['views'][0]['dimensions'].append(copy.deepcopy(q['views'][0]['dimensions'][0])))
    fails('duplicate dimension',lambda:dimensions(bad,x,name,us,doc),'MODEL_REFERENCE')
    bad=semantic(lambda q:q['views'][0]['marks'][0].update(detached=True))
    fails('lost center mark',lambda:centers(bad['views'][0],x,doc,unit),'CENTER_HIDDEN')
    bad=semantic(lambda q:q['views'][4]['section']['line'].__setitem__(1,level*.001+.001))
    fails('stale section offset',lambda:framing(job,x,bad,doc),'STALE_CUT_ELEVATION')
    bad=semantic(lambda q:q['views'][4]['section'].update(surfaceOnly=True))
    fails('material only',lambda:framing(job,x,bad,doc),'FULL_CUT_REQUIRED')
    bad=semantic(lambda q:q['views'][4]['transform'].__setitem__(7,1))
    fails('upside-down section',lambda:framing(job,x,bad,doc),'VIEW_HANDEDNESS')
    bad=semantic(lambda q:q['properties'].__setitem__(4,1-int(q['properties'][4])))
    fails('projection convention',lambda:framing(job,x,bad,doc),'ANGLE_OR_FORMAT')
    bad=semantic(lambda q:q['views'][4]['section']['arrows'].__setitem__(4,q['views'][4]['section']['arrows'][1]+.001))
    fails('arrow flipped',lambda:arrow_check(bad,doc,unit,level),'ARROW_DIRECTION')
    # Choose an exposed section line that is not a cut boundary if such a line is available.
    v=view['views']
    special=rows[4][0]
    lengths=[g.difference(sh.buffer(sh.union_all(hatch),.015)).length for g in special]
    idx=int(np.argmax(lengths)) if max(lengths)>.1 else int(np.argmax([g.length for g in special]))
    damaged=[[list(a),list(b)] for a,b in rows];line=damaged[4][0].pop(idx)
    fails('removed background line' if max(lengths)>.1 else 'removed section line',lambda:contours(damaged,ref,v),'PROJECTION_4')
    damaged[4][0].append(sh.LineString(np.array(line.coords)+[.65,.45]))
    fails('same count shifted section',lambda:contours(damaged,ref,v),'PROJECTION_4')
    fails('incorrect face boundary',lambda:fills(v,doc,unit,[*hatch,sh.LineString([(1,2),(3,4)])]),'SECTION_CUT_FACE')
    return blocked

def wrong(home,review,job):
    name=job['id']+'_B';us=job['profile']=='US-M';unit=25.4 if us else 1.
    v=read(home/'views.json')
    doc=ezdxf.readfile(review/'wrong.dxf')
    dims=list(doc.modelspace().query('DIMENSION'))
    hidden=next(p for p in v['views'][0]['dimensions'] if p['id'].startswith('CentralDia@'))
    pos=np.array(hidden['position'][:2])*1000
    x=job['states'][1]['mm']
    require(len(dims)==len(expected(x))-1 and all(np.linalg.norm(np.asarray(d.dxf.text_midpoint)[:2]*unit-pos)>.05 for d in dims),'WRONG_FAULT')
    try:dimensions(v,x,name,us,doc)
    except ValueError as exc:
        require(str(exc)=='MEASUREMENT_LOCATION CentralDia','NOT_TARGETED '+str(exc))
        return dict(name=name,issue=str(exc),visible=len(dims),required=len(expected(x)),faulty_drawing=sha(review/(name+'.SLDDRW')),faulty_dxf=sha(review/'wrong.dxf'),faulty_pdf=sha(review/'wrong.pdf'))
    raise AssertionError('Native change was not detected')

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preflight',action='store_true')
    p.add_argument('root',type=Path);p.add_argument('--capture',action='store_true')
    p.add_argument('--faults',type=Path);p.add_argument('--cold',type=Path)
    a=p.parse_args();root=a.root.resolve()
    jobs=read_jobs(root/'mechanical.txt');require(read(root/'jobs.json')==jobs,'INPUT_CHANGED')
    if a.preflight:
        require(jobs==read_jobs(ROOT/'examples/mechanical.txt'),'FIXTURE_SCOPE')
        baseline=read(root/'validation.json')
        require(baseline['version']=='1.5.5-local','SOURCE_VERSION')
        for j in jobs:
            name=j['id']+'_A'
            folder=root/'models'/name
            require(read(folder/'model.json')['sourceHash']==j['sourceHash'] and
                    sha(folder/(name+'.SLDPRT'))==read(folder/'reference.json')['files'][name+'.SLDPRT'],'WRONG_SOURCE_PART')
        print('Source plan and original part hashes checked.')
        return
    data=[];mistakes=[];cold=[]
    require(not a.capture or (a.cold and a.faults),'CAPTURE_REQUIRES_LIVE_TRIALS')
    for job in jobs:
        for i,st in enumerate(job['states']):
            t=one(root/'models',job,i,True)
            name=t['name'];home=root/'models'/name
            data.append(t)
            if a.cold:
                back=a.cold/name
                old=read(home/'views.json');new=read(back/'views.json')
                doc=ezdxf.readfile(back/(name+'.dxf'))
                level=framing(job,st['mm'],new,doc)
                require(dimensions(new,st['mm'],name,t['unit']=='in',doc)==t['mm'],'COLD_DIMENSIONS')
                require(centers(new['views'][0],st['mm'],doc,25.4 if t['unit']=='in' else 1.)==t['center_count'],'COLD_CENTERS')
                for u,v in zip(old['views'],new['views'],strict=True):
                    require(u['configuration']==v['configuration'] and np.allclose(u['transform'],v['transform'],rtol=0,atol=1e-7),'COLD_VIEW')
                cold.append(dict(name=name,views=len(new['views']),dimension_count=len(t['mm']),level_mm=level,sha256=sha(back/'views.json')))
            print(name,'OK',len(t['mm']),t['center_count'],len(t['rejected']),flush=True)
        if a.faults:mistakes.append(wrong(home,a.faults/name,job))
        require(data[-2]['mm']!=data[-1]['mm'],'NO_ACTUAL_EDIT')
    artifact=root/'validation.json'
    prior=None if a.capture else read(artifact)
    summary=dict(pairs=len(data),profiles=len(set(t['profile'] for t in data)),dimension_count=sum(len(t['mm']) for t in data),
        center_count=sum(t['center_count'] for t in data),cut_count=len(data),projected_views=sum(t['profiled_views'] for t in data),
        visible_samples=sum(t['visible_samples'] for t in data),in_memory=sum(len(t['rejected']) for t in data),native_negative=len(jobs),
        updated_lengths=sum(sum(1 for k,mm in x['mm'].items() if mm!=y['mm'][k]) for x,y in zip(data[::2],data[1::2])))
    if a.capture:
        require(len(cold)==len(data) and len(mistakes)==len(jobs),'INCOMPLETE')
        result=dict(version='1.5.6-local',state='REVIEW',approved=False,summary=summary,cases=data,native_faults=mistakes,relocated=cold)
        with artifact.open('x',encoding='utf8') as fp:json.dump(result,fp,ensure_ascii=False,indent=2,allow_nan=False)
    else:
        require(prior['summary']==summary and not prior['approved'] and prior['state']=='REVIEW','RECORD_CHANGED')
        require(len(prior['relocated'])==len(data) and len(prior['native_faults'])==len(jobs),'COLD_RECORD')
        for t,old in zip(data,prior['cases'],strict=True):
            require(all(t[k]==old[k] for k in t if k!='solid'),'CASE_CHANGED')
            require(all(math.isclose(value,old['solid'][k],rel_tol=1.e-9,abs_tol=1.e-7) for k,value in t['solid'].items()),'VOLUME')
        if a.cold:require(cold==prior['relocated'],'COLD_CHANGED')
        if a.faults:require(mistakes==prior['native_faults'],'FAULT_CHANGED')
    print(json.dumps(summary))
if __name__=='__main__':main()
