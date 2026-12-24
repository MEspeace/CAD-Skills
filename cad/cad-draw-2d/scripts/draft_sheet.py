"""Model-space A3 layouts. Sheet coordinates below are paper millimetres."""
import re,math
import numpy as np
from pathlib import Path
from collections import Counter
import ezdxf,shapely as sh
import cad
from registered import cards
from draft_sources import require,bounds,paths,compare
from ifc_cut import grouped
from repair_views import lines

def project(key,ratio):
    region=key.split('-')[0];mech=key.endswith('-M');us=region=='US'
    proof={'unit':'in' if us else 'mm'}
    data=dict(profile=key,purpose='Source drawing review',template='Draft A3',sheet='A3',unit='mm',output_unit=proof['unit'],scale=ratio,
         standards=list(cards[key]['standards']),weights_mm=[.5,.25],binding='left',margins_mm=[25,5,5,5],
         decimals=4 if us else 2,decimal_mark=',' if region=='DE' else '.',revision='B')
    if mech:
        data.update(view_scope='single',gps_basis='Unspecified / check',gdt_basis='No tolerance inference',country='FR' if region=='EN' else region,precision=str(data['decimals'])+' digits',fit_basis='No fit data',japanese_font='MS Gothic')
        if region=='CN':data['cn']={'kind':'study'}
    else:
        data.update(country='FR' if region=='EN' else region,national_basis='Review pending',datum='Source datum',cut_plane='See plotted view',storey='Source level',elevation_unit='m',layer_map='Managed geometry',zone='study',drawing_level='study',phase='existing',display_unit=data['output_unit'],sheet_id='A-01',japanese_font='MS Gothic',grid='X,Y')
    return data

def scale_for(need,key):
    choices=[.1,.125,.2,.25,1/3,.5,1,1.5,2,2.5,3,4,5,6,8,10,12,15,20,25,30,40,50,60,75,80,100,125,150,175,200,250,300,350,400,500,600,750,1000,1250,1500,2000,2500,3000,5000]
    if key=='US-A':choices=[12,24,32,48,64,96,128,192,256,384,512,768,1024,1536,3072]
    if key=='CN-M':choices=[.1,.2,.25,.5,1,2,2.5,4,5,10,20,25,40,50,100,200]
    return next(s for s in choices if s>=need)

def ratio(s):
    if s<1:return str(round(1/s))+':1'
    if s==1.25:return '4:5'
    if s==1.5:return '2:3'
    if s==2.5:return '2:5'
    return '1:'+str(int(s))

def size(v):
    return np.ptp(bounds(v['paths']),axis=0)

def centre(v):
    return bounds(v['paths']).mean(0)

