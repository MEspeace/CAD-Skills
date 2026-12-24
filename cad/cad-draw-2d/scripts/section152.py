"""Common-coordinate material sections and retained half-space visibility for STEP assemblies."""
import math,re,itertools
from collections import Counter
import numpy as np
import shapely as sh
from draft_sources import wire_cut,projected,require,paths,bounds,compare
from ifc_cut import grouped
from repair_views import uncovered
from draft_sheet import Page,size,scale_for,centre
from detail151 import table

def frames():
    for a,b in itertools.permutations(range(3),2):
        u=np.eye(3)[a];n=np.eye(3)[b]
        yield np.array([u,np.cross(n,u),n])

def proposed(boxes,explicit=None):
    out=[]
    for frame in frames():
        u,v,n=frame;ax=int(np.argmax(abs(v)))
        pairs=np.sort(boxes@v,axis=1)
        lo=pairs.min();hi=pairs.max()
        opt=[(lo+hi)*.5,*np.mean(pairs,axis=1),lo+.427*(hi-lo),lo+.631*(hi-lo)]
        if explicit:
            if explicit['normal']!='XYZ'[ax] or v[ax]<0:continue
            opt=[explicit['mm']]
        for y in sorted(set(round(float(z),6) for z in opt)):
            if np.min(abs(pairs-y))<.0002:continue
            ids=np.flatnonzero((pairs[:,0]<y)&(pairs[:,1]>y))
            if len(ids)<2:continue
            span=np.ptp(boxes.reshape(-1,3)@u)
            depth=np.ptp(boxes.reshape(-1,3)@n)
            central=abs(y-(lo+hi)/2)/(hi-lo)
            score=(len(ids),round(min(span/depth,1.7),3),-central)
            out.append((score,frame,y))
    return sorted(out,key=lambda r:r[0],reverse=True)

def half(body,v,y,limit):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    j=int(np.argmax(abs(v)))
    lo=np.full(3,-limit);hi=-lo
    if v[j]>0:lo[j]=y
    else:hi[j]=-y
    crop=BRepPrimAPI_MakeBox(gp_Pnt(*lo),gp_Pnt(*hi)).Shape()
    op=BRepAlgoAPI_Common(body,crop)
    require(op.IsDone(),'HALF_SPACE_BOOLEAN')
    return op.Shape()

def assign(regions):
    palette=[(45.,2.8),(135.,2.8),(45.,4.),(135.,4.),(30.,3.4),(120.,3.4)]
    styles={}
    # Stable graph colouring. Identical part instances are still distinct bodies.
    neighbors={i:{j for j in regions if i!=j and regions[i].distance(regions[j])<=.005} for i in regions}
    for i in sorted(regions,key=lambda t:(-len(neighbors[t]),t)):
        used={styles[j] for j in neighbors[i] if j in styles}
        choices=[q for q in palette if q not in used]
        require(choices,'HATCH_COLOURING')
        styles[i]=min(choices,key=lambda q:sum(c==q for c in styles.values()))
    return styles,neighbors

def axial_exception(part,v,y):
    """A requested longitudinal exception needs a real cylindrical axis on the plane."""
    import mc_geo as g
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    for f in g.sub(part,g.TopAbs_FACE,g.TopoDS.Face):
        ad=g.BRepAdaptor_Surface(f)
        if ad.GetType()!=GeomAbs_Cylinder or f.Orientation()==TopAbs_REVERSED:continue
        a=ad.Cylinder().Axis()
        axis=np.array(a.Direction().Coord());origin=np.array(a.Location().Coord())
        if abs(axis@v)<1e-7 and abs(origin@v-y)<.001:
            return dict(direction=axis,origin=origin,radius_mm=ad.Cylinder().Radius())
    raise ValueError('NO_LONGITUDINAL_AXIS')

def section_try(solids,boxes,defs,frame,y,requested=()):
    import mc_geo as g
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mc_intersection import section
    u,v,n=frame
    compound=TopoDS_Compound();builder=BRep_Builder();builder.MakeCompound(compound)
    regions={};raw=[];log=[];limit=float(np.max(abs(boxes))*3+5)
    for i,(part,box,info) in enumerate(zip(solids,boxes,defs,strict=True),1):
        a,b=sorted(box@v)
        record=dict(item=i,definition=info['code'])
        log.append(record)
        if b<y:record['role']='removed';continue
        if a>y:
            builder.Add(compound,part);record['role']='behind';continue
        # The explicit override is supplied outside the STEP, never inferred from a name alone.
        if i in requested:
            record['axis']=axial_exception(part,v,y)
            builder.Add(compound,part);record['role']='whole by request';continue
        retained=half(part,v,y,limit)
        require(BRepCheck_Analyzer(retained).IsValid(),'INVALID_CLIP')
        if list(g.sub(retained,g.TopAbs_SOLID,g.TopoDS.Solid)):builder.Add(compound,retained)
        try:rings,proof=wire_cut(part,frame,y)
        except ValueError as exc:
            try:section(part,v,y,u,n)
            except ValueError as why:
                if 'does not intersect' in str(why):record['role']='clear of material';continue
            raise exc
        poly=sh.union_all([sh.Polygon(q['outer'],q['holes']) for q in rings])
        require(poly.is_valid and not poly.is_empty,'BAD_MATERIAL')
        for j,h in regions.items():
            require(poly.intersection(h).area<1e-6,'CUT_INTERFERENCE '+str((i,j)))
        regions[i]=poly
        record.update(role='cut',proof=proof)
        for q in rings:raw.append(dict(**q,item=i))
    require(sorted(requested)==[r['item'] for r in log if r['role']=='whole by request'],'EXCEPTION_NOT_IN_PLANE')
    require(len(regions)>=2,'NEED_TWO_CUT_BODIES')
    styles,adj=assign(regions)
    for r in raw:r['hatch']=styles[r['item']]
    for q in log:
        if q['item'] in regions:
            q.update(neighbors=sorted(adj[q['item']]),hatch=styles[q['item']])
    cut=sh.union_all([p.boundary for p in regions.values()],grid_size=.000001)
    visible=projected(compound,-v,u,'CUT BACKGROUND',False)
    face=grouped(visible['paths'])
    # No hidden region is silently ground away. All visible fragments outside
    # retained material must either match a cut edge or be separately retained.
    mats=sh.union_all(list(regions.values()))
    if requested:
        require(not uncovered(cut,face,.01),'WHOLE_BODY_OCCLUDES_CUT')
    back=face.difference(mats.buffer(.002))
    merged=sh.union_all([cut,back],grid_size=.000001)
    require(not uncovered(cut,merged,.01),'LOST_CUT_EDGE')
    require(not uncovered(face,merged,.01),'LOST_BACKGROUND')
    require(not uncovered(merged,sh.union_all([cut,face]),.01),'EXTRA_BACKGROUND')
    area=float(sum(t.area for t in regions.values()))
    proof=dict(body_count=len(regions),area_mm2=area,cut_mm=cut.length,behind_mm=back.length,
          angle_pairs=sum(len(s) for s in adj.values())//2,retained=visible['proof'],objects=log,
          frame=frame,location_mm=float(y),whole=list(requested))
    return dict(name='ASSEMBLY C-C',paths=paths(merged),rings=raw,proof=proof)

