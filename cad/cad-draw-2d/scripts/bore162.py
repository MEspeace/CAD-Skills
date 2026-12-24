"""One native location per nominal station of an internal bore or slot end.
All drawing input is read-only. The optional 1.6.1 overview owns its existing chains."""
import argparse
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely as sh
from draft_sheet import Page,scale_for
from draft_sources import require
from draft154 import save
from native14 import read,digest
from reading157 import validated_master
from model157 import frame_of
from detail151 import table
from detail158 import export
from station160 import series
from coverage163 import legacy_guard

XYZ='XYZ'
LABELS=('FRONT','TOP','RIGHT')


def planes(m):
    u,v,n=frame_of(m['notes'][0]['axes'])
    return [(u,v,n),(u,-n,v),(-n,v,u)]


def direction(v):
    return ('+' if sum(v)>0 else '-')+XYZ[int(np.argmax(abs(v)))]


def station_key(axis,vector,point):
    """Keys use absolute STEP positions, not distances rounded for display."""
    j=int(np.argmax(np.abs(vector)))
    return (axis,XYZ[j],round(float(point[j]),7))


def inherited(m,data):
    if data is None:return set()
    u,v,n=planes(m)[0];keys=set()
    for axis,row in zip((u,v),data['chains'],strict=True):
        for w in row['witnesses'][1:-1]:
            keys.add(station_key(direction(n)[1],axis,w[0]*u+w[1]*v))
    return keys


def groups(m,info):
    # Never conflate two body axes or infer a functional equal-pitch requirement.
    batch={};counter=0
    for axis,items in series(info):
        j=XYZ.index(axis)
        ix=next(i for i,f in enumerate(planes(m)) if abs(f[2][j])>.99)
        for pos,rows in items:
            rows=[r for r in rows if r[1] in ('I','SA','SB')]
            if not rows:continue
            key=(axis,pos)
            require(key not in batch,'SPLIT_CENTRE')
            counter+=1;require(counter<100,'MORE_THAN_99_CENTRES')
            xyz=np.array(info['origin_mm'],float)
            # Keep full precision after grouping, even near inch rounding boundaries.
            f=next(t for t in info['features'] if t['id']==rows[0][0].split('-')[0])
            if f['kind']=='chain':xyz[np.arange(3)!=j]+=f['uv']
            else:xyz[np.arange(3)!=j]=f['centres'][int(rows[0][1]=='SB')]
            batch[key]=dict(tag=str(counter).zfill(2),axis=axis,view=ix,xyz=xyz.tolist(),rows=rows)
    require(batch,'NO_SUPPORTED_INTERNAL_FEATURE')
    return list(batch.values())


def split(items,limit=4):
    block=[]
    for row in items:
        require(len(row['rows'])<=10,'STACK_TOO_LONG')
        if block and (row['axis']!=block[0]['axis'] or len(block)>=limit or
                 sum(len(q['rows']) for q in block)+len(row['rows'])>10):
            yield block;block=[]
        block.append(row)
    if block:yield block


def dimension(p,q,pt,k,side,lane):
    # Select a true outside witness. If a short arrow pair would collide,
    # dimension from the other extreme and record which edge was used.
    box=np.array(q['exact_box'])+q['origin']
    near=0
    if abs(pt[k]-box[0,k])/p.s<21:near=1
    a=box[near,k]
    if abs(pt[k]-a)/p.s<11 and abs(pt[k]-box[1-near,k])>abs(pt[k]-a):
        near=1-near;a=box[near,k]
    span=abs(a-pt[k])
    require(span/p.s>=1.8,'SPAN_REQUIRES_LARGER_VIEW')
    pts=np.vstack(q['paths'])+q['origin']
    ext=pts[abs(pts[:,k]-a)<.001]
    require(len(ext)>0,'EXTENT_WITNESS')
    witness=ext[np.argmax(side*ext[:,1-k])].copy();witness[k]=a
    base=(witness+pt)/2
    base[1-k]=box[int(side>0),1-k]+side*(13+lane*11)*p.s
    p.add('linear',p=witness.tolist(),q=pt.tolist(),angle=k*90,base=base.tolist())
    p.expected_dims.append(dict(points=[witness,pt],view='V01',axis=k,base=base,mm=span,role='centre'))
    return dict(side=side,extreme=near,lane=lane,axis=k,mm=span)


