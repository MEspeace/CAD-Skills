"""Additional IFC storeys, elevations, stair conflicts and planar room cross-references."""
import numpy as np
from draft_sheet import Page,size,scale_for
from draft_sources import require,paths,compare
from detail151 import annotate,table

def plans(file,meta,reg):
    from ifc_cut import extract
    planes=[dict(axis=2,level_mm=z+1200,types=list(meta['inventory'])) for z in sorted(set(meta['levels_mm']))
            if abs(z+1200-reg['cut_z_mm'])>.01]
    reg['storeys']=[];views=[]
    if not planes:return views
    raw,r=extract(file,planes,'mesh')
    ref,s=extract(file,planes,'solid')
    for st in (r,s):
        require(not st['failures'] and sum(st['no_representation'].values())==len(meta['represented_children']),'LEVEL_GEOMETRY')
    for i,p in enumerate(planes):
        ids=sorted(r['cut_ids'][i]);z=p['level_mm']
        require(ids==sorted(s['cut_ids'][i]) and raw[i].is_empty==ref[i].is_empty,'STOREY_SET')
        row=dict(level_mm=z-1200,z_mm=z,ids=ids,empty=bool(raw[i].is_empty))
        reg['storeys'].append(row)
        if row['empty']:continue
        proof=compare(ref[i],raw[i],.05,'STOREY '+str(z))
        views.append((dict(name='STOREY PLAN',paths=paths(raw[i]),proof=proof),row))
    return views

def stair_geometry(file,rows):
    import ifcopenshell,ifcopenshell.geom as geom
    if not rows:return
    doc=ifcopenshell.open(str(file));cfg=geom.settings();cfg.set('use-world-coords',True)
    cfg.set('convert-back-units',False)
    for r in rows:
        r.update(review='UNRESOLVED',step_mm=None,going_mm=None)
        t=doc.by_id(r['id']);shape=geom.create_shape(cfg,t)
        tris=np.array(shape.geometry.verts).reshape(-1,3)[np.array(shape.geometry.faces).reshape(-1,3)]*1000
        nz=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])[:,2]
        flat=tris[(np.ptp(tris[:,:,2],axis=1)<.01)&(nz>.1)]
        if len(flat)<3:continue
        heights=flat[:,0,2].round(3)
        tops=[]
        for h in np.unique(heights):
            group=flat[heights==h]
            a,b,c=group.transpose(1,0,2)
            areas=np.cross(b-a,c-a)[:,2]/2.
            tops.append((float(sum(areas)),np.average(group.mean(1),axis=0,weights=areas)))
        # Reject narrow nosings and require a uniform straight run. No guessed values for winders.
        steps=np.asarray([p for area,p in tops if area>=.8*max(a for a,_ in tops)])
        if len(steps)<3 or (r['treads'] is not None and len(steps)!=r['treads']):continue
        delta=np.diff(steps,axis=0)
        if np.max(np.ptp(delta,axis=0))>.1:continue
        z=float(np.mean(delta[:,2]));pitch=float(np.linalg.norm(delta.mean(0)[:2]))
        if min(z,pitch)<1:continue
        r.update(step_mm=z,going_mm=pitch,centres_mm=steps,review='CHECK')
        if None not in (r['rise_mm'],r['run_mm']):
            r['review']='MATCH' if max(abs(r['rise_mm']-z),abs(r['run_mm']-pitch))<=.1 else 'CONFLICT'

