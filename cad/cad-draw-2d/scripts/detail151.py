"""Additional A3 pages. Coordinates are on paper except for the source views and nominal measurements."""
from collections import defaultdict,Counter
import re,math
import numpy as np
import shapely as sh
from draft_sheet import Page,size,centre,scale_for,prepared
from draft_sources import require,projected,bounds

def table(page,title,headers,data,widths,left=200,top=250):
    require(len(data)<=18 and left+sum(widths)<414 and len(widths)==len(headers),'TABLE_SPACE')
    require(all(len(row)==len(headers) for row in data),'TABLE_WIDTH')
    page.native.update(table=(np.array([left,top])*page.s/page.factor).tolist(),
            rows=[[title],headers]+data,widths=widths)
    page.routes.append(dict(table=title,rows=len(data),head=headers))

def annotate(page,q,points,window):
    """Reserve label boxes and route straight leaders to real support points."""
    paths=sh.MultiLineString([(np.array(g)+q['origin'])/page.s for g in q['paths']])
    sh.prepare(paths)
    tree=sh.STRtree(sh.get_parts(paths))
    occupied=[];rays=[]
    left,bottom,right,top=window
    angles=np.arange(0,360,30)
    boundary=np.array([left,bottom,right,top])
    for code,point in points:
        target=(np.array(point)+q['origin'])/page.s
        opts=[]
        for dist in (8,14,23,34,48,68,92,121):
            for angle in angles:
                v=np.array([math.cos(math.radians(angle)),math.sin(math.radians(angle))])
                x,y=target+dist*v
                box=sh.box(x-5.8,y-2.5,x+5.8,y+2.5)
                if x-6<left or x+6>right or y-3<bottom or y+3>top:continue
                if paths.intersects(box) or any(box.intersects(g) for g in occupied+rays):continue
                end=np.array([x,y])-v*5.4
                ray=sh.LineString([target,end])
                if any(ray.intersects(g) for g in occupied):continue
                crossings=sum(ray.crosses(g) for g in rays)
                opts.append((dist+18*crossings+3*len(tree.query(ray,predicate='intersects')),box,ray,(x,y),end))
            if opts and min(v[0] for v in opts)<dist+6:break
        if not opts:
            for x in np.arange(left+7,right-6,12):
                for y in (top-4,top-11,top-18,bottom+4):
                    box=sh.box(x-5.8,y-2.5,x+5.8,y+2.5)
                    if paths.intersects(box) or any(box.intersects(g) for g in occupied):continue
                    delta=np.array([x,y])-target
                    if np.linalg.norm(delta)<6:continue
                    end=target+delta*(1-5.3/np.linalg.norm(delta))
                    ray=sh.LineString([target,end])
                    cost=np.linalg.norm(delta)+48*sum(ray.intersects(g) for g in occupied)
                    opts.append((cost,box,ray,(x,y),end))
        require(opts,'NO_LABEL_LANE '+code)
        _,box,ray,(x,y),end=min(opts,key=lambda t:t[0])
        occupied.append(box);rays.append(ray)
        page.text(x-3.7,y-1.35,code,2.6)
        page.line(*target,*end)
        page.routes.append(dict(key=code,anchor_mm=point,label_paper=[x,y],target_paper=target))

def chain_dimension(page,q,axis,coords,lim=3):
    """Use an independent overall plus distinct ordinate dimensions in separate lanes."""
    ext=q['bounds']-q['origin']
    points=sorted(coords,key=lambda p:p[axis])
    available=[p for p in points if (p[axis]-ext[0,axis])/page.s>=17 and (ext[1,axis]-p[axis])/page.s>=5]
    selected=[]
    for p in available:
        if all(abs(p[axis]-other[axis])/page.s>9 for other in selected):selected.append(p)
    if len(selected)>lim:selected=[selected[i] for i in np.linspace(0,len(selected)-1,lim).round().astype(int)]
    n=0
    for point in selected:
        if page.dimension(q,axis,-8-7*n,point):n+=1
    page.dimension(q,axis,-8-7*n)
    return n