def section_set(file,records,explicit=None,whole=()):
    from derive14 import load,g
    body,solids=load(file)
    boxes=np.array([np.reshape(g.bbox(p),(2,3)) for p in solids])
    require(all(type(i)==int and 1<=i<=len(solids) for i in whole),'NO_SUCH_BODY')
    require(not whole or explicit is not None,'WHOLE_REQUIRES_EXPLICIT_PLANE')
    attempts=[];selected=None
    for _,frame,y in proposed(boxes,explicit)[:18]:
        try:
            section=section_try(solids,boxes,records['occurrences'],frame,y,whole)
            plan=projected(body,frame[2],frame[0],'CUT LOCATION')
            selected=(plan,section);break
        except Exception as err:
            attempts.append(dict(axis=frame[1].tolist(),offset=y,error=str(err)[:120]))
    require(selected,'NO_VERIFIED_ASSEMBLY_SECTION '+str(attempts[:2]))
    selected[1]['proof']['rejected']=attempts
    return selected

def check_section(info):
    by={t['item']:t for t in info['objects'] if t['role']=='cut'}
    require(len(by)==info['body_count']>=2,'CUT_COUNT')
    actual=0.
    for i,t in by.items():
        actual+=t['proof']['drawn_mm2']
        require(abs(t['proof']['drawn_mm2']-t['proof']['section_mm2'])<=max(.01,t['proof']['section_mm2']*.0004),'SECTION_AREA')
        for j in t['neighbors']:
            require(j in by and i in by[j]['neighbors'] and t['hatch']!=by[j]['hatch'],'HATCH_CONFLICT')
    require(abs(actual-info['area_mm2'])<.001,'TOTAL_AREA')
    return True

def section_sheet(title,key,meta,pair,page):
    plan,section=pair
    info=section['proof'];check_section(info)
    size1,size2=size(plan),size(section)
    s=scale_for(max(.5,max(size1/[207,71]),max(size2/[207,71])),key)
    p=Page(key,title,s,meta,'ASSEMBLY CUT',page)
    p.line(300,36,300,269);p.line(25,151,300,151)
    p.text(32,258,'CUT LOCATION     /     C-C')
    p.text(32,139,'SECTION C-C    /    RETAINED EDGES')
    q=p.locate(plan,[164,205])
    c=p.locate(section,[164,93])
    p.dimension(q,0,-9);p.dimension(c,1,-9)
    level=(q['origin'][1]+info['location_mm'])/s
    low,high=q['bounds'][:,0]/s
    for x,sign in [(low,-1),(high,1)]:
        xx=x+sign*9
        p.line(x,level,xx,level);p.line(xx,level,xx,level-6)
        p.line(xx,level,xx-.9,level-2);p.line(xx,level,xx+.9,level-2)
        p.text(xx-1.4,level+2.1,'C')
    p.line(low,level,high,level,'center')
    p.text(306,258,'BODY SECTION AREAS')
    scale=p.factor**2;items=[]
    for t in info['objects']:
        if t['role']!='cut':continue
        val=t['proof']['section_mm2']/scale
        items.append([str(t['item']),t['definition'],str(int(t['hatch'][0])),str(round(val,5))])
    from detail151 import table
    table(p,'CUT AREAS   /   '+p.unit.upper()+'2',['ID','REF','DEG','AREA'],items,[16,23,23,42],305,249)
    y=min(153,249-(11 if s<1 else 9)*(len(items)+2)-12)
    axis='XYZ'[int(np.argmax(abs(info['frame'][1])))]
    z=info['location_mm']*sum(info['frame'][1])
    for i,t in enumerate(['PLANE   '+axis+' = '+p.number(z),
       'CUT BODIES   '+str(len(items)),'ADJACENCIES   '+str(info['angle_pairs']),
       'WHOLE OVERRIDES   '+str(len(info['whole'])),'PHYSICAL CUT   /   REVIEW']):
        p.text(306,y-i*10,t,2.6)
    p.items=info['objects']
    return p