def construction(file,key,title,meta,viewset,records,start):
    pages=[]
    def page(s,mode):
        p=Page(key,title,s,meta,mode,start+len(pages));pages.append(p);return p
    if meta['kind']!='ifc':
        labels=records['spaces']
        for i,r in enumerate(labels,1):r['tag']='R'+str(i).zfill(2)
        for idx in range(0,len(labels),15):
            group=labels[idx:idx+15];plan=viewset[0]
            p=page(scale_for(max(size(plan)/[167,155]),key),'ROOM INDEX')
            p.line(226,36,226,269);p.text(32,257,'ROOM LABEL LOCATIONS')
            q=p.locate(plan,[125,155])
            annotate(p,q,[(t['tag'],t['point_mm']) for t in group],[28,65,224,247])
            p.items=group
            table(p,'PLAN LABELS   /   '+p.unit.upper(),['TAG','SOURCE TEXT','X','Y'],
                [[t['tag'],t['text'],*[p.number(n) for n in np.subtract(t['point_mm'],records['origin_mm'])]] for t in group],
                [18,88,34,34],233,251)
            p.text(233,79,'XY FROM PLAN MINIMUM   /   SOURCE INSERTION',2.5)
            p.text(233,65,'CHECK ROOM LIMITS AND FINISHES',2.5)
            p.text(233,51,'HEIGHT AND AREA UNVERIFIED',2.5)
            p.text(32,50,'PLAN ONLY   /   NO VERTICAL GEOMETRY',2.8)
        return pages
    from facade152 import elevations
    extra=plans(file,meta,records)
    flights=records['stair_flights']
    stair_geometry(file,flights)
    fac=elevations(file,meta)
    records['facades']=dict(items=fac['items'],parents=fac['parents'],views=[{k:t[k] for k in ['frame','name','exact_box','proof']} for t in fac['views']])
    for i in (0,2):
        pair=fac['views'][i:i+2]
        p=page(scale_for(max(max(size(t)/[145,154]) for t in pair),key),'ELEVATIONS')
        p.line(220,36,220,269)
        for j,v in enumerate(pair):
            x=32+195*j
            q=p.locate(v,[128+195*j,153])
            p.dimension(q,0,-10);p.dimension(q,1,-10)
            p.text(x,257,v['name']+'   /   MODEL AXES')
            p.text(x,244,'Z MIN   '+p.number(v['exact_box'][0,1])+'     Z MAX   '+p.number(v['exact_box'][1,1]),2.6)
            p.text(x,49,'VISIBLE EDGES   /   VERIFY SITE DATUM',2.6)
        p.items=records['facades']['views'][i:i+2]
    for v,row in extra:
        p=page(scale_for(max(size(v)/[238,156]),key),'STOREY PLAN')
        p.line(313,36,313,269)
        p.text(33,257,'HORIZONTAL CUT   /   Z = '+p.number(row['z_mm'])+' '+p.unit.upper())
        q=p.locate(v,[173,156]);p.dimension(q,0,-10);p.dimension(q,1,-10)
        p.items=[row]
        for i,label in enumerate(['SOURCE LEVEL','Z   '+p.number(row['level_mm']),'OFFSET   '+p.number(1200),
                         'CUT OBJECTS   '+str(len(row['ids'])),'SOLID AND MESH','EDGES CHECKED','CHECK LEVEL USE']):
            p.text(321,248-20*i,label,2.9)
        p.text(33,48,'CUT GEOMETRY ONLY   /   OPENING SCHEDULE ON MAIN PLAN',2.6)
    for offset in range(0,len(flights),12):
        batch=flights[offset:offset+12]
        p=page(1,'STAIR CHECK')
        p.items=batch
        p.text(33,257,'STRAIGHT FLIGHTS   /   SOURCE ATTRIBUTES AND MEASURED TREAD SPACING')
        data=[]
        for f in batch:
            vals=[f[t] for t in ('rise_mm','step_mm','run_mm','going_mm')]
            data.append([str(f['id']),str(f['risers'] or '-'),str(f['treads'] or '-')]+['-' if t is None else p.number(t) for t in vals]+[f['review']])
        table(p,'FLIGHT DATA   /   '+p.unit.upper(),['IFC ID','RISERS','TREADS','RISE IFC','RISE GEO','RUN IFC','RUN GEO','REVIEW'],data,[38,33,33,51,51,51,51,61],34,239)
        p.text(34,89,'GEO   /   SPACING OF REPEATED HORIZONTAL TREAD CENTRES. CHECK NOSINGS AND LANDINGS.')
        p.text(34,69,'CONFLICT OR UNRESOLVED   /   HOLD FOR PROJECT CONFIRMATION.')
        p.text(34,49,'REFERENCE ONLY   /   NO EGRESS OR CODE CHECK.')
    return pages
