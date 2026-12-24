"""Details clipped independently by source object. Never add a boundary around an empty crop."""
from collections import defaultdict,Counter
import numpy as np
import shapely as sh
from draft_sheet import Page,size,scale_for
from draft_sources import paths,compare,require
from detail151 import table
from ifc_cut import extract,grouped

def crop(a,b,scene,tag,required):
    outline=sh.box(*scene)
    objects=[];all_paths=[];tags=[];checks=[]
    for i in sorted(set(a)|set(b),key=str):
        s=grouped(a.get(i,[])).intersection(outline)
        t=grouped(b.get(i,[])).intersection(outline)
        if s.length<.0001 and t.length<.0001:continue
        proof=compare(s,t,.05,'NODE '+str(i))
        data=paths(t)
        objects.append(i);checks.append(dict(id=i,**proof))
        all_paths+=data;tags+=[str(i)]*len(data)
    require(set(required)<=set(objects) and all_paths,'NODE_NOT_SUPPORTED '+str(required))
    proof=dict(components=checks,window_mm=scene,missing=0,extra=0,
        expected_mm=sum(c['expected_mm'] for c in checks),actual_mm=sum(c['actual_mm'] for c in checks))
    return dict(name=tag,paths=all_paths,tags=tags,proof=proof)

def section_frames(file,meta,planes):
    outputs=[]
    for route in ('solid','mesh'):
        edges=[defaultdict(list) for p in planes]
        def on_cut(j,i,paths):edges[j][i].extend(paths)
        _,s=extract(file,planes,route,on_cut=on_cut)
        require(not s['failures'] and sum(s['no_representation'].values())==len(meta['represented_children']),'INCOMPLETE_NODE_SOURCE')
        outputs.append(edges)
    return list(zip(*outputs))

def build_up(file,meta,host,thickness,bounds,views,source,opening):
    from ifcopenshell.util.placement import get_local_placement
    import ifcopenshell,ifcopenshell.util.element as api
    doc=ifcopenshell.open(str(file))
    el=doc.by_id(host);mat=api.get_material(el,should_skip_usage=True)
    layers=[dict(id=l.id(),material=l.Material.Name if l.Material else None,mm=l.LayerThickness*meta['source_mm'])
            for l in getattr(mat,'MaterialLayers',[])]
    total=sum(x['mm'] for x in layers)
    good=layers and all(t['mm']>0 for t in layers) and abs(thickness-total)<=.05
    if opening is not None:
        item=doc.by_id(source)
        require(len(item.FillsVoids)==1,'NODE_FILL_RELATION')
        cut=item.FillsVoids[0].RelatingOpeningElement
        require(opening==cut.id() and len(cut.VoidsElements)==1 and
            cut.VoidsElements[0].RelatingBuildingElement.GlobalId==el.GlobalId,'NODE_VOID_RELATION')
    placement=dict(status='UNKNOWN',interior='NOT OBSERVED')
    use=api.get_material(el)
    if layers and getattr(use,'LayerSetDirection',None)=='AXIS2' and el.ObjectPlacement:
        mat=get_local_placement(el.ObjectPlacement)
        k=int(np.argmax(abs(mat[:3,1])));sign=1 if use.DirectionSense=='POSITIVE' else -1
        if k<2 and abs(mat[k,1])>1.-1.e-8:
            offset=use.OffsetFromReferenceLine*meta['source_mm']
            coords=mat[k,3]*meta['source_mm']+mat[k,1]*(offset+sign*np.cumsum([0.]+[t['mm'] for t in layers]))
            observed=[];ends=[]
            for v in views:
                normal=v['proof']['cut']['axis']
                if normal==k:continue
                j=[i for i in range(3) if i!=normal].index(k)
                for i,g in zip(v['tags'],v['paths']):
                    if str(host)!=i:continue
                    for a,b in zip(g,g[1:]):
                        if abs(a[j]-b[j])<.001 and np.linalg.norm(a-b)>1:observed.append(float(a[j]))
            for c in coords:ends.append(any(abs(c-p)<.05 for p in observed))
            match=good and np.allclose(sorted([coords[0],coords[-1]]),bounds[:,k],rtol=0,atol=.05)
            placement=dict(direction=use.DirectionSense,axis='XY'[k],offset_mm=offset,limits_mm=coords,
                edge_hits=ends,status='OUTER MATCH' if match and ends[0] and ends[-1] else 'UNVERIFIED' if match else 'CONFLICT',
                interior='NO INTERFACES' if len(layers)==1 else 'EDGES FOUND' if all(ends) else 'NOT OBSERVED')
    return dict(host=host,guid=el.GlobalId,layers=layers,total_mm=total,width_mm=thickness,placement=placement,
        check=('MATCH' if good else 'CONFLICT' if layers else 'UNKNOWN'))