class Page:
    def __init__(self,key,title,scale,meta,kind,index):
        self.key=key;self.s=scale;self.factor=25.4 if key.startswith('US-') else 1.
        self.unit='in' if self.factor>1 else 'mm'
        self.meta=meta;self.kind=kind;self.entities=[];self.views=[];self.symbols=[];self.routes=[]
        self.expected_dims=[];self.notes=[];self.items=[]
        self.job=project(key,ratio(scale))
        self.native=dict(scale=scale/self.factor,rows=[],widths=[],frames=[],table=[0,0])
        self.box(25,5,415,292,'outline')
        self.line(25,269,415,269,'outline');self.line(25,36,415,36,'outline')
        self.line(25,20,415,20)
        for x in (225,305,366):self.line(x,5,x,36)
        self.text(32,278,title.upper(),4.4)
        self.text(240,278,kind,3.5)
        self.text(367,278,key+'   /   '+str(index).zfill(2),3.5)
        self.text(32,26,'SOURCE   '+meta['sha256'][:12].upper()+'     /     '+self.unit.upper()+'     /     '+ratio(scale))
        self.text(32,10,'REFERENCE ONLY    -    VERIFY PROJECT REQUIREMENTS')
        self.text(231,26,'FORMAT   A3')
        self.text(231,10,'REV   1.5.4')
        self.text(311,26,key+'    /    '+self.unit.upper())
        self.text(311,10,'CHECK EDITION' if cards[key]['hold'] else 'FOR REVIEW')
        self.text(373,26,'SHEET  '+str(index).zfill(2));self.text(373,10,'HOLD')
    def number(self,value,dec=None):
        d=(4 if self.unit=='in' else 2) if dec is None else dec
        text=f'{value/self.factor:.{d}f}'.rstrip('0').rstrip('.') if d else str(round(value/self.factor))
        if text=='-0':text='0'
        return text.replace('.',',') if self.key.startswith('DE-') else text
    def add(self,t,**data):
        self.entities.append(dict(id='g'+str(len(self.entities)),type=t,**data))
    def xy(self,p):return (np.array(p,dtype=float)*self.s).tolist()
    def line(self,x,y,X,Y,l='fine'):
        self.add('line',p=self.xy([x,y]),q=self.xy([X,Y]),layer=l)
    def box(self,x,y,X,Y,l='fine'):
        self.add('polyline',points=[self.xy(p) for p in [(x,y),(X,y),(X,Y),(x,Y)]],closed=True,layer=l)
    def text(self,x,y,t,h=3.1):
        size=3.5 if self.key=='CN-M' else h
        self.add('text',p=self.xy([x,y]),height=float(size*self.s),value=t)
        self.notes.append(t)
    def circle(self,c,r,l='fine'):
        self.add('circle',center=self.xy(c),radius=float(r*self.s),layer=l)
    def locate(self,v,anchor,name=None):
        o=np.array(anchor)*self.s-centre(v)
        idx=len(self.views)
        b=bounds(v['paths'])+o
        layer=f'V{idx+1:02d}'
        self.views.append(dict(name=name or v['name'],layer=layer,origin=o,bounds=b,paths=v['paths'],hidden=v.get('hidden',[]),exact_box=v.get('exact_box'),tags=v.get('tags'),proof=v['proof'],rings=v.get('rings',[])))
        return self.views[-1]
    def dimension(self,q,k,offset=9,second=None):
        # Place outside the convex extents. Use a real extreme vertex nearest the lane.
        points=np.vstack(q['paths'])+q['origin'];b=q['bounds']
        side=int(offset>0)
        a=[]
        for limit in b[:,k]:
            ends=points[np.abs(points[:,k]-limit)<1.e-5]
            a.append(ends[np.argmin(abs(ends[:,1-k]-b[side,1-k]))])
        if q['exact_box'] is not None:
            for i,pt in enumerate(a):pt[k]=q['exact_box'][i][k]+q['origin'][k]
        if second is not None:a[1]=np.array(second)+q['origin']
        measure=abs(a[1][k]-a[0][k])
        width=measure/self.s
        limit=max(12,len(self.number(measure))*2.15+5)
        if second is not None and (width<limit or width>np.ptp(b[:,k])/self.s-5):return False
        require(width>.001,'ZERO_SPAN')
        base=np.mean(a,axis=0)
        base[1-k]=b[side,1-k]+offset*self.s
        self.add('linear',p=a[0].tolist(),q=a[1].tolist(),base=base.tolist(),angle=k*90)
        self.expected_dims.append(dict(view=q['layer'],mm=measure,axis=k,points=np.array(a),
                                       base=base,role='feature' if second is not None else 'overall'))
        return True
    def schedule(self,title,header,rows,widths):
        require(len(rows)<=17 and sum(widths)<=98,'SCHEDULE_NEEDS_CONTINUATION')
        self.native.update(rows=[[title]]+[header]+rows,widths=widths,table=(np.array([312.,251.])*self.s/self.factor).tolist())
    def legend(self,title,rows):
        self.line(306,36,306,269,'outline');self.text(312,259,title)
        bottom=251-(11 if self.s<1 else 9)*len(self.native['rows'])
        need=10*len(rows)+8
        require(bottom>need+36,'NOTES_NEED_CONTINUATION')
        y=min(135,bottom-9)
        if y<need+36:y=need+37
        self.line(312,y,408,y)
        for i,t in enumerate(rows):self.text(312,y-9-i*10,t,2.6)
    def build(self,folder):
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
        job=dict(project=self.job,entities=self.entities)
        pre=cad.render(job,folder/'base.dxf')
        _,records,_,_,_=cad.prepare(job)
        annotations=[q for q in records.values() if q['type'] in ['line','circle','polyline','text']]
        doc=ezdxf.readfile(folder/'base.dxf');m=doc.modelspace()
        f=self.factor
        if 'SHORT-HIDDEN' not in doc.linetypes:
            doc.linetypes.add('SHORT-HIDDEN',pattern=[4.,2.9,-1.1],description='Short hidden edges')
        for q in self.views:
            layer=q['layer'];o=q['origin']
            if q['hidden']:
                h=layer+'-HID'
                doc.layers.add(h,color=7,lineweight=13,linetype='SHORT-HIDDEN')
                for p in q['hidden']:
                    pts=(np.array(p)+o)/f
                    if len(pts)==2:m.add_line(*pts,dxfattribs={'layer':h})
                    else:m.add_lwpolyline(pts,dxfattribs={'layer':h})
            if q['rings']:
                if 'CUT-FILL' not in doc.layers:doc.layers.add('CUT-FILL',color=7,lineweight=13)
                for ring in q['rings']:
                    hatch=m.add_hatch(color=256,dxfattribs={'layer':'CUT-FILL'})
                    angle,pitch=ring.get('hatch',(45.,math.sqrt(2)*2.15))
                    rad=math.radians(angle);space=pitch*self.s/f
                    hatch.set_pattern_fill('CAD2D',color=256,angle=0,scale=1,definition=[(angle,(0.,0.),(-math.sin(rad)*space,math.cos(rad)*space),[])])
                    # Nested fill must honour all interior islands. DXF style 1 can
                    # retain a loop while the AutoCAD PDF still fills the void.
                    if ring['holes']:hatch.dxf.hatch_style=0
                    hatch.paths.add_polyline_path((np.array(ring['outer'])+o)/f,is_closed=True)
                    for hole in ring['holes']:hatch.paths.add_polyline_path((np.array(hole)+o)/f,is_closed=True,flags=0)
            q['layers']=[]
            for i,g in enumerate(q['paths']):
                suffix='-'+re.sub('[^0-9A-Za-z_-]','_',q['tags'][i])[:42] if q['tags'] else ''
                layername=layer+suffix
                if layername not in doc.layers:
                    weight=35 if 'WALL' in suffix or q['rings'] else 18 if suffix else 25
                    doc.layers.add(layername,color=7,lineweight=weight)
                q['layers'].append(layername)
                pts=(np.asarray(g)+o)/f
                if len(pts)==2:m.add_line(*pts,dxfattribs={'layer':layername})
                else:m.add_lwpolyline(pts,dxfattribs={'layer':layername})
        doc.saveas(folder/'draft.dxf')
        return dict(profile=self.key,mode=self.kind,scale=self.s,unit=self.unit,
                    source=self.meta['sha256'],preflight=pre,views=self.views,
                    dimensions=self.expected_dims,text=self.notes,annotations=annotations,native=self.native,
                    linked_items=self.items,notes=self.routes)

