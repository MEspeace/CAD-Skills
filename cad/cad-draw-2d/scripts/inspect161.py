"""Replay native ink, section, index, ordinate evidence and actual DIMENSION endpoints.
The writer's expected path list is not the reference for part geometry."""
import numpy as np
import ezdxf
from native14 import read,digest
from draft_sources import require
from draft_check import pair_paths,check_page
from reading157 import validated_master,entity_map
from audit156 import on,poly
from draft_sheet import ratio
from intent_marks import dims
from legibility157 import analyze
from verify159 import reference,tokens
from oracle157 import _scene
import chain161check


def verify_spans(doc,f,station_rows,options,box,frame,org,reg,depth_origin):
    sizes=dims(doc,f)
    require(all(on(doc,e) for e in doc.modelspace().query('DIMENSION')),'HIDDEN_DIM')
    # Reconstruct support from STEP-backed axial data and the six stock planes.
    features={}
    for g in reg.get('features',[]):
        if g['kind']!='chain' or g['role']!='I' or g['state']!='CLEAR':continue
        a='XYZ'.index(g['axis'])
        if not abs(frame[2,a]):continue
        x=list(g['uv']);x.insert(a,0.)
        features[g['id']]=(np.array(x)+reg['origin_mm'])@frame[:2].T
    D=np.ptp(box[:,2])
    levels=sorted(-box[:,2]+depth_origin[0])
    depth=[i for i,t in enumerate(sizes) if t['axis']==0 and abs(t['amount']-D)<.00001 and
           np.max(abs(np.array([t['a'][0],t['b'][0]])-levels))<.00001]
    require(len(depth)==1,'DEPTH')
    sizes.pop(depth[0])
    results=[]
    for k,key in enumerate(('x','y')):
        row=station_rows[k];loc=np.array(row['stations_mm'])
        ids=row['ids'];witness=np.array(row['witnesses'])
        require(row['axis']==k and len(ids)==len(loc)==len(witness) and min(loc)==0 and
                abs(loc[-1]-np.ptp(box[:,k]))<.00001,'AXIS_RANGE')
        explicit=options.get(key,{})
        if explicit:
            require(len(explicit['at_mm'])==len(loc) and np.max(abs(explicit['at_mm']-loc))<.00001,'STATION_REQUIREMENT')
        require(np.max(abs(witness[:,k]-box[0,k]-loc))<.00001,'STATION_ORIGIN')
        for name,p in zip(ids[1:-1],witness[1:-1]):
            require(name in features and np.linalg.norm(features[name]-p)<.00001,'NO_BORE_DATUM')
        for name,p in zip((ids[0],ids[-1]),(witness[0],witness[-1])):
            require(name=='EXTENT' and box[0,1-k]-.001<=p[1-k]<=box[1,1-k]+.001,'EXTENT_WITNESS')
        edges=[]
        for d in (t for t in sizes if t['axis']==k):
            ends=np.array([d['a'],d['b']])-org
            idx=[]
            for pt in ends:
                close=np.flatnonzero(np.linalg.norm(witness-pt,axis=1)<.00001)
                require(len(close)==1,'DIMENSION_WITNESS_CHANGED')
                idx.append(int(close[0]))
            edges.append(dict(i=idx[0],j=idx[1],mm=d['amount']))
        policy=explicit.get('policy')
        item=chain161check.check(loc,edges,policy)
        chain161check.check_plan(loc,row['proposal'],policy)
        require(sorted((e['i'],e['j']) for e in edges)==sorted((e['i'],e['j']) for e in row['proposal']['edges']),'EDGE_CHANGED')
        item.update(mode=row['proposal']['mode'],observed=edges);results.append(item)
    return results


