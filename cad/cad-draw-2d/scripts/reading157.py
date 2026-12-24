"""Create enlarged, editable A3 reference sheets from an independently verified 1.5.7 result.
Never rewrite a master. Copies native-scale geometry, with separate layout and evidence checks."""
from pathlib import Path
import argparse, subprocess
import ezdxf,numpy as np
from sheet157 import sheet
from draft_sheet import scale_for,ratio
from draft_check import check_page,pair_paths
from audit156 import poly,on
from native14 import backend,digest,read
from draft154 import save
from draft_sources import require

NAMES=['FRONT','TOP','RIGHT','SECTION A-A']
def select_layout(boxes,key,ids):
    w,h=np.array([np.ptp(np.array(boxes[i]),axis=0) for i in ids]).T
    if len(ids)==1:
        s=scale_for(max(w[0]/328,h[0]/178,.1),key)
        # On a dedicated review sheet, small electronic bodies can remain illegible at 10:1.
        if s==.1 and (max(w[0],h[0])/s<49 or min(w[0],h[0])/s<17):
            for candidate in (.05,.02,.01):
                if w[0]/candidate>328 or h[0]/candidate>178:break
                s=candidate
                if max(w[0],h[0])/s>=49 and min(w[0],h[0])/s>=17:break
        return s,[(220,148)],None
    # Allow unequal cells. Keep datum alignment for a stacked front and A-A.
    wide=scale_for(max(w.max()/332,h.sum()/169,h.max()/139,.1),key)
    side=scale_for(max(w.sum()/297,w.max()/250,h.max()/176,.1),key)
    # Intermediate review-only scale for very slender views on EN reading sheets.
    # Never apply it to master sheets or change the model units.
    if key=='EN-M' and min(wide,side)==1.5 and min(w.min(),h.min())/1.5 < 15:
        if max(w.max()/332,h.sum()/169,h.max()/139)<=1.25:wide=1.25
        if max(w.sum()/297,w.max()/250,h.max()/176)<=1.25:side=1.25
    if wide<=side:
        # Share the remaining height; the lower cell includes the section label.
        split=float(np.clip(153+(h[1]-h[0])/(2*wide),86,220))
        return wide,[(220,(269+split)/2+1),(220,(split+36)/2-2)],(25,split,415,split)
    split=float(np.clip(220+(w[0]-w[1])/(2*side),105,335))
    return side,[((25+split)/2+3,148),((split+415)/2+2,148)],(split,36,split,269)

def groups(boxes,key):
    result=[]
    for pair in [(0,3),(1,2)]:
        common,_,_=select_layout(boxes,key,pair)
        tiny=any(max(np.ptp(np.array(boxes[i]),axis=0))/common<60 and
                 select_layout(boxes,key,[i])[0]<=common/2 for i in pair)
        if tiny:result.extend([(i,) for i in pair])
        else:result.append(pair)
    return result

def local_axes(doc,scale,unit,original):
    """Match the two CAD sheet bands. Centre line endpoints include paper extensions."""
    result=[[] for _ in range(4)]
    for entity in doc.modelspace().query('LINE'):
        if entity.dxf.layer not in ('center','short_axis'):continue
        span=poly(entity)*unit
        distances=[np.linalg.norm(np.array(v['bounds']).mean(0)-span.mean(0)) for v in original]
        j=int(np.argmin(distances))
        pts=span-original[j]['origin']
        k=int(np.argmax(abs(pts[1]-pts[0])))
        shift=np.sign(pts[1,k]-pts[0,k])*scale*2
        pts[0,k]+=shift;pts[1,k]-=shift
        result[j].append((k,pts))
    return result