def mark(p,q,items,points):
    """Keep labels outside every path, extension, other centre and leader."""
    ink=[sh.LineString((np.array(x)+q['origin'])/p.s) for x in q['paths']+q['hidden']]
    tree=sh.STRtree(ink);occupied=[];marks=[]
    for d in p.expected_dims:
        k=d['axis'];a,b=np.array(d['points'])/p.s;mid=d['base']/p.s
        x=a.copy();y=b.copy();x[1-k]=y[1-k]=mid[1-k]
        occupied.extend([sh.LineString([a,x]).buffer(.45),sh.LineString([b,y]).buffer(.45),
                        sh.LineString([x,y]).buffer(5)])
    pts=np.array(points)/p.s
    for i,(item,pt) in enumerate(zip(items,pts)):
        choices=[]
        for radius in (12,17,23,30,40,54,75):
            for t in range(24):
                a=(t+.5)*np.pi/12;v=np.array([np.cos(a),np.sin(a)])
                mid=pt+radius*v
                if not (36<mid[0]<254 and 53<mid[1]<242):continue
                box=sh.box(*(mid-[5.2,3.8]),*(mid+[5.2,3.8]))
                if len(tree.query(box,predicate='intersects')) or any(box.intersects(x) for x in occupied):continue
                end=mid-v*min(5.6/abs(v[0]),3.9/abs(v[1]))
                line=sh.LineString([pt,end])
                if any(line.distance(sh.Point(a))<2.3 for j,a in enumerate(pts) if j!=i):continue
                if any(line.intersects(g) for g in marks):continue
                cost=radius+2*len(tree.query(line,predicate='intersects'))+3*sum(line.intersects(o) for o in occupied)
                choices.append((cost,mid,end,line,box))
            if choices and min(x[0] for x in choices)<=radius+4:break
        require(choices,'NO_INDEX_CLEARANCE')
        _,mid,end,line,box=min(choices,key=lambda q:q[0]);marks.extend([line.buffer(.5),box]);occupied.extend(marks[-2:])
        p.line(*pt,*end,'fine');p.text(*(mid-[2.8,1.5]),item['tag'],3.3)
        for vec in np.eye(2)*1.8:p.line(*(pt-vec),*(pt+vec),'center')


def lanes(p,q,points,k,queue):
    """A longer span can start on the opposite edge and cross the inner label.
    Search both sides and lane orders before accepting a dimension stack."""
    from itertools import permutations
    used={-1:0,1:0};original=[]
    for _,idx,side in sorted(queue):
        if used[side]>=2:side=-side
        original.append((idx,side,used[side]));used[side]+=1
    box=np.array(q['exact_box'])+q['origin']
    def blocked(order):
        for i,side,lane in order:
            if lane!=0:continue
            def ends(j):
                x=points[j][k]
                b=box[0,k]
                if abs(x-b)<21*p.s and (abs(x-box[1,k])>=11*p.s or abs(x-box[1,k])>abs(x-b)):
                    b=box[1,k]
                return np.array([x,b])/p.s
            span=ends(i)
            half=1.4*len(p.number(np.ptp(span)*p.s))+1.0
            for j,t,outer in order:
                if t==side and outer and min(abs(ends(j)-span.mean()))<half:return True
        return False
    if not blocked(original):return original
    result=[]
    for slots in permutations([(-1,0),(1,0),(-1,1),(1,1)],len(original)):
        if any(lane and (side,0) not in slots for side,lane in slots):continue
        order=[(r[0],side,lane) for r,(side,lane) in zip(original,slots)]
        if blocked(order):continue
        cost=sum((x[1]!=y[1])*10+abs(x[2]-y[2]) for x,y in zip(original,order))
        result.append((cost,order))
    require(result,'DIMENSION_STACK_BLOCKED')
    return min(result,key=lambda q:q[0])[1]


def sheet(m,info,items,owners,title,number):
    ix=items[0]['view'];axis=items[0]['axis'];a,b,_=planes(m)[ix]
    src=m['views'][ix];W,H=np.ptp(src['exact_box'],0)
    sc=scale_for(max(W/162,H/126,.1),m['profile'])
    p=Page(m['profile'],title,sc,info,'HOLE LOCATIONS',number)
    p.job['purpose']='Mechanical A3 review'
    for e in p.entities:
        if e.get('value')=='REV   1.5.4':e['value']='REV   1.6.2'
    p.notes=['REV   1.6.2' if a=='REV   1.5.4' else a for a in p.notes]
    p.line(264,36,264,269,'outline')
    p.text(32,256,LABELS[ix]+'   /   RIGHT '+direction(a)+'   UP '+direction(b),3.5)
    p.text(173,256,'BORE AXIS   '+axis,3.5)
    p.text(271,256,'AXIAL LIMITS   /   '+axis+' MIN   /   '+p.unit.upper(),3.4)
    q=p.locate(src,[144,151]);M=np.array([a,b])
    points=[M@r['xyz']+q['origin'] for r in items]
    for r in items:r['loc']=[]
    for k,vec in enumerate((a,b)):
        new={}
        for i,t in enumerate(items):
            key=station_key(axis,vec,t['xyz'])
            if key not in owners:new.setdefault(key,[]).append(i)
            owners.setdefault(key,number)
            t['loc'].append(dict(axis=key[1],coordinate=key[2],owner=owners[key]))
        queue=[]
        for key,candidates in new.items():
            idx=candidates[0];pt=points[idx]
            side=1 if pt[1-k]>q['bounds'][:,1-k].mean() else -1
            length=(pt[k]-q['bounds'][0,k])/sc
            if length<21:length=np.ptp(q['bounds'][:,k])/sc-length
            queue.append((length,idx,side))
        for idx,side,lane in lanes(p,q,points,k,queue):
            t=items[idx];t['loc'][k].update(dimension(p,q,points[idx],k,side,lane))
    mark(p,q,items,points)
    rows=[]
    for t in items:
        codes=['B' if x['owner']==0 else str(x['owner']).zfill(2) for x in t['loc']]
        for name,kind,dia,start,end in t['rows']:
            shown=name if kind=='I' else name+kind[-1]
            rows.append([t['tag'],shown,*[p.number(z,5) for z in [dia,start,end]],*codes])
    table(p,'BORE STAGES AND SLOT ENDS',['ID','SEG','D/W',axis+'0',axis+'1','H','V'],rows,
          [12,26,22,23,23,13,13],271,248)
    p.text(272,83,'H / V   LOCATION SHEET',3.1)
    p.text(272,72,'B   BASE DRAWING',3.1)
    p.text(272,61,'D / W   DIAMETER OR WIDTH',3.1)
    p.text(272,50,'WALL LIMITS ONLY',3.1)
    p.text(32,43,'NOMINAL    /    VERIFY SETUP AND DRILL DEPTH',3.1)
    p.routes.append(dict(axis=axis,view=ix,items=items))
    return p