def main_ink(step,src,layout,doc,reg,options):
    st=read(src/'status.json');basis=read(src/'route.json')
    m,master=validated_master(src);sha=digest(step)
    require(sha==layout['source']==basis['source']==m['source']==st['source_sha256'],'WRONG_MODEL')
    key=st['profile'];first=st['projection']=='first';f=25.4 if key=='US-M' else 1.
    s=doc.header['$LTSCALE']*f
    require(doc.units==master.units==(1 if f>1 else 4) and abs(s-layout['locator_scale'])<1.e-7,'UNITS')
    labels=[t for t in doc.modelspace().query('TEXT') if on(doc,t)]
    words=[e.dxf.text for e in labels]
    require(('A3    '+ratio(round(s,9))) in words and ('UNIT   '+('IN' if f>1 else 'MM')) in words
            and 'REV  1.6.1' in words and ('FIRST' if first else 'THIRD')+' ANGLE   /   '+key in words
            and any(t.endswith(sha[:10].upper()) for t in words),'TITLE')
    u,n=[np.eye(3)['XYZ'.index(c)] for c in basis['axes']]
    frame=np.array([u,np.cross(n,u),n])
    _,bb,_=_scene(str(step.resolve()),sha)
    box=np.sort(np.array([bb[:,0].min(0),bb[:,1].max(0)])@frame.T,axis=0)
    a,b,c=box.mean(0);x,X,y,Y=(237,99,210,97) if first else (99,237,97,210)
    old_s=master.header['$LTSCALE']*f
    old=np.array([[x,y],[x,Y],[X,y],[X,Y]])*old_s-np.array([[a,b],[a,-c],[-c,b],[a,-c]])
    count=4 if layout['section'] else 3
    require(not options.get('section') or count==4,'MANDATORY_CUT')
    require({e.dxf.layer[:3] for e in doc.modelspace() if e.dxf.layer.startswith('V')}==
            {'V%02d'%(j+1) for j in range(count)},'VIEW_COUNT')
    origins=[];records=[];bounds=[]
    for j in range(count):
        before=entity_map(master,j+1,f);after=entity_map(doc,j+1,f)
        require(before.keys()==after.keys(),'VIEW_LAYERS')
        def rect(ink):
            pts=np.vstack([line for k,v in ink.items() if k!='-HID' for line in v])
            return np.array([pts.min(0),pts.max(0)])
        delta=rect(after).mean(0)-rect(before).mean(0)
        origins.append(old[j]+delta);bounds.append(rect(after)/s)
        for k,lines in before.items():pair_paths([q+delta for q in lines],after[k],'VIEW_'+str(j)+k)
        records.append({k or 'FACE':len(lines) for k,lines in after.items()})
    require(abs(origins[0][0]-origins[1][0])<.001 and abs(origins[0][1]-origins[2][1])<.001,'ALIGNMENT')
    require((bounds[2][1,0]<bounds[0][0,0] and bounds[1][1,1]<bounds[0][0,1]) if first else
            (bounds[2][0,0]>bounds[0][1,0] and bounds[1][0,1]>bounds[0][1,1]),'PROJECTION_ORDER')
    for j,(lo,hi) in enumerate(bounds):
        require(min(lo-[25,36])>3 and min([415,292]-hi)>3,'MARGIN')
        for a,b in bounds[:j]:require(max(np.r_[lo-b,a-hi])>4,'VIEW_OVERLAP')
    # Re-evaluate independent section minima from the verified top projection.
    # This also catches an omitted cut if the expectation file is changed with it.
    import shapely as sh
    w,h=np.ptp(box,axis=0)[[0,2]]
    rear=entity_map(master,2,f).get('-HID',[])
    rear=[sh.LineString(line-old[1]) for line in rear]
    load=sum(t.length for t in rear)/(w+h)
    lanes=np.linspace(box[0,0],box[1,0],5)
    plain_scale=layout['alternatives'][0]
    active=0
    for left,right in zip(lanes,lanes[1:]):
        cell=sh.box(left,-box[1,2],right,-box[0,2])
        active+=int(sum(t.intersection(cell).length for t in rear)>max(.29*h,2*plain_scale))
    if load>1.24 and active>=3:require(count==4,'DISTRIBUTED_CUT_REQUIRED')
    if load>.45 and active and count<4:
        require(layout['parent']==1 and any(z['mode']=='LOCAL CUT' and z.get('wave') for z in layout['zones']),'MISSING_INTERIOR')
    need_reading=[i for i,(lo,hi) in enumerate(bounds[:3]) if min(hi-lo)<12-.00001]
    require(set(need_reading)<=set(layout['unresolved_small_views']),'THIN_PROJECTION_LOST')
    def traces(d):return [poly(e)*f for e in d.modelspace().query('LWPOLYLINE[layer=="center"]') if on(d,e)]
    def fill(d):return [np.array(path.vertices)[:,:2]*f for e in d.modelspace().query('HATCH') if on(d,e) for path in e.paths]
    require(words.count('A-A')==int(count==4) and words.count('A')==2*int(count==4),'CUT_NAMES')
    pair_paths([a+origins[0]-old[0] for a in traces(master)] if count==4 else [],traces(doc),'CUT_ROUTE')
    pair_paths([a+origins[3]-old[3] for a in fill(master)] if count==4 else [],fill(doc),'CUT_FILL')
    target=[]
    for e in master.modelspace().query('LINE'):
        if e.dxf.layer not in ('center','short_axis') or not on(master,e):continue
        line=poly(e)*f;point=line.mean(0)
        def dist(j):
            lo,hi=np.array(m['views'][j]['bounds'])
            return np.linalg.norm(np.maximum(lo-point,np.maximum(point-hi,0)))
        j=min(range(4),key=dist)
        if j>=count:continue
        vector=np.diff(line,axis=0)[0];vector/=np.linalg.norm(vector)
        target.append(line+origins[j]-old[j]+np.array([-vector,vector])*2*(s-old_s))
    pair_paths(target,[poly(e)*f for e in doc.modelspace().query('LINE') if e.dxf.layer in ('center','short_axis') and on(doc,e)],'CENTRE')
    edges=[poly(e)*f/s for e in doc.modelspace().query('LINE') if e.dxf.layer=='fine' and on(doc,e)]
    for i,z in enumerate(layout['zones']):
        letter=chr(66+i);j=layout['parent']
        marks=[np.array(t.dxf.insert)[:2]*f/s+[1.55,1.68] for t in labels if t.dxf.text==letter]
        require(len(marks)==1 and letter==z['letter'],'INDEX_LETTER')
        win=(np.array(z['window']).reshape(2,2)+origins[j])/s
        starts=[]
        for k in [0,1]:
            for end in win[:,k]:
                a=win.mean(0);a[k]=end;starts.append(a)
        require(any(min(np.linalg.norm(a-p) for p in starts)<.0001 and abs(np.linalg.norm(b-marks[0])-4)<.0001
                    for a,b in edges),'LEADER_TARGET')
        for xx in win[:,0]:
            for yy in win[:,1]:
                require(sum(np.linalg.norm(a-[xx,yy])<.0001 for a,b in edges)>=2,'INDEX_CORNERS')
    spans=verify_spans(doc,f,layout['chains'],options,box,frame,origins[0],reg,origins[2])
    return dict(views=records,centres=len(target),chains=spans,paths=sum(sum(r.values()) for r in records))


