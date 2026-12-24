"""Common-material witnesses for STEP. Never move an instance or infer permissible interference."""
import numpy as np,math
from collections import Counter
from draft_sources import require,wire_cut
from draft_sheet import Page,scale_for,size
from detail151 import table
from probe153 import volume,intersection

def traits(s):
    from derive14 import g
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    surface=Counter();cs=[]
    for f in g.sub(s,g.TopAbs_FACE,g.TopoDS.Face):
        ad=g.BRepAdaptor_Surface(f);typ=ad.GetType()
        surface[typ.name.split('_')[-1]]+=1
        if typ!=GeomAbs_Cylinder:continue
        c=ad.Cylinder()
        cs.append((f.Orientation()==TopAbs_REVERSED,c.Radius(),np.asarray(c.Axis().Direction().Coord()),np.asarray(c.Location().Coord())))
    matches=[]
    for inv,r,n,p in cs:
        if not inv:continue
        for reverse,outer,v,q in cs:
            if reverse or outer<=r or abs(v@n)<.999999:continue
            if np.linalg.norm(np.cross(q-p,n))<1.e-5:
                matches.append(dict(inner_mm=r,outer_mm=outer,radial_mm=outer-r,axis=n,point_mm=p))
    if matches:category='COAXIAL'
    elif surface['Torus'] and surface['Cone'] and surface['Cylinder']:category='RIM'
    elif surface['Torus'] or surface['Cone']:category='PROFILE'
    else:category='LOCAL'
    return category,dict(surface),matches

def slice_solid(s):
    from derive14 import g
    box=np.array(g.bbox(s)).reshape(2,3);middle=box.mean(0)
    for ax in np.argsort(np.ptp(box,axis=0)):
        u,n=np.delete(np.eye(3),ax,axis=0);v=np.cross(n,u)
        for t in [0.,.137,-.217,.342]:
            level=float(middle@v+t*np.ptp(box@v))
            try:
                rings,proof=wire_cut(s,[u,v,n],level)
                proof.update(normal=v,location_mm=level)
                return dict(name='SHARED MATERIAL',paths=[h for r in rings for h in [r['outer']]+r['holes']],rings=rings,proof=proof)
            except ValueError:pass
    raise ValueError('NO_SHARED_SLICE')

def pairs(file,reg):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from derive14 import load,g
    _,parts=load(file)
    rows=[];definitions={t['item']:t['code'] for t in reg['occurrences']}
    for pair in reg['pairs']:
        if pair['relation']!='overlap':continue
        i,j=pair['a'],pair['b'];a,b=parts[i-1],parts[j-1]
        s=intersection(a,b)
        solids=list(g.sub(s,g.TopAbs_SOLID,g.TopoDS.Solid))
        vol=volume(s);v1,v2=volume(a),volume(b)
        small,large=(a,b) if v1<=v2 else (b,a)
        diff=BRepAlgoAPI_Cut(small,large)
        require(diff.IsDone() and solids,'VOLUME_DIFFERENCE')
        independent=min(v1,v2)-volume(diff.Shape())
        box=np.array(g.bbox(s)).reshape(2,3)
        first=independent;local=[]
        if abs(first-vol)>max(1.e-7,vol*.0001):
            # Large CSG mass differences can lose digits. Keep the disagreement, independently
            # remeasure in two nested windows on the opposite operand with the original tolerance.
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
            from OCP.gp import gp_Pnt
            for pad in (.17,.47):
                window=BRepPrimAPI_MakeBox(gp_Pnt(*(box[0]-pad)),gp_Pnt(*(box[1]+pad))).Shape()
                sub=intersection(large,window)
                rem=BRepAlgoAPI_Cut(sub,small)
                require(rem.IsDone(),'INCOMPLETE_LOCAL_CUT')
                delta=volume(sub)-volume(rem.Shape())
                local.append(dict(pad_mm=pad,volume_mm3=delta))
                require(abs(delta-vol)<=max(1.e-7,vol*.0001),'LOCAL_VOLUME_DISAGREEMENT')
            independent=local[0]['volume_mm3']
        label,types,coaxial=traits(s)
        components=[]
        for solid in sorted(solids,key=volume,reverse=True):
            components.append(dict(box_mm=np.array(g.bbox(solid)).reshape(2,3),v_mm3=volume(solid)))
        if len(solids)>1:label='MULTI'
        drawing=slice_solid(max(solids,key=volume))
        rows.append(dict(a=i,b=j,definitions=[definitions[i],definitions[j]],box_mm=box,
            common_mm3=vol,removal_mm3=independent,original_delta_mm3=first,window_checks=local,volumes_mm3=[v1,v2],components=components,
            kind=label,surface=types,coaxial=coaxial,section=drawing,release=False))
    for r in rows:
        r['similar']=[[t['a'],t['b']] for t in rows if t is not r and sorted(t['definitions'])==sorted(r['definitions'])
             and t['kind']==r['kind'] and abs(t['common_mm3']-r['common_mm3'])<1.e-6
             and np.allclose(np.sort(np.ptp(t['box_mm'],axis=0)),np.sort(np.ptp(r['box_mm'],axis=0)),rtol=0,atol=.00001)]
    return rows