def render(src,folder,ids,index,doc,plan,axes,dll,extra_pages=2):
    original=plan['views'];key=plan['profile'];unit=25.4 if key=='US-M' else 1.
    scale,anchors,split=select_layout([v['bounds'] for v in original],key,ids)
    require(scale<plan['scale']+.00001,'NOT_AN_ENLARGEMENT')
    spec=read(src/'status.json')
    title=spec['title']+'    /    D'+str(index)
    current=spec.get('version') in ('1.5.8-local','1.5.9-local','1.6.0-local','1.7.0-local')
    version=spec.get('version','').split('-')[0]
    number=index+len(spec['pages'])+extra_pages if current else index
    p=sheet(key,title,scale,dict(sha256=plan['source']),'VIEW DETAIL',number)
    if current:
        for entity in p.entities:
            if entity.get('value')=='REV   1.5.7':entity['value']='REV   '+version
        p.notes=['REV   '+version if x=='REV   1.5.7' else x for x in p.notes]
    if split:p.line(*split)
    first=spec['projection']=='first'
    p.text(160,278,('FIRST' if first else 'THIRD')+' ANGLE   /   '+ratio(scale),3.5)
    for ii,(j,anchor) in enumerate(zip(ids,anchors)):
        v=original[j]
        q=p.locate(v,anchor)
        o=q['origin'];bounds=q['bounds']
        cornerX=split[0] if ii and split and split[1]==36 else 25
        cornerY=split[1] if ii and split and split[0]==25 else 269
        p.text(cornerX+8,cornerY-10,'0'+str(j+1)+'   '+NAMES[j],4.2)
        if j==0:
            p.dimension(q,0,-13);p.dimension(q,1,-16)
        if j==2:
            if current and len(ids)==1:
                from layout158 import dimensions
                import shapely as sh
                metrics=dimensions(p,q,v['exact_box'],[sh.LineString(z/scale) for k,z in axes[j]],True)
                p.items.append(dict(dimension_lanes=metrics))
            else:p.dimension(q,0,-12)
        for k,points in axes[j]:
            x=points.copy()
            x[0,k]-=2*scale;x[1,k]+=2*scale
            p.add('line',p=(x[0]+o).tolist(),q=(x[1]+o).tolist(),layer='center')
        if j==0:
            stroke=[e for e in doc.modelspace().query('LWPOLYLINE') if e.dxf.layer=='center']
            require(len(stroke)==1,'ROUTE_UNCLEAR')
            path=poly(stroke[0])*unit-v['origin']+o
            p.add('polyline',points=path.tolist(),closed=False,layer='center')
            for pt,sgn in [(path[0],-1),(path[-1],1)]:
                x,y=pt/scale;t=x+7*sgn
                p.line(t,y,x,y,'outline');p.line(t,y-2.5,t,y+3,'outline')
                for shift in (-.85,.85):p.line(t,y-2.5,t+shift,y-.15,'fine')
                p.text(t-1.3,y+4.3,'A',3.5)
        margin=5
        band=np.array([[cornerX,split[1] if split and split[0]==25 and ii==0 else 36],
                       [split[0] if split and split[1]==36 and ii==0 else 415,cornerY]])
        require(np.min(np.r_[bounds[0]/scale-band[0],band[1]-bounds[1]/scale])>margin,'VIEW_MARGIN')
    # A separate header and explicit view labels avoid implied changes to projection.
    p.text(300,278,'MASTER 01',3.5)
    p.routes.append(dict(master=spec['title'],ids=list(ids)))
    result=p.build(folder)
    save(folder/'proof.json',result)
    saved=read(folder/'proof.json')
    checks=dict(initial=check_page(folder,saved,False))
    backend(folder/'draft.dxf',folder/'native',saved['native'],dll)
    native=folder/'native';checks['native']=check_page(native,saved,True)
    subprocess.run(['pdftoppm','-scale-to','2040','-singlefile','-png',native/'sheet.pdf',native/'sheet'],check=True,capture_output=True,timeout=90)
    checks.update(dwg_hash=digest(native/'sheet.dwg'),pdf_hash=digest(native/'sheet.pdf'),readback_hash=digest(native/'readback.dxf'))
    save(folder/'checks.json',checks)
    from legibility157 import analyze
    review=analyze(folder)
    save(folder/'readability.json',review)
    if version in ('1.5.9','1.6.0','1.7.0') and review['flags']==['ENLARGE']:
        save(folder/'requires_detail.json',dict(views=[ids[i-1] for i in review['tiny_views']],approved=False))
    else:require(not review['flags'],'READING_CHECK '+str(review['flags']))
    return validate(src,folder,ids)

def entity_map(doc,ix,unit):
    pfx='V%02d'%ix
    lines={}
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer==pfx or layer.startswith(pfx+'-'):
            require(on(doc,e),'INVISIBLE_ENTITY')
            lines.setdefault(layer[len(pfx):],[]).append(poly(e)*unit)
    return lines

def validated_master(root):
    status=read(root/'status.json')
    require(status['status']=='NATIVE_REVIEW' and not status['approved'],'MASTER_NOT_VERIFIED')
    entry=root/'1';n=entry/'native';ck=read(entry/'checks.json')
    require(ck['dwg_hash']==digest(n/'sheet.dwg') and ck['readback_hash']==digest(n/'readback.dxf')
            and ck['pdf_hash']==digest(n/'sheet.pdf'),'MASTER_CHANGED')
    require(status['source_sha256']==read(root/'audit.json')['source_sha256'],'MODEL_CHANGED')
    return read(entry/'proof.json'),ezdxf.readfile(n/'readback.dxf')