def check(step,src,out,register=None,options=None,replay_master=True):
    from sizecheck159 import _register
    from audit157 import geometry
    opts=options or {};st=read(src/'status.json')
    if replay_master:geometry(step,src/'1/native',st['profile'],st['projection'],read(src/'route.json'))
    reg=read(register) if register else {}
    if register:
        require(reg['sha256']==digest(step) and st['solids']==1,'REGISTER')
        _register(step,reg)
    layout=read(out/'layout.json');require(opts==layout['requested'],'INTENT')
    result=[]
    for i in range(1,2+int(bool(layout['zones']))):
        p=out/str(i);n=p/'native';ck=read(p/'checks.json')
        doc=ezdxf.readfile(n/'readback.dxf')
        if i==1:row=main_ink(step,src,layout,doc,reg,opts)
        else:
            ctx=reference(step,src,layout);ctx['revision']='1.6.1'
            row=tokens(ctx,layout,doc,i);row['paths']=sum(row['paths'])
            require(layout['scale']<layout['locator_scale'],'NO_ENLARGEMENT')
        for fn,k in [('sheet.dwg','dwg_hash'),('readback.dxf','readback_hash'),('sheet.pdf','pdf_hash')]:
            require(digest(n/fn)==ck[k],'CHANGED_'+k)
        verified=check_page(n,read(p/'proof.json'),True);r=analyze(p)
        require(not r['flags'],'PAPER')
        row.update(printed=verified['plot']['visible_samples'],readability=r,dimensions=verified['dimensions'])
        result.append(row)
    from thin161 import checked
    reading=checked(src,out,layout)
    return dict(status='REVIEW',reading=reading,version='1.6.1-local',source=digest(step),profile=st['profile'],
                projection=st['projection'],pages=result,approved=False)