def ifc_nodes(file,meta,r):
    objs={o['id']:o for o in r['facades']['items']}
    specs=[];planes=[]
    def plane(axis,z):
        p=dict(axis=int(axis),level_mm=float(z),types=list(meta['inventory']))
        if p not in planes:planes.append(p)
        return planes.index(p)
    openings=r['openings']
    for kind in ['W','D']:
        options=[t for t in openings if t['kind']==kind and t['host'] in objs]
        if not options:continue
        t=max(options,key=lambda t:t['width_mm'])
        bounds=np.array(objs[t['host']]['bounds']);j=int(np.argmax(np.ptp(bounds[:,:2],axis=0)))
        a=1-j
        c=t['centre_mm'];sill=t['sill_mm'];top=t['head_mm'];width=t['width_mm']
        x=c[a]
        depth=np.ptp(bounds[:,a]);half=min(850.,max(420.,depth*.86))
        # Avoid a cut on a mullion seam. Use common global coordinates and tag the exact cutting plane.
        sec=plane(j,c[j]+.037*width);plan=plane(2,r['cut_z_mm'])
        views=[]
        for name,z in [('HEAD',top),('SILL' if kind=='W' else 'THRESHOLD',sill)]:
            views.append((sec,[x-half,z-360.,x+half,z+360.],name,[t['source']] if name=='HEAD' else []))
        point=np.array(c);point[j]-=width/2
        views.append((plan,[*(point-450.),*(point+450.)],'JAMB',[t['host']]))
        specs.append((t['host'],depth,t['tag'],t,views))
    # Select an actual wall near a slab edge. Confirm the wall and slab in both independent cuts.
    walls=[v for v in objs.values() if 'Wall' in v['kind']]
    slabs=[v for v in objs.values() if 'Slab' in v['kind']]
    candidates=[]
    for wall in walls:
        b=np.array(wall['bounds']);j=int(np.argmax(np.ptp(b[:,:2],axis=0)));a=1-j
        if np.ptp(b[:,a])>1200:continue
        for slab in slabs:
            e=np.array(slab['bounds'])
            lo=max(e[0,j],b[0,j]);hi=min(e[1,j],b[1,j])
            if hi-lo<150:continue
            if min(b[1,a],e[1,a])-max(b[0,a],e[0,a])<-1:continue
            for z in [b[0,2],b[1,2]]:
                gap=min(abs(e[:,2]-z))
                if gap>.1:continue
                for factor in [.177,.719,.474,.861]:
                    cut=(hi-lo)*factor+lo
                    if any(t['host']==wall['id'] and abs(cut-t['centre_mm'][j])<t['width_mm']/2+55 for t in openings):continue
                    candidates.append(((gap,-(hi-lo)),wall,slab,j,cut,z));break
    for _,wall,slab,j,cut,z in sorted(candidates,key=lambda t:t[0])[:3]:
        a=1-j;b=np.array(wall['bounds']);x=b[:,a].mean();s=plane(j,cut)
        clip=[x-550,z-470,x+550,z+470]
        specs.append((wall['id'],np.ptp(b[:,a]),'FLOOR',dict(source=slab['id'],sill_mm=z),[(s,clip,'WALL / SLAB',[wall['id'],slab['id']])]))
    require(specs,'NO_VERIFIABLE_JUNCTION')
    frames=section_frames(file,meta,planes)
    rows=[];rejected=[]
    for host,depth,tag,t,tests in specs:
        if tag=='FLOOR' and any(q['tag']=='FLOOR' for q in rows):continue
        try:
            views=[];used=set()
            for ix,box,name,refs in tests:
                a,b=frames[ix]
                v=crop(a,b,box,name,refs)
                ids={o['id'] for o in v['proof']['components']}
                require(ids&{host,t['source']} and ids<=set(objs),'UNLINKED_DETAIL')
                used.update(ids)
                v['proof']['cut']=planes[ix];views.append(v)
            require({host,t['source']}<=used,'VIEW_MISSES_HOST')
            rows.append(dict(tag=tag,feature_id=t['source'],objects=[dict(id=i,guid=objs[i]['guid'],kind=objs[i]['kind']) for i in sorted(used)],
                stack=build_up(file,meta,host,float(depth),np.array(objs[host]['bounds']),views,t['source'],t.get('opening')),views=views,base_mm=t['sill_mm'],top_mm=t.get('head_mm')))
        except ValueError as e:
            rejected.append(dict(tag=tag,host=host,error=str(e)))
    r['node_holds']=rejected
    require(rows,'NO_JUNCTION '+str(rejected[:2]))
    return rows