def spaced(m,items):
    """Assign neighbouring slot ends to different sheets if the centre marks would merge."""
    def distance(x,y):
        return np.linalg.norm(np.subtract(x['xyz'],y['xyz']))
    for axis in sorted({t['axis'] for t in items}):
        group=[t for t in items if t['axis']==axis]
        src=m['views'][group[0]['view']]
        w,h=np.ptp(src['exact_box'],0)
        scale=scale_for(max(w/162,h/126,.1),m['profile'])
        if all(distance(x,y)>2.3*scale for i,x in enumerate(group) for y in group[i+1:]):
            yield from split(group);continue
        bins=[]
        for item in group:
            require(len(item['rows'])<=10,'STACK_TOO_LONG')
            choices=[]
            for j,B in enumerate(bins):
                if len(B)>=4 or sum(len(x['rows']) for x in B)+len(item['rows'])>10:continue
                nearest=min(distance(item,x) for x in B)
                if nearest<5*scale:continue
                choices.append((len(B),-nearest,j))
            if choices:bins[min(choices)[-1]].append(item)
            else:bins.append([item])
        yield from bins


def plan(m,reg,title,base=None,*,step=None):
    """Prepare a limited axial schedule only after an independent STEP census."""
    require(step is not None,'COVERAGE163_STEP_REQUIRED')
    from stationcheck160 import basis
    legacy_guard(step,reg)
    basis(step,reg)
    return _layout(m,reg,title,base)


def _layout(m,reg,title,base):
    original=groups(m,reg)
    inherited_keys=inherited(m,base)
    owners={k:0 for k in inherited_keys}
    pages=[];todo=list(spaced(m,original))
    while todo:
        batch=todo.pop(0);trial=owners.copy()
        try:p=sheet(m,reg,batch,trial,title,len(pages)+1)
        except ValueError as exc:
            if str(exc)!='NO_INDEX_CLEARANCE' or len(batch)==1:raise
            middle=len(batch)//2;todo[:0]=[batch[:middle],batch[middle:]];continue
        pages.append(p);owners=trial
    return pages,original


def build(step,master,register,out,dll,base=None):
    from stationcheck160 import basis
    reg=read(register)
    scope=legacy_guard(step,reg)
    m,_=validated_master(master);st=read(master/'status.json')
    require(st['solids']==1 and st['source_sha256']==m['source']==digest(step)==reg['sha256'],'STEP_REVISION')
    basis(step,reg)
    old=None
    if base is not None:
        old=read(base/'layout.json')
        require(old['source']==m['source'] and read(base/'audit.json')['status']=='REVIEW','BASE_NOT_VERIFIED')
    pages,items=_layout(m,reg,st['title'],old)
    out.mkdir(parents=True,exist_ok=False)
    save(out/'plan.json',dict(source=m['source'],pages=len(pages),stations=items,approved=False))
    save(out/'face-scope.json',scope)
    for i,p in enumerate(pages,1):
        export(p,out/str(i),dll)
        print(st['title'],i,len(pages),'EXPORTED',flush=True)


def run(step,master,register,out,dll,base=None):
    require(not out.exists(),'FRESH_OUTPUT')
    try:
        build(step,master,register,out,dll,base)
        from borecheck162 import check
        result=check(step,master,register,out,base)
        save(out/'audit.json',result);return result
    except Exception as exc:
        if out.is_dir():save(out/'audit.json',dict(status='HOLD',reason=str(exc)[:240],approved=False))
        raise


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for f in ('step','master','register','out'):a.add_argument(f,type=Path)
    a.add_argument('--dll',type=Path);a.add_argument('--base',type=Path)
    a.add_argument('--verify',action='store_true',help='Re-read an existing set, without modifying drawings')
    args=a.parse_args()
    if args.verify:
        from borecheck162 import check
        import json
        result=check(args.step,args.master,args.register,args.out,args.base)
        require(read(args.out/'audit.json')==json.loads(json.dumps(result)),'SAVED_REPORT_CHANGED')
    else:
        if not args.dll:a.error('drawing requires --dll')
        result=run(args.step,args.master,args.register,args.out,args.dll,args.base)
    print(result['status'])
