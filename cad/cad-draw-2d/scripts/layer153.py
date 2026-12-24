"""IFC layer assignments on two independently cut host masks. Keep inferred lines distinct."""
import numpy as np
import shapely as sh
from draft_sources import require,compare,paths
from draft_sheet import Page,scale_for,size
from detail151 import table
from ifc_cut import grouped

def split(mask,limits,host_box):
    xmin,ymin,xmax,ymax=host_box
    require(mask.is_valid and mask.area>0,'EMPTY_WALL_SECTION')
    full=mask.intersection(sh.box(*host_box))
    parts=[]
    for x,y in zip(limits,limits[1:]):
        region=full.intersection(sh.box(min(x,y),ymin,max(x,y),ymax))
        require(region.is_valid and region.area>.0001,'MISSING_MATERIAL_REGION')
        parts.append(region)
    require(abs(sum(t.area for t in parts)-full.area)<.05,'LAYER_COVERAGE')
    return parts

def air_layer(layer):
    name=' '.join((layer.get('material') or '').lower().replace('-',' ').split())
    return name in {'air','air space','air gap','air cavity','ventilated air space','void','空气层','空气间层','空腔','luftschicht','空気層'}

def layered(file,meta,row):
    from node153 import section_frames
    st=row['stack'];id=st['host'];placement=st['placement']
    limits=np.array(placement['limits_mm'])
    result=[]
    v=row['views'][0]
    pl=v['proof']['cut'];box=v['proof']['window_mm']
    require(pl['axis']!=2 and 'XY'[1-pl['axis']]==placement['axis'],'WALL_DIRECTION')
    frames=section_frames(file,meta,[pl])[0]
    for frame in frames:
        geo=grouped(frame[id]);raw=sh.build_area(geo)
        compare(geo,raw.boundary,.05,'UNMATCHED_WALL_LOOPS')
        result.append(split(raw,limits,box))
    rings=[];areas=[];references=[];edges=[]
    for idx,(solid,mesh) in enumerate(zip(*result)):
        compare(solid.boundary,mesh.boundary,.05,'MATERIAL_BOUNDARY')
        require(abs(solid.area-mesh.area)<.05,'MATERIAL_AREA')
        areas.append(mesh.area)
        for poly in sh.get_parts(mesh):
            if poly.geom_type!='Polygon' or air_layer(st['layers'][idx]):continue
            rings.append(dict(outer=np.asarray(poly.exterior.coords),holes=[np.asarray(g.coords) for g in poly.interiors],
                hatch=[45. if idx%2==0 else 135.,1.5+.4*(idx%3)],number=idx+1))
        edges.append(mesh.boundary);references.append(solid.boundary)
    # Do not add outlines closing the detail at the crop edge.
    frame=sh.box(*box).boundary.buffer(.00001)
    predicted=sh.union_all(references).difference(frame)
    base=sh.union_all(edges).difference(frame)
    all_lines=sh.union_all([base]+[sh.LineString(p) for p in v['paths']])
    require(all_lines.length>=base.length-.01,'EMPTY_LAYER_CUT')
    ref=sh.union_all([predicted,*[sh.LineString(p) for p in v['paths']]])
    proof=compare(ref,all_lines,.05,'DECLARED_STACK')
    proof.update(host=id,plane=pl,areas_mm2=areas,tag=row['tag'],limits_mm=limits.tolist(),derived=True,unfilled=[i+1 for i,t in enumerate(st['layers']) if air_layer(t)])
    return dict(paths=paths(all_lines),name='DECLARED LAYERS',proof=proof,rings=rings)

def sheets(file,key,title,meta,reg,start):
    from node153 import clean
    pages=[];reg['layer_sections']=[]
    for row in reg['nodes']:
        s=row['stack']
        if not (s and row['tag'][0] in 'WD' and s['placement']['status']=='OUTER MATCH' and 1<len(s['layers'])<=10):continue
        view=layered(file,meta,row)
        sc=scale_for(max(size(view)/[172,141]),key)
        p=Page(key,title,sc,meta,'LAYER SECTION',start+len(pages))
        p.line(260,36,260,269)
        p.text(32,255,'HEAD   /   '+row['tag']+'    MATERIAL ASSIGNMENT')
        q=p.locate(view,[142,160])
        pp=view['proof'];limits=np.asarray(pp['limits_mm'])
        # Measure only the actual host between the two declared and verified outer limits.
        pts=np.vstack([r['outer'] for r in view['rings']])
        anchors=[]
        for x in sorted([limits[0],limits[-1]]):
            options=pts[np.abs(pts[:,0]-x)<.001]
            require(len(options),'NO_REFERENCE_FACE')
            anchors.append(options[np.argmax(options[:,1])]+q['origin'])
        base=np.mean(anchors,axis=0);base[1]=q['bounds'][1,1]+9*sc
        p.add('linear',p=anchors[0].tolist(),q=anchors[1].tolist(),base=base.tolist(),angle=0)
        p.expected_dims.append(dict(view=q['layer'],axis=0,mm=abs(limits[0]-limits[-1]),points=anchors,base=base,role='host section'))
        data=[[str(i+1),clean(t['material']),p.number(t['mm'])] for i,t in enumerate(s['layers'])]
        table(p,'DECLARED BUILD UP',['ID','MATERIAL','THICK'],data,[16,80,43],268,247)
        p.text(268,256,'HOST   '+str(s['host'])+'    /    '+row['tag'])
        order='LEFT TO RIGHT' if limits[0]<limits[-1] else 'RIGHT TO LEFT'
        for i,text in enumerate(['ORDER    '+order,'SOURCE AXIS   '+s['placement']['axis'],
            'OFFSET    '+p.number(s['placement']['offset_mm']),'HOST EDGES CHECKED','VERIFY DETAIL AT RETURN','SEALS AND FIXINGS PENDING']):
            p.text(268,124-13*i,text,2.7)
        if pp['unfilled']:p.text(34,74,'AIR OR VOID   /   UNHATCHED   '+', '.join(map(str,pp['unfilled'])),2.6)
        p.text(34,61,'HATCHES FROM IFC LAYER DATA   /   EDGES AT OPENING FROM MODEL',2.6)
        p.text(34,47,'INTERNAL LINES DERIVED   /   VERIFY CONTINUITY AT HEAD',2.6)
        p.items=[pp];reg['layer_sections'].append(pp);pages.append(p)
    return pages

def validate(reg,pages):
    records=reg.get('layer_sections',[])
    require(records==[r for p in pages for r in p['linked_items']],'LAYER_PAGE_LINK')
    for rec,p in zip(records,pages,strict=True):
        src=next(r['stack'] for r in reg['nodes'] if r['tag']==rec['tag'])
        require(src['host']==rec['host'] and src['placement']['limits_mm']==rec['limits_mm'],'STACK_HOST')
        require(abs(p['dimensions'][0]['mm']-src['total_mm'])<.01,'HOST_WIDTH')
        v=p['views'][0];require(rec==v['proof'],'LAYER_VIEW')
        for i,area in enumerate(rec['areas_mm2']):
            actual=sum(sh.Polygon(t['outer'],t['holes']).area for t in v['rings'] if t['number']==i+1)
            if air_layer(src['layers'][i]):
                require(i+1 in rec['unfilled'] and actual==0,'AIR_FILLED_AS_MATERIAL')
            else:require(i+1 not in rec['unfilled'] and abs(area-actual)<.0001,'MISSING_LAYER_HATCH')
    return len(records)
