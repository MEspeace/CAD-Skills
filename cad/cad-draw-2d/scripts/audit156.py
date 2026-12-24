"""Read only the STEP, actual DXF, plotted evidence and externally requested convention.
The semantic checks do not read source.json, proof.json, draft.dxf or the drawing generator."""
from pathlib import Path
import math,hashlib,re,json
from functools import lru_cache
from collections import defaultdict,Counter
import numpy as np, shapely as sh,ezdxf
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
import oracle156
from intent_marks import dims

def must(ok,msg):
    if not ok:raise ValueError('AUDIT156_'+msg)

def extent(shape):
    b=Bnd_Box();BRepBndLib.AddOptimal_s(shape,b,False,False)
    return np.array([b.CornerMin().Coord(),b.CornerMax().Coord()])

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))

@lru_cache(maxsize=16)
def inspect(file,sha,frame):
    model=oracle156._solid(file)
    u,v,n=np.array(frame).reshape(3,3)
    box=extent(model)
    arcs=defaultdict(float)
    # Merge full cylindrical faces across the STEP seam, not their hole-table entries.
    for item in oracle156._shapes(model,TopAbs_FACE):
        f=TopoDS.Face(item)
        surface=BRepAdaptor_Surface(f)
        if surface.GetType()!=GeomAbs_Cylinder:continue
        axis=surface.Cylinder().Axis()
        if np.linalg.norm(np.cross(axis.Direction().Coord(),n))>.00004:continue
        origin=axis.Location().Coord()
        lo,hi=sorted(extent(f)@n)
        if hi-lo<=.0001:continue
        tag='ID' if f.Orientation()==TopAbs_REVERSED else 'OD'
        row=(tag,*[round(float(t),5) for t in (u@origin,v@origin,surface.Cylinder().Radius()*2,lo,hi)])
        arcs[row]+=surface.LastUParameter()-surface.FirstUParameter()
    items=[k for k in sorted(arcs) if abs(arcs[k]-2*math.pi)<.0001]
    return box,items

def xyz(code):
    return np.eye(3)['XYZ'.index(code[1])]*(1 if code[0]=='+' else -1)
def on(doc,e):
    layer=doc.layers.get(e.dxf.layer)
    return not (e.dxf.invisible or layer.is_off() or layer.is_frozen() or not layer.dxf.plot or layer.dxf.name.upper()=='DEFPOINTS')
def poly(e):
    if e.dxftype()=='LINE':return np.array([e.dxf.start,e.dxf.end])[:,:2]
    must(e.dxftype()=='LWPOLYLINE' and not e.closed and not e.has_arc and not e.has_width,'NON_LINEAR')
    return np.array(e.get_points('xy'))

def check_header(doc,key,angle,first=True):
    f=25.4 if key=='US-M' else 1.
    must(doc.units==(1 if f>1 else 4),'UNITS')
    scale=doc.header.get('$LTSCALE')*f
    must(.09<scale<9000,'SCALE')
    text=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    must(any(t.startswith(key+'   /   ') for t in text) and key+'    /    '+('IN' if f>1 else 'MM') in text,'PROFILE')
    if first:
        must(('FIRST ANGLE' if angle=='first' else 'THIRD ANGLE') in text,'PROJECTION_CONFLICT')
    return scale,f,text

def arrows(doc,f,s,front_o,x_bounds):
    # Decode each arrow from its shaft, two converging wings and horizontal cut tick.
    strokes=[poly(e)*f for e in doc.modelspace().query('LINE') if e.dxf.layer=='fine' and on(doc,e)]
    yy=[]
    for side,edge in enumerate(x_bounds):
        sign=1 if side else -1;tx=edge+sign*6*s
        marks=[a for a in strokes if abs(a[0,0]-tx)<.002 and abs(a[1,0]-edge)<.002 and abs(a[0,1]-a[1,1])<.002]
        must(len(marks)==1,'CUT_MARK '+str(side))
        h=marks[0][0,1]
        arms=[a for a in strokes if abs(a[0,0]-tx)<.002 and abs(a[1,1]-h)<.002 and abs(abs(a[1,0]-tx)-.8*s)<.002]
        must(len(arms)==2 and all(abs(a[0,1]-(h-2*s))<.002 for a in arms)
             and abs(arms[0][1,0]+arms[1][1,0]-2*tx)<.002,'ARROW_DIRECTION')
        must(any(np.max(abs(p-[[tx,h-2*s],[tx,h+3*s]]))<.002 for p in strokes),'ARROW_STEM')
        yy.append(h-front_o[1])
    must(abs(yy[0]-yy[1])<.0001,'ARROW_PAIR')
    return float(np.mean(yy))