def planar_nodes(file,meta,view,r):
    import ezdxf
    from outline_guard import _paths
    doc=ezdxf.readfile(file);a={};b={}
    order=[item for layer in meta['layers'] for item in meta['objects'] if item['kind']==layer]
    for item,line in zip(order,view['paths'],strict=True):
        eid=item['id'];a[eid]=[np.asarray(q.coords) for q in _paths(doc.entitydb[eid],meta['source_mm'],.01)]
        b[eid]=[np.array(line)]
    rows=[]
    for kind in ('W','D'):
        t=max((x for x in r['openings'] if x['kind']==kind),key=lambda x:x['width_mm'],default=None)
        if not t:continue
        c=np.array(t['centre_mm']);half=t['width_mm']+230
        v=crop(a,b,[*(c-half),*(c+half)],'GLAZING PLAN' if kind=='W' else 'SWING PLAN',str(t['source']).split(','))
        keys={t['id'] for t in v['proof']['components']}
        objects=[o for o in meta['objects'] if o['id'] in keys]
        require(any('WALL' in o['kind'] for o in objects),'NO_ADJOINING_WALL')
        rows.append(dict(tag=t['tag'],feature_id=t['source'],views=[v],objects=objects,stack=None,base_mm=None,top_mm=None))
    require(rows,'NO_PLAN_DETAIL')
    return rows

def clean(text):
    import re
    t=re.sub('[^A-Za-z0-9 .-]','',str(text or '')).strip()
    return t[:22] or 'SEE REGISTER'

