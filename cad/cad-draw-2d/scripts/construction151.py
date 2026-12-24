"""Opening and wall evidence for building sheets. Never infer height from a door swing."""
from collections import Counter,defaultdict
import numpy as np
import shapely as sh
from draft_sources import bounds,require
from draft_sheet import Page,scale_for,size
from detail151 import annotate,table

def ifc_features(file,meta):
    import ifcopenshell as ifc,ifcopenshell.geom as geom
    from ifcopenshell.util.placement import get_local_placement
    from ifcopenshell.util.unit import calculate_unit_scale
    from ifc_cut import extract
    f=ifc.open(str(file));unit=calculate_unit_scale(f)*1000
    require(abs(meta['source_mm']-unit)<1.e-6,'BUILDING_UNIT_CHANGED')
    settings=geom.settings();settings.set('use-world-coords',True)
    settings.set('convert-back-units',False)
    plan=meta['planes'][0]
    output=[];used=set();omitted=[]
    for item in plan['cut']:
        if item['kind'] not in ('IfcDoor','IfcWindow'):continue
        element=f.by_id(item['id'])
        require(element.GlobalId==item['guid'],'OPENING_ID_DRIFT')
        if len(element.FillsVoids)!=1:
            omitted.append([item['id'],'unlinked filling']);continue
        opening=element.FillsVoids[0].RelatingOpeningElement
        if not opening.Representation or len(opening.VoidsElements)!=1 or not opening.ObjectPlacement:
            omitted.append([item['id'],'unresolved host']);continue
        host=opening.VoidsElements[0].RelatingBuildingElement
        require(opening.id() not in used,'SHARED_OPENING_REVIEW')
        used.add(opening.id())
        matrix=get_local_placement(opening.ObjectPlacement)
        require(abs(abs(matrix[2,2])-1)<1.e-6,'OBLIQUE_OPENING')
        g=geom.create_shape(settings,opening)
        points=np.array(g.geometry.verts).reshape(-1,3)*1000
        z0,z1=points[:,2].min(),points[:,2].max()
        require(z0-.05<=plan['level_mm']<=z1+.05,'OPENING_OUTSIDE_CUT')
        xx=np.ptp(points@matrix[:3,:3],axis=0)
        # Prefer the declared opening axis. Do not turn a host thickness into a width.
        width=float(xx[0]);height=float(z1-z0)
        declared=[float(x*unit) if x is not None else None for x in [element.OverallWidth,element.OverallHeight]]
        agrees=all(x is not None and abs(x-y)<.05 for x,y in zip(declared,[width,height]))
        centre=np.mean([points.min(0),points.max(0)],axis=0)
        output.append(dict(kind='D' if item['kind']=='IfcDoor' else 'W',source=item['id'],guid=item['guid'],
            host=host.id(),opening=opening.id(),width_mm=width,height_mm=height,
            sill_mm=float(z0),head_mm=float(z1),centre_mm=centre[:2],nominal_mm=declared,
            extent_mm=[float(xx[0]),float(xx[1]),float(xx[2])],
            meaning='model opening local XYZ',status='match' if agrees else 'review nominal'))
    # Wall-only geometry for locating real crossings. Do not dimension furniture or glazing.
    plane=dict(axis=2,level_mm=plan['level_mm'],types=['IfcWall','IfcColumn'])
    walls,details=extract(file,[plane],'mesh')
    require(not details['failures'] and not walls[0].is_empty,'NO_VERIFIED_WALLS')
    flights=[]
    for t in f.by_type('IfcStairFlight'):
        flights.append(dict(id=t.id(),risers=getattr(t,'NumberOfRisers',getattr(t,'NumberOfRiser',None)),
                       treads=getattr(t,'NumberOfTreads',None),
                       rise_mm=t.RiserHeight*unit if t.RiserHeight else None,
                       run_mm=t.TreadLength*unit if t.TreadLength else None))
    return output,walls[0],dict(unlinked=omitted,stair_flights=flights,
       cut_z_mm=plan['level_mm'],levels_mm=meta['levels_mm'],source='IFC openings and hosts')