def mark_checks(doc,f,s,origin,top,right,sect,rows,y):
    axes=[poly(e)*f for e in doc.modelspace().query('LINE') if e.dxf.layer in ('center','short_axis') and on(doc,e)]
    def covers(a,b,kind):
        must(any(np.linalg.norm(p[0]-a)<.001 and np.linalg.norm(p[1]-b)<.001 or
                 np.linalg.norm(p[1]-a)<.001 and np.linalg.norm(p[0]-b)<.001 for p in axes),kind+' '+str(np.round(a,3)))
    radii=defaultdict(float)
    for t,x,b,d,l,r in rows:radii[x,b]=max(radii[x,b],d*.5)
    for (a,b),r in radii.items():
        xy=origin+[a,b]
        for unit in np.eye(2):
            h=unit*(r+2*s)
            covers(xy-h,xy+h,'CENTER_CROSS')
    # The side projections may share axes. Require each active axial interval to be covered.
    for t,x,b,d,l,r in rows:
        for c,side,k in [(top,x,0),(right,b,1)]+([(sect,x,0)] if abs(b-y)<.0001 else []):
            candidates=[p[:,1-k]-c[1-k] for p in axes if max(abs(p[:,k]-(side+c[k])))<.001]
            must(any(min(z)<=-r+.001 and max(z)>=-l-.001 for z in candidates),'AXIAL_CENTERLINE')
    return len(radii)

def number(v,us=False):
    return float(v.replace(',','.'))*(25.4 if us else 1.)
def table(loc):
    rows=[x for x in read(loc/'measured.json') if x['kind']=='TABLE']
    return rows[0]['rows'][2:] if rows else []

@lru_cache(maxsize=18)
def raw_projection(path,sha,axis,right):
    """Independent front-surface triangle clipping. No HLR or saved view recipes."""
    o=oracle156;shape=o._solid(path)
    axis,right=np.asarray(axis),np.asarray(right)
    matrix=np.array([right,np.cross(axis,right),axis]).T
    end=float(max(extent(shape)@axis)+5)
    sag=.025/8
    tri,idx,norm=o._mesh(shape,matrix,sag,end,sh.Polygon())
    candidates,required=o._candidates(tri,idx,norm,end)
    return o._exposed(tri,candidates,required,end,sh.Polygon(),sag)

def orthographic(step,doc,basis,origins,f):
    u,v,n=basis
    for index,(axis,right) in enumerate([(n,u),(v,u),(u,-n)],1):
        layer='V%02d'%index
        strokes=[sh.LineString(poly(e)*f-origins[index-1]) for e in doc.modelspace()
                 if e.dxf.layer==layer and on(doc,e)]
        must(strokes,'MISSING_VIEW '+layer)
        drawn=sh.union_all(strokes)
        edges,seams=raw_projection(str(Path(step).resolve()),digest(step),tuple(axis),tuple(right))
        oracle156._check_cover(edges,drawn,.025,'MISSING_'+layer)
        oracle156._check_cover(drawn,sh.union_all([edges,seams]),.025,'EXTRA_'+layer)