def prepared(view):
    v=dict(view)
    v['paths']=[np.asarray(x,float) for x in v['paths']]
    return v

def marks(page,front,holes):
    """Pick long, well separated feature dimensions on two orthogonal lanes."""
    b=front['bounds'];s=page.s
    result=[]
    for k in (0,1):
        eligible=[]
        for row in holes:
            h=np.array(row['uv'])+front['origin']
            if not np.all((h>=b[0])&(h<=b[1])):continue
            margin=min(abs(h[k]-b[:,k]))/s
            if margin>6:eligible.append((margin-abs(h[1-k]-b[0,1-k])/s*.35,row))
        for weight,q in sorted(eligible,key=lambda t:-t[0]):
            if page.dimension(front,k,-8,q['uv']):result.append(q);break
    for x in {tuple(h['uv']) for h in result}:
        a,b=(front['origin']+np.array(x))/s
        page.line(a-1.8,b,a+1.8,b,'center');page.line(a,b-1.8,a,b+1.8,'center')
    return result

def mechanical(key,title,views,meta,third=None):
    front,top,right,cut=views
    sizes=[size(v) for v in views]
    need=max(max(e/[101,62]) for e in sizes)
    scale=max(.5,scale_for(need,key)) if meta.get("components") else scale_for(need,key)
    third=key.startswith(('US-','JP-')) if third is None else third
    page=Page(key,title,scale,meta,'ASSEMBLY' if meta['components'] else 'PROJECTIONS',1)
    x,X=(99,237) if third else (237,99)
    y,Y=(97,210) if third else (210,97)
    page.line(165,36,165,269);page.line(25,152,306,152)
    for i,(v,c) in enumerate(zip(views,[(x,y),(x,Y),(X,y),(X,Y)])):
        q=page.locate(v,c)
        page.text(c[0]-60,c[1]+47,'0'+str(i+1)+'    '+v['name'])
        if i==0:
            page.dimension(q,0,-16);page.dimension(q,1,-16)
            if not meta['components']:marks(page,q,meta['holes'])
        if i==2:page.dimension(q,0,-10)
    page.routes.append(dict(projection='third' if third else 'first',frame=front['frame']))
    if not meta['components']:
        b=page.views[0]['bounds']/scale
        h=(meta['section_y']+page.views[0]['origin'][1])/scale
        for side in [0,1]:
            tail=b[side,0]+(3 if side else -3)
            page.line(tail,h-2,tail,h+2)
            page.line(tail,h,b[side,0],h)
            page.line(tail,h-2,tail-.7,h-.4)
            page.line(tail,h-2,tail+.7,h-.4)
            page.text(tail-1.4,h+3.3,'A',2.5)
        holes=meta['holes'];lo=front.get('exact_box',bounds(front['paths']))[0]
        page.items=[dict(no=i+1,x_mm=float(t['uv'][0]-lo[0]),y_mm=float(t['uv'][1]-lo[1]),
                         d_mm=t['diameter'],span_mm=t['axial_span'],faces=t['faces']) for i,t in enumerate(holes)]
        if len(page.items)>13:
            require(meta.get('extended'),'USE A CONTINUATION FOR BORE DATA')
            rows=[[str(i+1),str(sum(1 for x in page.items if abs(x['d_mm']-dia)<1.e-6)),page.number(dia)]
                  for i,dia in enumerate(sorted(set(t['d_mm'] for t in page.items)))]
            page.schedule('BORE SUMMARY',['ID','COUNT','D'],rows,[19,35,44])
        else:
            rows=[[str(t['no']),*[page.number(t[a]) for a in ('x_mm','y_mm','d_mm','span_mm')]] for t in page.items]
            page.schedule('BORE CANDIDATES',['ID','X','Y','D','L'],rows,[10,22,22,22,22])
        page.legend('CYLINDRICAL FACES',[
           'THIRD ANGLE' if third else 'FIRST ANGLE','XY  /  FRONT MINIMA','L   /   AXIAL SPAN',
           'A-A   /   MATERIAL ONLY',f"{len(holes)} RECORDS  /  CHECK LIST",'FITS NOT SPECIFIED'])
    else:
        parts=meta['components']
        page.items=[dict(item=o['item'],source_index=o['source_index'],quantity=1) for o in parts]
        if len(parts)<=(9 if scale<1 else 14):
            rows=[[str(t['item']),'SOLID '+str(t['source_index']).zfill(2),'1'] for t in page.items]
            page.schedule('BODY INDEX',['ID','STEP BODY','QTY'],rows,[17,59,22])
        else:
            rows=[[str(t['item']),'S-'+str(t['source_index']).zfill(2),'1'] for t in page.items]
            mid=math.ceil(len(rows)/2)
            table=[a+(rows[i+mid] if i+mid<len(rows) else ['','','']) for i,a in enumerate(rows[:mid])]
            page.schedule('BODY INDEX',['ID','BODY','Q']*2,table,[13,24,12]*2)
        page.legend('ASSEMBLY REFERENCE',['THIRD ANGLE' if third else 'FIRST ANGLE',str(len(parts))+' SOURCE SOLIDS',
                         'SEE INDEX SHEETS','BODY IDS ONLY','VERIFY PURCHASE LIST'])
    return page