def details(file,key,title,meta,viewset,r,start):
    if meta['kind']=='ifc':rows=ifc_nodes(file,meta,r)
    else:rows=planar_nodes(file,meta,viewset[0],r)
    pages=[]
    for row in rows:
        views=row['views'];single=len(views)==1
        capacity=[186,150] if single else [82,68]
        scale=scale_for(max(max(size(v)/capacity) for v in views),key)
        p=Page(key,title,scale,meta,'JUNCTION DETAIL',start+len(pages))
        p.line(260,36,260,269)
        if not single:p.line(25,150,260,150);p.line(142,150,142,269)
        for i,v in enumerate(views):
            x,y=[149,155] if single else [[88,208],[206,208],[118,91]][i]
            q=p.locate(v,[x,y])
            if single:p.dimension(q,0,-10);p.dimension(q,1,-10)
            label=v['name'];plane=v['proof'].get('cut')
            if plane:label+='    /    '+'XYZ'[plane['axis']]+' '+p.number(plane['level_mm'])
            p.text(33 if i!=1 else 149,257 if i!=2 else 138,label,2.7)
        p.text(33,45,'LOCAL CUT WINDOWS   /   DO NOT SCALE' if row['stack'] else 'PLAN GEOMETRY ONLY   /   NO HEIGHT ASSUMED',2.6)
        p.text(267,257,row['tag']+'    /    SOURCE '+str(row['feature_id']),2.9)
        stack=row['stack']
        if stack:
            layers=stack['layers']
            fields=[[str(i+1),clean(t['material']),p.number(t['mm'])] for i,t in enumerate(layers)]
            table(p,'IFC LAYER ORDER',['NO','MATERIAL','THICK'],fields or [['-','UNSPECIFIED','-']],[16,80,43],268,246)
            labels=['HOST    '+str(stack['host']),'HOST SPAN    '+p.number(stack['width_mm']),
                'LAYER TOTAL    '+(p.number(stack['total_mm']) if layers else '-'),'LAYER CHECK    '+stack['check'],
                'BASE Z    '+p.number(row['base_mm'])]
            if row['top_mm'] is not None:labels+=['HEAD Z    '+p.number(row['top_mm'])]
            labels+=['PLACEMENT    '+stack['placement']['status'],'VERIFY SEALS AND FIXINGS']
            require(len(fields)<=10,'LAYER_TABLE_OVERFLOW')
            if stack['placement']['status']=='OUTER MATCH' and not single:
                # Schematic only, isolated from true cut edges. Draw cumulative layer interfaces to scale.
                width=stack['width_mm']/scale
                if width<=50:
                    x=222-width/2;p.box(x,88,x+width,108)
                    for t in layers[:-1]:
                        x+=t['mm']/scale;p.line(x,88,x,108)
                    p.text(179,70,'LAYER ORDER',2.7)
        else:
            counts=Counter(o['kind'] for o in row['objects'])
            table(p,'SOURCE PLAN',['LAYER','COUNT'],[[clean(k),str(v)] for k,v in sorted(counts.items())],[95,44],268,246)
            labels=['SOURCE PLAN ONLY','WALL CONNECTION IN PLAN','VERTICAL LAYERS UNKNOWN','VERIFY ROUGH OPENING']
        for i,t in enumerate(labels):p.text(268,124-11*i,t,2.7)
        p.items=[{k:v for k,v in row.items() if k!='views'}];pages.append(p)
    r['nodes']=rows
    return pages

def validate(r,pages,f):
    from proof151 import quantitative
    rows=r['nodes']
    require(len(rows)==len(pages)>0,'DETAIL_COUNT')
    n=layers=0;issues=Counter()
    for row,p in zip(rows,pages):
        require(p['linked_items']==[{k:v for k,v in row.items() if k!='views'}],'WRONG_NODE_ID')
        require(len(row['views'])==len(p['views']),'MISSING_NODE_VIEW')
        ids={o['id'] for o in row['objects']}
        for v,t in zip(row['views'],p['views']):
            require(all(v[k]==t[k] for k in ('proof','paths','name','tags')),'NODE_CROP_DRIFT')
            require(set(v['tags'])<={str(i) for i in ids},'UNKNOWN_OBJECT')
            n+=1
        if row['tag']!='FLOOR':
            require(any(q['tag']==row['tag'] and q['source']==row['feature_id'] for q in r['openings']),'NODE_OPENING')
        a=row['stack']
        if a:
            require({row['feature_id'],a['host']}<=ids,'NODE_HOST')
            values=a['layers']
            require(abs(sum(t['mm'] for t in values)-a['total_mm'])<.001,'LAYER_SUM')
            status='UNKNOWN' if not values else ('MATCH' if all(t['mm']>0 for t in values) and abs(a['total_mm']-a['width_mm'])<=.05 else 'CONFLICT')
            require(status==a['check'],'LAYER_STATUS')
            if values:quantitative(p['native']['rows'][2:],[[str(i+1),clean(t['material']),t['mm']] for i,t in enumerate(values)],f,4 if f>1 else 2)
            place=a['placement']
            if 'limits_mm' in place:
                require(np.allclose(abs(np.diff(place['limits_mm'])),[q['mm'] for q in values],rtol=0,atol=1.e-5),'LAYER_LOCATION')
                if place['status']=='OUTER MATCH':require(status=='MATCH' and place['edge_hits'][0] and place['edge_hits'][-1],'UNVERIFIED_OUTER_FACES')
            issues[status]+=1;layers+=len(values)
    return dict(nodes=len(rows),node_views=n,layers=layers,stack_checks=dict(issues),rejected=len(r.get('node_holds',[])))