def check_front(source,loc,key,angle,doc=None):
    loc=Path(loc);source=Path(source)
    if doc is None:doc=ezdxf.readfile(loc/'readback.dxf')
    s,f,text=check_header(doc,key,angle)
    code=[re.fullmatch(r'FRONT ([+-][XYZ])\s+RIGHT ([+-][XYZ])',t) for t in text]
    code=[c for c in code if c]
    must(len(code)==1 and 'A-A   /   FULL SECTION' in text,'SECTION_EVIDENCE')
    n,u=map(xyz,code[0].groups());v=np.cross(n,u)
    frame=np.array([u,v,n])
    box,rows=inspect(str(source.resolve()),digest(source),tuple(frame.flat))
    lo=np.min(box@frame.T,axis=0);hi=np.max(box@frame.T,axis=0)
    mid=(lo+hi)/2
    third=angle=='third'
    x,X=(99,237) if third else (237,99)
    y,Y=(97,210) if third else (210,97)
    front=np.array([x,y])*s-mid[:2]
    sec=np.array([X,Y])*s-[mid[0],-mid[2]]
    top=np.array([x,Y])*s-[mid[0],-mid[2]]
    side=np.array([X,y])*s-[-mid[2],mid[1]]
    m=doc.modelspace()
    for e in m:
        if e.dxf.layer.startswith('V') or e.dxftype() in ('DIMENSION','HATCH'):
            must(on(doc,e),'UNPLOTTED')
    cut=arrows(doc,f,s,front,front[0]+np.array([lo[0],hi[0]]))
    fills=[]
    for e in m.query('HATCH'):
        loops=[np.array(a.vertices)[:,:2]*f-sec for a in e.paths]
        must(loops and all(a.is_closed for a in e.paths),'HATCH_OPEN')
        fills.append(sh.Polygon(loops[0],loops[1:]))
    must(fills and all(t.is_valid for t in fills),'HATCH_LOSS')
    union=sh.union_all(fills)
    must(abs(sum(t.area for t in fills)-union.area)<.0001,'DOUBLE_HATCH')
    lines=[sh.LineString(poly(e)*f-sec) for e in m if e.dxf.layer.startswith('V04') and not e.dxf.layer.endswith('HID')]
    must(lines,'EMPTY_SECTION')
    visible=sh.union_all(lines)
    proof=oracle156.check(source,frame,cut,union,visible)
    centres=mark_checks(doc,f,s,front,top,side,sec,rows,cut)
    d=dims(doc,f)
    def linked(k,a,b,tag):
        candidates=[t for t in d if t['axis']==k and abs(t['a'][k]-a)<.001 and abs(t['b'][k]-b)<.001]
        must(len(candidates)==1,'DIMENSION_'+tag)
        return candidates[0]
    for k in (0,1):linked(k,front[k]+lo[k],front[k]+hi[k],'BODY')
    linked(0,side[0]-hi[2],side[0]-lo[2],'DEPTH')
    pitch=0
    for k in (0,1):
        coordinates={(q[1],q[2]) for q in rows if q[0]=='ID'}
        options=[(b[k]-a[k],b[1-k],a,b) for a in coordinates for b in coordinates
                 if b[k]>a[k] and a[1-k]==b[1-k] and (b[k]-a[k])/s>=22-1e-7]
        if options:
            length,_,a,b=max(options);pitch+=1
            t=linked(k,front[k]+a[k],front[k]+b[k],'PITCH')
            must(np.linalg.norm(t['a']-front-a)<.001 and np.linalg.norm(t['b']-front-b)<.001,'PITCH_ORIGIN')
    section_height=union.bounds[3]-union.bounds[1]
    if section_height/s>=7 and abs(section_height-(hi[2]-lo[2]))>.01:
        linked(1,sec[1]+union.bounds[1],sec[1]+union.bounds[3],'SECTION')
    must(len(rows)<=11,'NEED_COORDINATE_CONTINUATION')
    if 0<len(rows)<=11:
        t=table(loc);must(len(t)==len(rows),'INDEX_COUNT')
        for i,(tag,a,b,dia,l,r) in enumerate(rows):
            must(t[i][0]==tag+str(i+1).zfill(2),'INDEX_TAG')
            actual=[number(w,f>1) for w in t[i][1:]]
            must(max(abs(np.array(actual)-[a-lo[0],b-lo[1],dia,r-l]))<(.0013 if f>1 else .00503),'INDEX_VALUES')
    orthographic(source,doc,frame,[front,top,side],f)
    return dict(section=proof,centres=centres,pitches=pitch,extents=[float(x) for x in hi-lo],frame=frame.tolist(),
                rows=rows,lower=lo.tolist(),arrow='down',native_dimensions=len(d),path_count=len(lines))