def explode(key,title,meta):
    # Individual projections have no hidden instances. Every balloon references exactly one source solid.
    items=meta['components'];pages=[]
    for start in range(0,len(items),6):
        batch=items[start:start+6]
        cols=2 if len(batch)<=4 else 3
        rows=math.ceil(len(batch)/cols);width=390/cols;height=233/rows
        scale=scale_for(max(max(size(v)/[width-39,height-47]) for v in batch),key)
        page=Page(key,title,scale,meta,'BODY DETAILS',2+len(pages))
        for j in range(1,cols):page.line(25+j*width,36,25+j*width,269)
        if rows>1:page.line(25,36+height,415,36+height)
        for j,item in enumerate(batch):
            x=25+(j%cols)*width;y=269-(j//cols)*height
            q=page.locate(dict(name='BODY '+str(item['item']),paths=item['paths'],proof=item['proof']),
                           [x+width*.52,y-height*.50])
            page.dimension(q,0,-9);page.dimension(q,1,-9)
            page.text(x+28,y-12,'SOLID '+str(item['source_index']).zfill(2))
            number=str(item['item'])
            page.circle((x+13,y-11),6);page.text(x+13-1.3*len(number),y-12.5,number)
            pts=(np.vstack(q['paths'])+q['origin'])/scale
            dest=pts[np.argmin(np.linalg.norm(pts-[x+13,y-17],axis=1))]
            page.line(x+13,y-17,*dest)
            page.items.append(dict(item=item['item'],source_index=item['source_index'],target=dest,layer=q['layer']))
        pages.append(page)
    return pages

def _detail_views(view,objects,scale):
    # Locate real window, stair, doorway or structural positions in source coordinates.
    full=grouped(view['paths']);ext=bounds(view['paths'])
    order=['STAIR','STRS','DOOR','WINDOW','GLAZ','COLUMN','WALL','CON']
    samples=[]
    for a in objects:
        kind=a['kind'].upper()
        rank=next((j for j,t in enumerate(order) if t in kind),len(order))
        if rank==len(order):continue
        centre=np.mean(a['bounds'],axis=0)
        if not np.all((centre>=ext[0])&(centre<=ext[1])):continue
        samples.append((rank,centre,a))
    target=[]
    max_radius=max(4.*scale,min(np.ptp(ext,axis=0).min()*.19,scale*15))
    for rank,c,rec in sorted(samples,key=lambda v:v[0]):
        radius=min(max_radius,float(np.min(np.minimum(c-ext[0],ext[1]-c)))+scale*4.)
        if radius<3.5*scale or any(np.linalg.norm(c-z[0])<z[1]+radius+scale*5 for z in target):continue
        circle=sh.Point(*c).buffer(radius,quad_segs=384)
        source=full.intersection(circle)
        if source.length<radius*.4:continue
        rendered=[];tags=[]
        for i,g in enumerate(view['paths']):
            for line in lines(sh.LineString(g).intersection(circle)):
                rendered.append(np.asarray(line.coords))
                if view.get('tags'):tags.append(view['tags'][i])
        proof=compare(source,grouped(rendered),.05,'INDEXED_DETAIL')
        target.append((c,radius,rec,dict(name='DETAIL D'+str(1+len(target)),paths=rendered,tags=tags or None,proof=proof)))
        if len(target)==2:break
    return target

def architectural(key,title,views,meta):
    is_ifc=meta['kind']=='ifc'
    boxes=[(224,100),(224,58)] if is_ifc else [(222,162)]
    scale=scale_for(max(max(size(v)/s) for v,s in zip(views,boxes)),key)
    page=Page(key,title,scale,meta,'BUILDING CUTS' if is_ifc else 'FLOOR PLAN',1)
    panel=[(169,198),(169,86)] if is_ifc else [(169,151)]
    for i,view in enumerate(views):
        q=page.locate(view,panel[i]);page.dimension(q,0,-10);page.dimension(q,1,-10)
    q=page.views[0]
    b=q['bounds']/scale
    if is_ifc:
        plan,cut=meta['planes']
        page.line(25,131,306,131)
        page.text(32,257,'01   PLAN     /     Z = '+page.number(plan['level_mm'])+' '+page.unit)
        page.text(32,121,'02   B-B     /     Y = '+page.number(cut['level_mm'])+' '+page.unit)
        y=(cut['level_mm']+q['origin'][1])/scale
        for i in [0,1]:
            edge=b[i,0]
            tail=edge+(-5 if i==0 else 5)
            page.line(edge,y,tail,y)
            page.line(tail,y-2.5,tail,y+2.5)
            page.line(tail,y-2.5,tail-.75,y-.7)
            page.line(tail,y-2.5,tail+.75,y-.7)
            sy=y+3.7 if min(abs(y+5-b[:,1]))>6 else y-7
            page.text(tail-1.35,sy,'B',2.6)
        records=plan['cut']
        area=Counter('Wall' if 'Wall' in r['kind'] else r['kind'][3:] for r in records)
        crossing=Counter('Wall' if 'Wall' in r['kind'] else r['kind'][3:] for r in cut['cut'])
        rows=[[s.upper(),str(area[s]),str(crossing[s])] for s in sorted(set(area)|set(crossing))]
        page.schedule('CUT OBJECTS',['CATEGORY','PLAN','B-B'],rows,[51,23,24])
        levels=sorted(meta['levels_mm'])
        desc=['Z   /   SOURCE LEVELS']+['L'+str(i+1).zfill(2)+'     '+page.number(z)+' '+page.unit for i,z in enumerate(levels[:5])]
        desc+=['MESH + SOLID CHECK']
        page.legend('BUILDING REGISTER',desc)
    else:
        page.text(32,257,'01   PLAN     /     GEOMETRY FROM DXF')
        records=meta['objects']
        rows=[[k[:19],str(v)] for k,v in sorted(meta['layers'].items())]
        page.schedule('SOURCE LAYERS',['SOURCE','COUNT'],rows,[72,26])
        page.legend('PLAN REGISTER',['DOOR SWING ARCS   '+str(len(meta['door_swings'])),
            'STAIR LINES   '+str(meta['layers'].get('A-FLOR-STRS',0)),
            'GRID   /   EXTENTS','NO LEVEL INFERRED','CHECK OPENINGS'])
    # Reference axes label the model extents, not contractual column grid numbers.
    page.routes.append(dict(reference_grid='outside extents',xy_mm=bounds(views[0]['paths'])))
    for i in range(2):
        x=b[i,0];y=b[1,1]+5
        page.line(x,b[1,1],x,y-2.6,'center')
        page.circle((x,y),2.6)
        page.text(x-.95,y-1.1,str(i+1),2.1)
        x=b[1,0]+14;y=b[i,1]
        page.line(b[1,0],y,x-2.6,y,'center')
        page.circle((x,y),2.6)
        page.text(x-.95,y-1.1,chr(88+i),2.1)
    details=_detail_views(views[0],records,scale)
    require(details,'NO_VERIFIABLE_DETAIL')
    scale2=scale_for(max(2*r for c,r,t,v in details)/143,key)
    more=Page(key,title,scale2,meta,'PLAN DETAILS',2)
    more.line(220,36,220,269)
    for j,(c,r,obj,v) in enumerate(details):
        at=np.array([123.+195*j,154.])
        caption=v['name'];code=caption.split()[-1]
        src=(c+q['origin'])/scale
        page.circle(src,r/scale,'center')
        page.routes.append(dict(id=code,source_mm=c,radius_mm=r,object=obj['id'],sheet=2))
        ink=sh.MultiLineString([(p+q['origin'])/scale for p in q['paths']])
        avoid=[sh.box(*(np.asarray(t['p'])/scale-.8),*(np.asarray(t['p'])/scale+[6,4]))
               for t in page.entities if t['type']=='text']
        avoid.extend(sh.Point(*(np.array(t['center'])/scale)).buffer(t['radius']/scale+.8)
                     for t in page.entities if t['type']=='circle')
        for t in page.expected_dims:
            if t['view']!=q['layer']:continue
            p=np.array(t['base'])/scale
            avoid.append(sh.box(p[0]-3,p[1]-80,p[0]+3,p[1]+80) if t['axis'] else
                         sh.box(p[0]-134,p[1]-3,p[0]+134,p[1]+3))
        avoid=sh.union_all(avoid)
        placements=[]
        for angle in np.arange(0,360,15):
            vec=np.array([math.cos(math.radians(angle)),math.sin(math.radians(angle))])
            for dist in (8,14,24,35,52,70):
                point=src+vec*(r/scale+dist)
                x,y=point
                if not (34<x<299 and (136 if is_ifc else 49)<y<253):continue
                box=sh.box(x-4.6,y-2.5,x+4.6,y+2.5)
                if avoid.intersects(box) or ink.intersects(box):continue
                a1=src+vec*r/scale;b1=point-vec*4.5
                ray=sh.LineString([a1,b1])
                cost=dist+2*len(sh.get_parts(ray.intersection(ink)))
                placements.append((cost,angle,a1,b1,point))
        require(placements,'DETAIL_LABEL_NEEDS_SPACE')
        _,_,a1,b1,point=min(placements,key=lambda q:q[0])
        page.line(*a1,*b1)
        page.text(point[0]-2.2,point[1]-1.2,code,2.5)
        more.text(at[0]-88,256,caption+'     /     '+obj['kind'].replace('Ifc','').upper(),3.5)
        detail=more.locate(v,at+(centre(v)-c)/scale2)
        more.circle(at,r/scale2)
        more.text(at[0]-87,59,'SOURCE  '+str(obj['id'])+'     /     R '+more.number(r)+' '+more.unit)
        more.text(at[0]-87,47,'X '+more.number(c[0])+'     Y '+more.number(c[1])+'    /    MODEL')
        more.routes.append(dict(id=code,source_mm=c,radius_mm=r,object=obj['id'],target=at))
    page.text(32,41,'1, 2, X, Y   /   EXTENT REFERENCES      -      DETAILS ON SHEET 02',2.7)
    if len(details)<2:more.text(233,246,'NO SECOND VERIFIED DETAIL')
    return [page,more]