def report(key,title,meta,rows,start):
    pages=[]
    for idx in range(0,len(rows),6):
        batch=rows[idx:idx+6]
        scale=scale_for(max(1.,max(max(size(t['section'])/[91,41]) for t in batch)),key)
        p=Page(key,title,scale,meta,'INTERFERENCE',start+len(pages))
        p.items=[{k:v for k,v in row.items() if k!='section'} for row in batch]
        p.line(253,36,253,269)
        p.text(33,256,'SHARED MATERIAL   /   LARGEST REGION PER PAIR',2.8)
        data=[]
        for j,t in enumerate(batch):
            x=84+110*(j%2);y=213-66*(j//2)
            ident=str(t['a'])+'-'+str(t['b'])
            q=p.locate(t['section'],[x,y])
            p.text(x-48,y+26,ident+'   '+t['kind']+'   N '+str(len(t['components'])),2.7)
            z=t['section']['proof']
            n=np.array(z['normal']);axis=int(np.argmax(abs(n)))
            data.append([ident,t['kind'],p.number(t['common_mm3']/p.factor**2,8),'XYZ'[axis],p.number(z['location_mm']*n[axis],5)])
        table(p,'COMMON VOLUME   /   '+p.unit.upper()+'3',['PAIR','FORM','VOLUME','AX','CUT'],data,[23,35,45,15,34],258,245)
        p.text(259,256,'OVERLAP CHECK   /   HOLD')
        for i,text in enumerate(['N   /   DISJOINT SOLIDS','VOLUME INCLUDES ALL REGIONS','AX AND CUT   /   SOURCE COORDINATE',
            'VERIFY FIT AND SIMPLIFIED PARTS','NO INSTANCE MOVED','SEE REGISTER FOR ALL EXTENTS']):
            p.text(259,153-16*i,text,2.6)
        p.text(34,46,'SECTIONS OF INTERSECTIONS ONLY   /   MODEL POSITIONS IN ASSEMBLY VIEW',2.6)
        pages.append(p)
    return pages

def audit(r):
    refs=[q for q in r['pairs'] if q['relation']=='overlap']
    cases=r['intrusions']
    require(len(refs)==len(cases),'UNLISTED_INTERFERENCE')
    count=Counter()
    for q,t in zip(refs,cases):
        require((t['a'],t['b'])==(q['a'],q['b']) and not t['release'],'UNVERIFIED_PAIR')
        v=t['common_mm3'];parts=t['components']
        require(v>0 and all(abs(v-other)<=max(1.e-7,v*.0001) for other in (q['common_mm3'],t['removal_mm3'],sum(p['v_mm3'] for p in parts))),'VOLUME_DISAGREEMENT')
        require(all(p['v_mm3']>0 for p in parts) and v<=min(t['volumes_mm3'])+.00001,'IMPROBABLE_VOLUME')
        if abs(t.get('original_delta_mm3',v)-v)>max(1.e-7,v*.0001):
            require([q['pad_mm'] for q in t['window_checks']]==[.17,.47] and all(abs(p['volume_mm3']-v)<=max(1.e-7,v*.0001) for p in t['window_checks']),'MISSING_LOCAL_VERIFICATION')
        for q0 in t['coaxial']:
            require(abs(q0['outer_mm']-q0['inner_mm']-q0['radial_mm'])<1.e-7 and q0['radial_mm']>0,'RADIAL_DIFFERENCE')
        count[t['kind']]+=1
    return dict(intrusions=len(cases),regions=sum(len(t['components']) for t in cases),kinds=dict(count))

def validate(r,pages,f):
    from proof151 import quantitative
    metrics=audit(r)
    refs=r['intrusions'];views=[v for p in pages for v in p['views']]
    require([{k:v for k,v in x.items() if k!='section'} for x in refs]==[a for p in pages for a in p['linked_items']],'CLASH_REGISTER')
    require(len(views)==len(refs),'CLASH_SECTION_COUNT')
    expect=[]
    for q,v in zip(refs,views):
        require(all(v[k]==q['section'][k] for k in ('proof','paths','rings')),'WRONG_CLASH_VIEW')
        z=v['proof'];n=np.array(z['normal']);k=int(np.argmax(abs(n)))
        expect.append([str(q['a'])+'-'+str(q['b']),q['kind'],q['common_mm3']/f**2,'XYZ'[k],z['location_mm']*n[k]])
    for a,b in zip([x for p in pages for x in p['native']['rows'][2:]],expect,strict=True):
        quantitative([a[:3]],[b[:3]],f,8)
        quantitative([a[3:]],[b[3:]],f,5)
    return metrics