def setup_pages(file,title,key,meta,features,start):
    from derive14 import load
    shape,_=load(file)
    pages=[]
    for k in range(3):
        axis='XYZ'[k]
        group=[r for r in features['holes'] if r['axis']==axis]
        if not group:continue
        iu,iv=[j for j in range(3) if j!=k]
        u,v=np.eye(3)[iu],np.eye(3)[iv]
        view=projected(shape,np.cross(u,v),u,'SETUP '+axis)
        view['exact_box']=np.array(meta['box'])[:,[iu,iv]]
        reference=view['exact_box'][0]
        require(np.max(abs(bounds(view['paths'])-view['exact_box']))<.01,'SETUP_LIMITS')
        for offset in range(0,len(group),15):
            rows=group[offset:offset+15]
            scale=max(1. if len(rows)>=14 else .5,scale_for(max(size(view)/[100,105]),key))
            p=Page(key,title,scale,meta,'AXIS REGISTER',start+len(pages))
            p.line(195,36,195,269)
            p.text(32,257,'SETUP   '+axis+'     /     '+'XYZ'[iu]+'  -  '+'XYZ'[iv])
            q=p.locate(view,[122.,163.])
            pos={r['group']:reference+np.array(r['uv_mm']) for r in rows}
            for x in pos.values():
                c=(x+q['origin'])/scale
                p.line(c[0]-2,c[1],c[0]+2,c[1],'center')
                p.line(c[0],c[1]-2,c[0],c[1]+2,'center')
            for j in range(2):chain_dimension(p,q,j,list(pos.values()))
            box=q['bounds']/scale
            annotate(p,q,list(pos.items()),[max(41,box[0,0]-3.3),max(84,box[0,1]-3.3),193,249])
            data=[]
            for t in rows:
                row=[t['id']]+[p.number(n,5 if p.unit=='in' else 3) for n in (*t['uv_mm'],t['diameter_mm'],t['from_mm'],t['to_mm'],t['span_mm'])]+[t['access']]
                data.append(row)
            table(p,'CYLINDER SEGMENTS   /   '+p.unit.upper(),
                ['REF','XYZ'[iu],'XYZ'[iv],'D','FROM','TO','SPAN','RAY'],data,[24,26,26,23,26,26,26,27])
            p.text(32,63,'MODEL MINIMA   /   '+p.unit.upper())
            p.text(32,50,'   '.join(t+' '+p.number(c) for c,t in zip(features['origins_mm'],'XYZ')),2.6)
            p.text(202,71,'RAY  /  OPEN AXIS OR FREE END IN MODEL SPACE',2.5)
            p.text(202,58,'PLUS AND MINUS REFER TO THE POSITIVE AND NEGATIVE ENDS',2.4)
            p.text(202,45,'SPAN IS THE CYLINDRICAL SURFACE LENGTH. VERIFY TOOL DEPTH.',2.4)
            p.items=rows
            pages.append(p)
    return pages

def level_pages(title,key,meta,features,start):
    pages=[]
    values=features['levels']
    for first in range(0,len(values),54):
        rows=values[first:first+54]
        p=Page(key,title,1,meta,'FACE STATIONS',start+len(pages))
        p.text(33,256,'MODEL AXES     /     PLANE LOCATIONS AND INCREMENTS     /     '+p.unit.upper())
        def fmt(r):
            return [r['key'],p.number(r['offset_mm'],5),p.number(r['step_mm'],5),str(len(r['faces'])) or '0']
        body=[]
        width=[23,37,37,25]
        for i in range(min(18,len(rows))):
            line=[]
            for j in [i,i+18,i+36]:
                line.extend(fmt(rows[j]) if j<len(rows) else ['']*4)
            body.append(line)
        table(p,'AXIAL CHAIN  /  MODEL MINIMA',['REF','OFFSET','STEP','FACES']*3,body,width*3,36,248)
        p.items=rows
        p.text(36,54,'ZERO FACES   /   BOUNDING EXTENT ONLY.     STEP   /   DISTANCE FROM PREVIOUS PLANE ON THE SAME AXIS.',2.7)
        p.text(36,42,'UNROUNDED VALUES GOVERN THE GEOMETRIC CHECK.     CONFIRM FUNCTIONAL DATUMS AND TOLERANCES.',2.7)
        pages.append(p)
    return pages

def placement(components):
    # Grow the offsets in the axonometric plane, using the original assembly centres.
    sizes=np.array([size(v) for v in components]);orig=np.array([centre(v) for v in components])
    direction=orig-orig.mean(0);order=np.argsort(-np.prod(sizes,axis=1))
    best=None
    for ratio in (1.,1.5,2.,3.,5.,8.):
        pos={};penalty=0.
        seed=max(np.max(sizes)*.04,.1)
        for j in order:
            ideal=direction[j]*ratio
            points=[ideal]
            for i,c in pos.items():
                delta=(sizes[i]+sizes[j])*.5+seed
                for sign in (-1,1):
                    points.extend([np.array([c[0]+sign*delta[0],ideal[1]]),np.array([ideal[0],c[1]+sign*delta[1]])])
                    for sign2 in (-1,1):points.append(c+delta*[sign,sign2])
            def clear(p):return all(np.any(abs(p-q)>=(sizes[k]+sizes[j])*.5+seed*.8) for k,q in pos.items())
            free=[p for p in points if clear(p)]
            if not free:break
            p=min(free,key=lambda x:np.linalg.norm(x-ideal))
            penalty+=np.linalg.norm(p-ideal)/seed
            pos[j]=p
        if len(pos)!=len(components):continue
        coords=np.array([pos[i] for i in range(len(components))])
        a,b=(coords-sizes/2).min(0),(coords+sizes/2).max(0)
        merit=max((b-a)/[233,155])*(1+penalty/(70*len(components)))
        if not best or merit<best[0]:best=(merit,coords-(a+b)/2,sizes)
    require(best,'CANNOT_EXPLODE')
    return best[1:]