def dxf_features(file,meta,view):
    import ezdxf
    from unlinked import physical
    doc=ezdxf.readfile(file);f=physical(doc)
    rows=[];glazing=defaultdict(list);stair=defaultdict(list);walls=[];rooms=[];unlinked=[]
    for record in meta['objects']:
        e=doc.entitydb[record['id']]
        tag=record['kind'].upper()
        require(e.dxf.layer==record['kind'],'DXF_LAYER_DRIFT')
        from outline_guard import _paths
        if 'WALL' in tag:walls.extend(_paths(e,f,.01))
        if e.dxftype()=='ARC' and 'DOOR' in tag:
            angle=(e.dxf.end_angle-e.dxf.start_angle)%360.
            # Record the radius and pivot, not an unverified clear opening.
            rows.append(dict(kind='D',source=record['id'],centre_mm=np.array(e.dxf.center)[:2]*f,
                width_mm=e.dxf.radius*f,height_mm=None,sill_mm=None,head_mm=None,
                swing_deg=float(angle),meaning='swing radius / pivot',status='2D reference'))
        if e.dxftype()!='LINE':continue
        p=np.array([e.dxf.start,e.dxf.end])[:,:2]*f
        direction=int(np.argmax(abs(p[1]-p[0])))
        if abs(p[0,1-direction]-p[1,1-direction])>.01:continue
        lo,hi=sorted(p[:,direction])
        t=(float(p[:,1-direction].mean()),record['id'],p.mean(0))
        group=(direction,round(float(lo),2),round(float(hi),2))
        if 'GLAZ' in tag:glazing[group].append(t)
        if 'STRS' in tag or 'STAIR' in tag:stair[group].append(t)
    for key,items in glazing.items():
        for j in range(0,len(items),3):
            run=sorted(items,key=lambda t:t[0])[j:j+3]
            gap=np.diff([t[0] for t in run])
            if len(run)!=3 or min(gap)<1 or max(gap)>450 or np.ptp(gap)>.05:
                unlinked.extend([t[1] for t in run]);continue
            rows.append(dict(kind='W',source=','.join(t[1] for t in run),centre_mm=run[1][2],
               width_mm=key[2]-key[1],height_mm=None,sill_mm=None,head_mm=None,
               meaning='glazing line span / centre',status='2D reference'))
    flights=[]
    for key,items in stair.items():
        coords=sorted(t[0] for t in items)
        if len(items)<3 or np.ptp(np.diff(coords))>.05:continue
        flights.append(dict(direction=key[0],lines=len(items),pitch_mm=float(np.mean(np.diff(coords))),
                     run_mm=coords[-1]-coords[0],line_span_mm=key[2]-key[1],handles=[t[1] for t in items]))
    for t in doc.modelspace().query('TEXT'):
        if t.dxf.layer=='A-AREA-IDEN' and t.dxf.text.isupper() and not any(c.isdigit() for c in t.dxf.text):
            rooms.append(dict(text=t.dxf.text,point_mm=np.asarray(t.dxf.insert)[:2]*f,id=t.dxf.handle))
    require(walls,'NO_WALL_LAYER')
    return rows,sh.union_all(walls),dict(unlinked=unlinked,stair_flights=flights,spaces=rooms,source='DXF plan evidence')

def transect(walls,axis):
    b=np.reshape(walls.bounds,(2,2))
    low,high=b[:,axis]
    options=[]
    for factor in (.143,.237,.342,.467,.531,.643,.741,.837):
        station=b[0,1-axis]+factor*np.ptp(b[:,1-axis])
        ends=np.zeros((2,2))
        ends[:,axis]=[low-1.,high+1.];ends[:,1-axis]=station
        cut=walls.intersection(sh.LineString(ends))
        hits=[]
        for p in sh.get_parts(cut):
            if p.geom_type=='Point':hits.append(p.coords[0][axis])
        hits.sort()
        if len(hits)<2 or np.min(np.diff(hits))<.01:continue
        opts=(hits[-1]-hits[0])/(high-low)+.08*min(len(hits),22)
        options.append((opts,station,hits))
    require(options,'NO_STABLE_WALL_CROSSINGS')
    _,station,hits=max(options)
    return dict(axis=axis,station_mm=station,locations_mm=hits,intervals_mm=np.diff(hits),extent_mm=hits[-1]-hits[0])

def register(file,meta,views):
    if meta['kind']=='ifc':openings,walls,info=ifc_features(file,meta)
    else:openings,walls,info=dxf_features(file,meta,views[0])
    ix=Counter();origin=bounds(views[0]['paths'])[0]
    for item in sorted(openings,key=lambda q:(q['kind'],*q['centre_mm'])):
        k=item['kind'];ix[k]+=1;item['tag']=k+str(ix[k]).zfill(2)
        item['offset_mm']=np.asarray(item['centre_mm'])-origin
    r=dict(kind='building',openings=sorted(openings,key=lambda a:a['tag']),
          origin_mm=origin,chains=[transect(walls,k) for k in range(2)],**info)
    check_building(r)
    return r

def check_building(reg):
    require(len({v['tag'] for v in reg['openings']})==len(reg['openings']),'DUPLICATE_TAG')
    for t in reg['openings']:
        require(t['width_mm']>0 and np.max(abs(np.array(t['offset_mm'])+reg['origin_mm']-t['centre_mm']))<.01,'LOCATION_DRIFT')
        if t['height_mm'] is not None:
            require(abs(t['head_mm']-t['sill_mm']-t['height_mm'])<.01 and
                    abs(t['extent_mm'][0]-t['width_mm'])<.01,'OPENING_GEOMETRY')
    for c in reg['chains']:
        require(abs(sum(c['intervals_mm'])-c['extent_mm'])<.001 and
          np.max(abs(np.diff(c['locations_mm'])-c['intervals_mm']))<.001,'OPEN_WALL_CHAIN')