def check_details(front,locations,key,angle):
    # Allocate each observed quantity to disjoint cylinders from the STEP. A face
    # bounding interval may straddle a 1e-5 mm rounding boundary between readers.
    data={t+str(i).zfill(2):(t,d,a,b) for i,(t,x,y,d,a,b) in enumerate(front['rows'],1)}
    actual=[row for loc in locations for row in table(loc)]
    refs=[row[0] for row in actual]
    must(len(set(refs))==len(refs) and set(refs)<=set(data),'UNKNOWN_OR_DUPLICATE_DETAIL')
    free=set(data)-set(refs);cells=[]
    for ref,qty,*values in actual:
        t,d,a,b=data[ref]
        peers=sorted((max(abs(d-D),abs(a-A),abs(b-B)),k) for k in free for T,D,A,B in [data[k]] if T==t)
        need=int(qty)-1
        must(need>=0 and len(peers)>=need and all(err<=.000021 for err,k in peers[:need]),'DIMENSION_MULTIPLICITY')
        ids=[ref]+[k for err,k in peers[:need]]
        free.difference_update(ids)
        cells.append(((t,d,a,b),ids))
    must(not free,'UNASSIGNED_SIZE '+str(sorted(free)[:3]))
    must(len(locations)==math.ceil(len(cells)/4),'DETAIL_SHEETS')
    seen=0
    for j,loc in enumerate(locations):
        doc=ezdxf.readfile(loc/'readback.dxf')
        s,f,labels=check_header(doc,key,angle,False)
        actual=dims(doc,f,allow_diameter=True)
        m=doc.modelspace()
        must(all(on(doc,e) for e in m.query('DIMENSION')),'DETAIL_VISIBILITY')
        rows=table(loc)
        block=cells[4*j:4*j+4]
        must(len(actual)==2*len(block) and len(rows)==len(block),'DETAIL_COVERAGE')
        for i,((kind,d,a,b),ids) in enumerate(block):
            x,y=[93,231][i%2]*s,[202,89][i//2]*s
            L=b-a
            # A diameter and span require actual, linked extension points in the enlarged projection.
            for k,lo,hi in [(0,[x-d/2,y+L/2],[x+d/2,y+L/2]),(1,[x+d/2,y-L/2],[x+d/2,y+L/2])]:
                match=[v for v in actual if v['axis']==k and v['diameter']==(k==0) and
                       np.linalg.norm(v['a']-lo)<.001 and np.linalg.norm(v['b']-hi)<.001]
                must(len(match)==1,'SIZE_OR_DATUM '+ids[0])
            rect=[poly(e)*f for e in m if e.dxf.layer=='V'+str(i+1).zfill(2)]
            must(len(rect)==1 and sh.LineString(rect[0]).hausdorff_distance(sh.box(x-d/2,y-L/2,x+d/2,y+L/2).boundary)<.0002,'DETAIL_SHAPE')
            axes=[poly(e)*f for e in m.query('LINE') if e.dxf.layer in ('center','short_axis') and on(doc,e)]
            must(any(max(abs(p[:,0]-x))<.001 and min(p[:,1])<y-L/2 and max(p[:,1])>y+L/2 for p in axes),'DETAIL_AXIS')
            ref,qty,dia,span,start=rows[i]
            must(ref==ids[0] and int(qty)==len(ids),'STACK_QTY')
            must(max(abs(np.array([number(z,f>1) for z in (dia,span,start)])-[d,L,a-front['lower'][2]]))<(.00131 if f>1 else .00503),'STACK_SIZE')
            seen+=1
    return dict(groups=seen,dimensions=2*seen)
def review(source,folder,key,angle):
    """Audit actual readbacks. The page list is located from persisted document titles."""
    from draft_check import check_page
    base=Path(folder);source=Path(source)
    info=check_front(source,base/'1/native',key,angle)
    folders=sorted([f for f in base.iterdir() if f.name.isdecimal() and f.is_dir()],key=lambda p:int(p.name))
    must([int(f.name) for f in folders]==list(range(1,len(folders)+1)),'PAGE_ORDER')
    detail=[];samples=0;native=0;files=[]
    for root in folders:
        loc=root/'native'
        act=ezdxf.readfile(loc/'readback.dxf')
        names={e.dxf.text for e in act.modelspace().query('TEXT') if on(act,e)}
        if 'AXIAL DETAILS' in names:detail.append(loc)
        must('SOURCE   '+digest(source)[:12].upper() in ' '.join(sorted(names)),'PRINTED_SOURCE')
        # This second, separate transport test compares DWG/DXF/PDF to production intent only.
        summary=read(root/'checks.json')
        must(summary['dwg_hash']==digest(loc/'sheet.dwg') and summary['pdf_hash']==digest(loc/'sheet.pdf'),'ARTIFACT_CHANGED')
        p=read(root/'proof.json')
        must(p['source']==digest(source) and p['profile']==key and p['native']==read(loc/'plan.json'),'PAGE_IDENTITY')
        result=check_page(loc,p,True);samples+=result['plot']['visible_samples'];native+=result['dimensions']
        files.append(dict(page=int(root.name),dwg_sha256=summary['dwg_hash'],pdf_sha256=summary['pdf_hash'],readback_sha256=digest(loc/'readback.dxf')))
    info['details']=check_details(info,detail,key,angle)
    info.update(pages=len(folders),all_dimensions=native,print_samples=samples,files=files,approved=False)
    return info
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step',type=Path);parser.add_argument('folder',type=Path)
    parser.add_argument('--profile',required=True);parser.add_argument('--projection',required=True,choices=('first','third'))
    args=parser.parse_args()
    print(json.dumps(review(args.step,args.folder,args.profile,args.projection),indent=1,allow_nan=False))