def exploded_page(title,key,meta,info,start):
    parts=meta['components'];views=[prepared(v['iso']) for v in parts]
    coords,sizes=placement(views)
    # Scale up component spacing separately until balloon and outline envelopes are clear.
    need=max((np.max(np.abs(coords)+sizes*.5,axis=0)*2)/[220,151])
    scale=max(.5,scale_for(need,key))
    for _ in range(20):
        layout=coords/scale
        boxes=[np.r_[c-s/(2*scale),c+s/(2*scale)] for c,s in zip(layout,sizes)]
        if all(not sh.box(*a).intersects(sh.box(*b)) for j,a in enumerate(boxes) for b in boxes[:j]):break
        coords*=1.10
    else:raise ValueError('OVERLAPPING_PARTS')
    require(np.max(abs(layout)+sizes/(2*scale),axis=0)[0]<119,'PARTS_OUTSIDE')
    p=Page(key,title,scale,meta,'EXPLODED INDEX',start)
    p.line(289,36,289,269)
    p.text(32,257,'SOURCE INSTANCES    /    OFFSETS FOR IDENTIFICATION')
    p.text(33,44,'SEE THE ASSEMBLY VIEW FOR INSTALLED POSITIONS.',2.6)
    anchors=[]
    for i,(item,v) in enumerate(zip(info['occurrences'],views)):
        q=p.locate(v,layout[i]+[156,155])
        anchors.append((np.vstack(v['paths'])+q['origin'])/scale)
    occupied=[];leaders=[]
    allink=sh.MultiLineString([(line+v['origin'])/scale for v in p.views for line in v['paths']])
    sh.prepare(allink)
    itree=sh.STRtree(sh.get_parts(allink))
    for i,arr in enumerate(anchors):
        centre=np.mean([arr.min(0),arr.max(0)],0)
        candidates=[]
        for angle in np.arange(0,360,15):
            v=np.array([math.cos(math.radians(angle)),math.sin(math.radians(angle))])
            target=arr[np.argmax(arr@v)]
            for dist in [9,15,24,37,55,78,110]:
                mark=target+dist*v;circle=sh.Point(mark).buffer(5.4)
                if np.any(mark<[34,57]) or np.any(mark>[281,244]):continue
                if allink.intersects(circle) or any(circle.intersects(c) for c in occupied+leaders):continue
                tip=mark-v*5.
                ray=sh.LineString([target,tip])
                if any(ray.intersects(c) for c in occupied):continue
                crosses=sum(ray.crosses(r) for r in leaders)
                candidates.append((dist+12*crosses+4*len(itree.query(ray,predicate='intersects')),mark,circle,target,tip,ray))
                break
        require(candidates,'BALLOON_FAILED')
        _,mark,circle,target,tip,ray=min(candidates,key=lambda t:t[0])
        occupied.append(circle);leaders.append(ray)
        p.circle(mark,5)
        p.text(mark[0]-1.2*len(str(i+1)),mark[1]-1.35,str(i+1),2.7)
        p.line(*target,*tip)
        p.items.append(dict(item=i+1,code=info['occurrences'][i]['code'],layer=p.views[i]['layer'],target=target,
            bubble=mark,leader_end=tip,offset_mm=p.views[i]['origin']))
    rows=[]
    for code,n in info['quantities'].items():
        group=[it for it in info['occurrences'] if it['code']==code]
        source=group[0]
        label=re.sub('[^a-zA-Z0-9 ._-]','',source['name']).strip()[:14] or 'BODY'
        if source['subsolid_count']>1:label='BODY '+str(source['subsolid'])
        rows.append([code,label,str(n),','.join(str(x['item']) for x in group)])
    widths=[16,45,12,41]
    if any(len(row[3])>13 for row in rows):
        for row in rows:
            if len(row[3])>13:row[3]='SEE MAP'
    table(p,'OCCURRENCE INDEX',['REF','SOURCE','Q','BALLOONS'],rows,widths,295,252)
    p.text(295,259,'DIRECT PRODUCT LINKS',3)
    p.text(295,91,'INTERFACE CHECK',3)
    for i,(kind,caption) in enumerate([('touch candidate','TOUCH CANDIDATES'),('overlap','VOLUME OVERLAPS'),('separated','SEPARATED PAIRS'),('needs review','UNRESOLVED')]):
        p.text(295,80-i*11,caption+'    '+str(info['contacts'].get(kind,0)),2.6)
    return p