def building_sheets(title,key,meta,views,reg,start):
    plan=views[0];pages=[];is_ifc=meta['kind']=='ifc'
    for index in range(0,len(reg['openings']),13):
        rows=reg['openings'][index:index+13]
        scale=scale_for(max(size(plan)/[145,131]),key)
        p=Page(key,title,scale,meta,'OPENING KEY',start+len(pages))
        p.line(211,36,211,269)
        p.text(33,257,'OPENINGS AT CUT' if is_ifc else 'SWINGS AND GLAZING')
        q=p.locate(plan,[118,158])
        annotate(p,q,[(t['tag'],t['centre_mm']) for t in rows],[27,64,209,249])
        data=[]
        for t in rows:
            vals=[*t['offset_mm'],t['width_mm'],t['height_mm'],t['sill_mm']]
            data.append([t['tag']]+['-' if x is None else p.number(x) for x in vals]+[str(t.get('host','-'))])
        table(p,'OPENING LOCATIONS   /   '+p.unit.upper(),['ID','X','Y','W / R','H','BASE Z','HOST'],data,[18,32,32,26,25,30,27],216,251)
        p.items=rows
        p.text(33,51,'XY ORIGIN   '+p.number(reg['origin_mm'][0])+'   '+p.number(reg['origin_mm'][1]),2.8)
        p.text(219,84,'IFC OPENING WIDTH AND HEIGHT' if is_ifc else 'D  /  DOOR SWING RADIUS AND PIVOT',2.8)
        p.text(219,68,'BASE Z  /  ABSOLUTE MODEL ELEVATION' if is_ifc else 'W  /  GLAZING SPAN AND CENTRE',2.8)
        p.text(219,51,'VERIFY ROUGH OPENINGS AND CLEARANCES',2.8)
        pages.append(p)
    scale=scale_for(max(size(plan)/[212,138]),key)
    p=Page(key,title,scale,meta,'WALL TRANSECTS',start+len(pages))
    p.text(32,257,'WALL INTERSECTIONS   /   PLAN')
    p.line(300,36,300,269)
    q=p.locate(plan,[167.,161.])
    table_rows=[]
    spans=[]
    for c in reg['chains']:
        k=c['axis'];t=c['station_mm'];loc=np.array(c['locations_mm'])
        indices=[0]
        for i in range(1,len(loc)-1):
            if min(loc[i]-loc[indices[-1]],loc[-1]-loc[i])>=scale*(22 if p.factor>1 else 19):indices.append(i)
        indices.append(len(loc)-1)
        points=np.zeros((len(loc),2));points[:,k]=loc;points[:,1-k]=t
        pts=points+q['origin']
        a,b=pts[[0,-1]]/scale
        p.line(*a,*b,'center')
        for start_id,end_id in zip(indices,indices[1:]):
            first,last=pts[[start_id,end_id]]
            base=(first+last)*.5;base[1-k]=q['bounds'][0,1-k]-10*scale
            p.add('linear',p=first.tolist(),q=last.tolist(),base=base.tolist(),angle=90*k)
            width=loc[end_id]-loc[start_id];spans.append(width)
            p.expected_dims.append(dict(view=q['layer'],axis=k,mm=width,base=base,points=[first,last],role='wall interval'))
        p.routes.append(dict(crossing=c,dimension_indices=indices))
        table_rows.append(['XY'[k],p.number(t),str(len(loc)),p.number(c['extent_mm'])])
    table(p,'TRANSECTS',['DIR','STATION','HITS','SPAN'],table_rows,[16,33,19,35],305,248)
    p.items=reg['chains']
    p.text(307,257,'WALL CHAIN CHECK',2.8)
    p.text(307,190,'INTERVALS   '+str(len(spans)))
    p.text(307,176,'CHAIN SUM   /   VERIFIED')
    p.text(307,151,'PROJECT NOTES')
    notes=[]
    if is_ifc:
        notes+=['CUT Z   '+p.number(reg['cut_z_mm'])+' '+p.unit,
                'LEVELS   '+str(len(reg['levels_mm'])),'OPENINGS   '+str(len(reg['openings']))]
    else:notes+=['SPACE TAGS   '+str(len(reg['spaces'])),'HEIGHT   /   UNSPECIFIED']
    for f in reg['stair_flights'][:1]:
        if 'pitch_mm' in f:notes+=['STAIR LINES   '+str(f['lines']),'PITCH   '+p.number(f['pitch_mm']),'RUN   '+p.number(f['run_mm'])]
    notes+=['UNLINKED   '+str(len(reg['unlinked'])),'CHECK SITE DATUM']
    for i,n in enumerate(notes):p.text(307,138-12*i,n,2.6)
    p.text(35,48,'DIMENSIONS GROUP SHORT INTERVALS.  SOURCE INTERSECTIONS ARE LISTED IN THE REGISTER.',2.6)
    pages.append(p)
    return pages
