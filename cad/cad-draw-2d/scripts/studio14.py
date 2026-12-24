"""Build a CN-M review sheet, then open the saved DWG in a second AutoCAD process."""
from pathlib import Path
import ezdxf
from cad import render,need
from layout14 import np,sh,literal,encode,table,scale_for,fit,arrange
from auto14 import derive,serial
from native14 import backend,read,digest,write

def sheet(d,spec,file):
    try:return layout(d,spec,file,False)
    except ValueError as error:
        if 'rings' not in d or not str(error).startswith('REVIEW:'):raise
        try:result=layout(d,spec,file,True)
        except ValueError:
            if 'intersection' not in str(error):raise
            result=layout(d,spec,file,False,True)
        result['relayout']=str(error)
        return result

def layout(d,spec,file,split,force=False,dy=0):
    src=[np.asarray(p,float) for p in d['proj']]
    part='rings' in d
    review=['REVIEW_ONLY']+list(spec.get('review',[]))
    rows,widths=table(spec,review)
    need(not(part and rows),'separate the part and BOM pages')
    if part:
        cut=[np.asarray(p) for r in d['rings'] for p in [r['outer']]+r['holes']]
        back=[np.asarray(p) for p in d['behind']]
        path=np.array(d['plan']['path'])
        s=scale_for([(src+[path],[119,70] if split else [117,125]),(cut+back,[135,65] if split else [142,135])])
        center=np.array([132.,164.]);center2=np.array([328.,95.] if split else [322.,164.])
        review+=['REVIEW_CUT_INTENT','VERIFY_BACKGROUND_AND_CONVENTIONS']
    else:
        room=370-sum(widths)
        center=np.array([33+room/2,164.])
        s=scale_for([(src,[room-8,178])])
        review+=['SOURCE_VIEW_CROP' if 'crop' in d else 'AXONOMETRIC_REFERENCE']
        if not rows:review+=['NO_APPROVED_BOM']
    offset=center-(sum(fit(src))/2)/s
    views=[[q/s+offset for q in src]]
    if part:
        shift=center2-(sum(fit(cut+back))/2)/s
        views.append([q/s+shift for q in cut+back])
        if split:
            delta=np.array([326.,198.+dy])-(sum(fit(src+[path]))/2)/s
            views.append([q/s+delta for q in src])
            path=path/s+delta
        else:path=path/s+offset
    entities=[];blocked=[sh.box(245,5,415,47),sh.box(26,252,413,291),sh.box(27,6,244,45)]
    letters=[]
    if rows:blocked.append(sh.box(410-sum(widths),246-9*len(rows),410,246))
    plan=dict(table=[s*(410-sum(widths)),246*s],rows=rows,widths=widths,frames=[],scale=s)
    def model(p):return (np.array(p)*s).tolist()
    def text(key,x,y,t):entities.append(dict(id=key,type='text',p=model([x,y]),value=literal(t)))
    def line(key,p,q,layer='fine'):entities.append(dict(id=key,type='line',p=model(p),q=model(q),layer=layer))
    def arrow(key,a,b):
        v=b-a;v=v/np.linalg.norm(v);n=np.array([-v[1],v[0]])
        for sign in (-1,1):line(key+str(sign),a,a+v*3.5+sign*.55*n,'fine')
    cn=dict(kind='part' if part else ('assembly' if rows else 'study'),name=literal(spec['name']),drawing_number=literal(spec['number']),
            revision=literal(spec.get('revision','?')),sheets=spec.get('pages',1),sheet_index=spec.get('page',1),frame=dict(origin=[0,0],orientation='landscape'))
    if rows:
        cn['bom']=[dict(item=r['item'],part=r['part'] or '[UNRESOLVED]',qty=r['qty']) for r in spec['bom']]
        cn['balloons']=list(spec.get('balloons',{}))
    if part:
        cn['sections']=[dict(id='X-X',kind=d['kind'],parent='main',direction='arrows',path=path.tolist(),show_transition=False,method='rotate')]
        text('name1',99,252,'DIMENSION VIEW' if split else 'CUTTING PLANE')
        if split:text('name3',292,252,'CUTTING PLANE')
        text('name2',297,134 if split else 252,'X-X  /  '+d['kind'].upper())
        if split:blocked.append(sh.box(292,131,370,141))
        # Only the annotation may extend into empty space. Preserve the source route above.
        path=path.copy()
        footprint=sh.MultiLineString(views[2] if split else views[0]).convex_hull
        for j,idx,near in [(0,0,1),(1,-1,-2)]:
            start=path[idx].copy()
            v=(start-path[near])/np.linalg.norm(start-path[near])
            n=(2*j-1)*np.array([-v[1],v[0]])
            if footprint.covers(sh.Point(start)):continue
            for extension in range(0,25,2):
                point=start+extension*v;label=point-14*n
                if sh.LineString([start,point]).intersects(footprint):break
                if not sh.box(31,52,409,248).covers(sh.Point(label).buffer(4)):continue
                if footprint.distance(sh.LineString([point,point-8*n]))<1:continue
                if footprint.distance(sh.Point(label))<4:continue
                path[idx]=point;break
            else:raise ValueError('REVIEW: no room for cutting arrow')
        for i,(a,b) in enumerate(zip(path,path[1:])):
            line('cut'+str(i),a,b,'cut')
            v=(b-a)/np.linalg.norm(b-a);n=np.array([-v[1],v[0]])
            for j,tip in enumerate([a,b]):
                line('tick%d.%d'%(i,j),tip,tip+(1-2*j)*v*min(3,np.linalg.norm(b-a)*.45),'outline')
            for j,idx in [(0,0),(1,len(path)-2)]:
                if i!=idx:continue
                tip=[a,b][j];tail=tip-n*8
                line('direction'+str(j),tip,tail,'outline');arrow('cutarrow'+str(j),tip,tail)
                letter=tail-n*6-[1.2,1.7]
                if split and force and dy<0:letter+=(2*j-1)*5*v
                text('letter'+str(j),*letter,'X')
                letters.append(sh.box(*letter,*(letter+[4,5])))
                blocked.append(letters[-1])
                blocked.append(sh.LineString([tip,tail]))
        blocked.append(sh.LineString(path))
    elif 'crop' in d:text('detail',34,252,'SOURCE VIEW  /  '+literal(spec['view_name']))
    else:text('detail',34,252,'ASSEMBLY   /   REFERENCE VIEW')
    text('header',34,279,'CN-M   /   '+('SECTION STUDY' if part else 'ASSEMBLY STUDY')+'      '+spec['number'])
    text('basis',34,268,literal(spec.get('note','REVIEW ONLY  /  CONFIRM DESIGN INTENT BEFORE RELEASE')))
    text('review',34,28,'REVIEW   /   NOT FOR MANUFACTURE')
    text('legend',34,16,literal(spec.get('legend','VERIFY SOURCE DIMENSIONS AND REVISION')))
    # One overall dimension per axis on the true orthographic view. Never dimension a pictorial view.
    fixed=blocked.copy();measures=[];lanes=[];extensions=[]
    if part:
        cloud=np.vstack(views[0]);lo,hi=fit(views[0])
        for k in (0,1):
            P,Q=[cloud[abs(cloud[:,k]-x)<1.e-5] for x in (lo[k],hi[k])]
            order=lambda arr:arr[np.argmin(arr[:,1-k])]
            a,b=order(P),order(Q)
            span=hi[k]-lo[k]
            for move in range(29,58,4):
                t=lo[1-k]-move
                bounds=(lo[0]-6,t-6,hi[0]+6,t+7) if not k else (t-7,lo[1]-6,t+6,hi[1]+6)
                rect=sh.box(*bounds)
                if not sh.box(28,49,408,249).covers(rect) or any(rect.distance(o)<2 for o in blocked):continue
                base=(a+b)/2;base[1-k]=t
                entities.append(dict(id='size'+str(k),type='linear',angle=k*90,p=model(a),q=model(b),base=model(base)))
                blocked.append(rect);measures.append(float(span*s));lanes.append(move)
                for end in (a,b):
                    q=end.copy();q[1-k]=t
                    extensions.append(sh.LineString([end,q]))
                break
            else:raise ValueError('REVIEW: crowded dimension lane')
    if any(e.distance(box)<1 for e in extensions for box in letters):raise ValueError('REVIEW: cutting letter on extension')
    datums=spec.get('datums',{});cn['datums']=list(datums)
    frames=spec.get('gdt',[]);cn['gdt']=frames
    ink=sh.MultiLineString([p for view in views for p in view])
    sh.prepare(ink)
    primary=sh.MultiLineString(views[0]);targets=[];payload={}
    def add(key,point,w,h,obj):
        anchor=np.asarray(point,float)/s+offset
        need(anchor.shape==(2,) and np.isfinite(anchor).all() and primary.distance(sh.Point(anchor))*s<.01,'unattached target '+key)
        targets.append((key,anchor,w,h));payload[key]=obj
    for j,frame in enumerate(frames):
        code,w=encode(frame,datums)
        add('fcf'+str(j),frame['point_mm'],w,9,code)
    for key,p in datums.items():
        need(len(key)==1 and 'A'<=key<='Z','datum letter')
        add('ref'+key,p,9,9,key)
    for key,p in spec.get('balloons',{}).items():add('item'+key,p,13,13,key)
    if frames:review+=['CONFIRM_ZONE_DATUM_TARGET_AND_BASIS']
    placed=arrange(targets,blocked,ink,sh.box(30,51,410,248),extensions)
    if part and placed:
        from lanes14 import refine
        changed,details,residual=refine(views,placed,extensions,split,s,fixed,letters)
        if residual and split and not force:
            for trial in (9,-5,6,-9,12,-2):
                try:return layout(d,spec,file,True,True,trial)
                except ValueError:continue
        if split and force and residual!=0:raise ValueError('REVIEW: no clearer variant')
        if residual and not split and not force:raise ValueError('REVIEW: leader/extension intersection')
        if changed:
            lanes=details
            for entry in entities:
                if entry['type']=='linear':entry.update(changed[int(entry['id'][-1])])
                if entry['id']=='name1' and details[0][0]==2:entry['value']='CONTROLLED FEATURES'
    marker=[];stats={}
    for key,(box,leader,stat) in placed.items():
        stats[key]=stat
        a,b=np.array(leader.coords);line('lead.'+key,a,b,'fine')
        x,y=box.centroid.coords[0]
        if key.startswith('fcf'):
            plan['frames'].append(dict(text=payload[key],at=model(b),right=bool(a[0]>x)))
            arrow('tip.'+key,a,b)
        else:
            if key.startswith('ref'):
                v=(b-a)/np.linalg.norm(b-a);n=np.array([-v[1],v[0]])
                marker.append((key,a,v,n,x,y))
            else:
                entities.append(dict(id='circle'+key,type='circle',center=model([x,y]),radius=6.5*s,layer='fine'))
                arrow('tip.'+key,a,b)
            text('label'+key,x-1.2*len(payload[key]),y-1.7,payload[key])
    p=read(Path(__file__).resolve().parents[1]/'assets/cn-section.json')['project']
    p.update(cn=cn,weights_mm=[.5,.25],view_scope='single',scale=({.2:'5:1',.4:'5:2',.5:'2:1',2.5:'2:5'}.get(s) or '1:'+str(int(s))),purpose='CN-M geometry and annotation review')
    if not part:p['standards']+=['GB/T 4458.2-2003','GB/T 10609.2-2009','GB/T 4458.3-2013']
    job=dict(project=p,entities=entities)
    pre=render(job,file);doc=ezdxf.readfile(file);m=doc.modelspace()
    def tag(e,key):e.set_xdata('CAD2D',[(1000,key)])
    for j,view in enumerate(views):
        for i,points in enumerate(view):
            tag(m.add_lwpolyline(points*s,dxfattribs={'layer':'outline'}),'view%d.%d'%(j,i))
    if part:
        for i,r in enumerate(d['rings']):
            h=m.add_hatch(color=256,dxfattribs={'layer':'hatch'});tag(h,'material.'+str(i))
            t=2.7*s/np.sqrt(2)
            h.set_pattern_fill('CAD2D',color=256,definition=[(45,(0,0),(-t,t),[])])
            h.dxf.hatch_style=0
            for j,loop in enumerate([r['outer']]+r['holes']):
                h.paths.add_polyline_path(np.array(loop)[:-1]+shift*s,is_closed=True,flags=1 if j==0 else 0)
    for key,a,v,n,x,y in marker:
        tag(m.add_solid([model(q) for q in (a-1.5*n,a+1.5*n,a+v*3)],dxfattribs={'layer':'fine'}),'datum.'+key)
        tag(m.add_lwpolyline(np.array([[x-4.5,y-4.5],[x+4.5,y-4.5],[x+4.5,y+4.5],[x-4.5,y+4.5]])*s,close=True,dxfattribs={'layer':'fine'}),'box.'+key)
    doc.saveas(file)
    return dict(section_origin_mm=model(shift) if part else None,cutting_origin_mm=model(delta) if split else None,
                bom_source=spec.get('bom',[]),split=split,native=plan,dimensions=measures,dimension_by_id={'size'+str(i):v for i,v in enumerate(measures)},layout=stats,dimension_lanes_mm=lanes,project=p,review=review+pre['review'],projection_origin_mm=model(offset))