def validate(src,folder,ids):
    original,doc=validated_master(src)
    n=folder/'native';detail=read(folder/'proof.json');out=ezdxf.readfile(n/'readback.dxf')
    require(out.units==doc.units and detail['unit']==original['unit'] and detail['source']==original['source'],'UNIT_OR_SOURCE')
    unit=25.4 if doc.units==1 else 1.
    proof=read(folder/'checks.json')
    require(proof['dwg_hash']==digest(n/'sheet.dwg') and proof['readback_hash']==digest(n/'readback.dxf')
            and proof['pdf_hash']==digest(n/'sheet.pdf'),'DETAIL_CHANGED')
    require(abs(out.header['$LTSCALE']*unit-detail['scale'])<1e-7,'WRONG_SCALE')
    check=check_page(n,detail,True)
    records=[]
    axis_expected=[]
    # Assign source axes using their own midpoint inside the original view.
    # Match every resulting line, including short axis layers, after layout.
    for e in doc.modelspace().query('LINE'):
        if e.dxf.layer not in ('center','short_axis'):continue
        line=poly(e)*unit
        midpt=line.mean(0)
        def distance(v):
            lo,hi=np.array(v['bounds'])
            return np.linalg.norm(np.maximum(lo-midpt,np.maximum(midpt-hi,0)))
        owner=min(range(4),key=lambda i:distance(original['views'][i]))
        if owner in ids:
            dest=detail['views'][list(ids).index(owner)]
            vec=line[1]-line[0];vec/=np.linalg.norm(vec)
            add=2*(detail['scale']-original['scale'])*vec
            axis_expected.append(line-original['views'][owner]['origin']+dest['origin']+np.array([-add,add]))
    axis_found=[poly(e)*unit for e in out.modelspace().query('LINE') if e.dxf.layer in ('center','short_axis') and on(out,e)]
    pair_paths(axis_expected,axis_found,'CENTER_LINES')
    for ii,j in enumerate(ids):
        old=entity_map(doc,j+1,unit);new=entity_map(out,ii+1,unit)
        require(set(old)==set(new),'VIEW_LAYERS')
        def mid(table):
            pts=np.vstack([a for k,v in table.items() if k!='-HID' for a in v])
            return (pts.min(0)+pts.max(0))/2
        # Registration only permits a translation; reflection, scaling and
        # shifting a subset of the original paths must all fail.
        delta=mid(new)-mid(old)
        for k,rows in old.items():pair_paths([a+delta for a in rows],new[k],'MASTER_PATHS')
        if j==3:
            def loops(d):
                return [np.array(path.vertices)[:,:2]*unit for e in d.modelspace().query('HATCH') for path in e.paths]
            pair_paths([x+delta for x in loops(doc)],loops(out),'MATERIAL')
        if j==0:
            def route(d):return [poly(e)*unit for e in d.modelspace().query('LWPOLYLINE[layer=="center"]')]
            pair_paths([x+delta for x in route(doc)],route(out),'ROUTE')
        dims=np.ptp(np.vstack([x for k,rows in old.items() if k!='-HID' for x in rows]),axis=0)
        records.append(dict(view=NAMES[j],paths=sum(len(x) for x in new.values()),old_mm=(dims/original['scale']).tolist(),
                       new_mm=(dims/detail['scale']).tolist(),gain=original['scale']/detail['scale']))
    return dict(scale=ratio(detail['scale']),views=records,printed_samples=check['plot']['visible_samples'],
                dimensions=check['dimensions'],collision_count=len(check['boxes']['intersections']),master_sha256=digest(src/'1/native/sheet.dwg'))

def run(src,dest,dll,extra_pages=2):
    src=Path(src);dest=Path(dest)
    plan,doc=validated_master(src)
    axes=local_axes(doc,plan['scale'],25.4 if doc.units==1 else 1.,plan['views'])
    dest.mkdir(parents=True,exist_ok=False)
    results=[]
    try:
        pairs=groups([v['bounds'] for v in plan['views']],plan['profile'])
        # The B locator already supplies the complete enlarged top view.
        if read(src/'status.json').get('version')=='1.5.8-local':pairs=[(0,3),(2,)]
        if read(src/'status.json').get('version') in ('1.5.9-local','1.6.0-local','1.7.0-local'):pairs=[(0,3),(1,2)]
        for n,ids in enumerate(pairs,1):
            results.append(render(src,dest/str(n),ids,n,doc,plan,axes,dll,extra_pages))
        pending=any(dest.glob('*/requires_detail.json'))
        save(dest/'layout.json',dict(status='NEEDS_DETAIL' if pending else 'REVIEW',profile=plan['profile'],pages=results,approved=False))
    except Exception as exc:
        save(dest/'layout.json',dict(status='HOLD',reason=str(exc)[:340],approved=False));raise
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case',type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--dll',required=True,type=Path)
    a=p.parse_args();run(a.case,a.out,a.dll)
