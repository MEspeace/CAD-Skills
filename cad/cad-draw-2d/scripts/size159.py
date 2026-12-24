"""Additional measurements from one STEP solid. This module never assigns process intent."""
from collections import defaultdict,Counter
import math,json
from pathlib import Path

import numpy as np
from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Cylinder,GeomAbs_Cone,GeomAbs_Torus,GeomAbs_Sphere
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from derive14 import load,g
from draft_sheet import Page,scale_for
from draft_sources import require
from detail151 import table
from layout156 import dimension
from native14 import digest
from size157 import _extract
from machining151 import material_test

TITLE='MACHINING EVIDENCE'
EPS=.00002
XYZ='XYZ'
LIMIT=16

def _chain_status(material,uncertain,base,k,c,limits):
    if c['role']=='O':return 'OUTSIDE'
    if uncertain:return 'CHECK'
    z0,z1=limits
    if any(min(z1,b)-max(z0,a)>EPS for a,b in material):return 'CORE'
    before=[b for a,b in material if b<=z0+EPS]
    after=[a for a,b in material if a>=z1-EPS]
    if before and after:return 'BLOCKED'
    if before:return 'STOP -' if abs(max(before)-z0)<EPS else 'BLOCK -'
    if after:return 'STOP +' if abs(min(after)-z1)<EPS else 'BLOCK +'
    return 'CLEAR'

def _chains(body,info,rows):
    by=defaultdict(list)
    for r in info['groups']:
        for xy in r['locations']:
            k=XYZ.index(r['axis']);u,v=xy['uv_mm']
            by[k,r['role'],u,v].append(dict(start=r['from_mm'],end=r['to_mm'],dia=r['dia_mm'],faces=xy['faces']))
    ret=[]
    for (k,role,u,v),segs in sorted(by.items()):
        low=np.array(info['origin_mm'])
        intervals=[]
        for s in sorted(segs,key=lambda item:item['start']):
            if intervals and abs(s['start']-intervals[-1][-1]['end'])<EPS:intervals[-1].append(s)
            else:intervals.append([s])
        point=low.copy();point[[j for j in range(3) if j!=k]]+=[u,v]
        material,uncertain=material_test(body,point,k) if role=='I' else ([],[])
        for part in intervals:
            fs=[face for segment in part for face in segment['faces']]
            start=part[0]['start'];end=part[-1]['end']
            d=[t['dia'] for t in part]
            form='BORE' if role=='I' else 'OUTER'
            if max(d)-min(d)>EPS:
                if role=='O':form='OD STEP'
                elif len(part)==2:form='STEP -' if d[0]>d[1] else 'STEP +'
                else:form='STACK'
            item=dict(kind='chain',form=form,axis=XYZ[k],role=role,uv=[u,v],start=start,end=end,
                      faces=fs,segments=part,values=[d[0],d[-1],end-start],angle=None)
            item['state']=_chain_status(material,uncertain,low,k,item,[start+low[k],end+low[k]])
            ret.append(item)
            for i in fs:rows[i-1].update(state='axial segment',evidence=True)
    return ret

def _slots(halves,supports,walls,rows):
    """Two semicircular end walls must share the same two planar tangent sides."""
    slots=[];used=set()
    for i,(k,p,r,a,b) in halves.items():
        if i in used:continue
        for j,(t,q,R,l,h) in halves.items():
            if i>=j or j in used or t!=k or max(abs(r-R),abs(l-a),abs(b-h))>EPS:continue
            sides=sorted(m for m in supports[i]&supports[j]&set(walls) if abs(walls[m][0][k])<1e-6)
            delta=q-p;delta[k]=0.;run=np.linalg.norm(delta)
            if len(sides)!=2 or run<.001:continue
            good=[]
            for m in sides:
                n,s=walls[m]
                if abs(n[k])>1e-6 or abs(n@delta)>EPS:break
                if abs(abs(n@(p-s))-r)>EPS:break
                good.append(n@(p-s))
            if len(good)!=2 or good[0]*good[1]>=0:continue
            slots.append(dict(kind='slot',axis=XYZ[k],form='SLOT',state='PAIR',angle=None,faces=[i,j],
                              sides=sides,values=[2*r,run,run+2*r],start=a,end=b,centres=[np.delete(x,k).tolist() for x in (p,q)]))
            for ix in (i,j):rows[ix-1].update(state='slot ends',evidence=True)
            used.update([i,j]);break
    return slots

def register(step):
    step=Path(step);base=_extract(step)
    _,parts=load(step);body=parts[0]
    planes={ix for axis in base['planes'] for record in axis for ix in record['faces']}
    records=[];special=[];halves={};walls={};edges=defaultdict(set);supports=defaultdict(set)
    for i,face in enumerate(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face),1):
        ad=g.BRepAdaptor_Surface(face);kind=ad.GetType()
        gp=GProp_GProps();BRepGProp.SurfaceProperties_s(face,gp)
        row=dict(face=i,type=kind.name.replace('GeomAbs_',''),area_mm2=abs(gp.Mass()),evidence=False,
                 state='check surface profile',bounds=np.array(g.bbox(face)).reshape((2,3)).tolist())
        records.append(row)
        if kind in (GeomAbs_Plane,GeomAbs_Cylinder):
            for edge in g.sub(face,g.TopAbs_EDGE,g.TopoDS.Edge):edges[hash(edge)].add(i)
        if kind==GeomAbs_Plane:
            a=ad.Plane();n=np.array(a.Axis().Direction().Coord());p=np.array(a.Location().Coord());walls[i]=n,p
            if i in planes:row.update(state='axis plane',evidence=True)
            else:
                row['state']='inclined plane, confirm bevel or design slope'
                k=int(np.argmax(abs(n)))
                angle=math.degrees(math.acos(min(1.,abs(n[k]))))
                row['inclination_deg']=angle
                special.append(dict(kind='incline',form='SLOPE',axis=XYZ[k],angle=angle,faces=[i],
                                    values=[None,None,None],state='CHECK'))
        elif kind==GeomAbs_Cylinder:
            cy=ad.Cylinder();a=np.array(cy.Axis().Direction().Coord());k=int(np.argmax(abs(a)))
            row.update(radius_mm=cy.Radius(),state='partial or oblique cylinder')
            if abs(abs(a[k])-1)<1.e-10 and face.Orientation()==g.TopAbs_REVERSED:
                z0,z1=np.array(row['bounds'])[:,k]
                if abs(ad.LastUParameter()-ad.FirstUParameter()-math.pi)<1e-5 and abs(row['area_mm2']-math.pi*cy.Radius()*(z1-z0))<.0001:
                    halves[i]=k,np.array(cy.Location().Coord()),cy.Radius(),z0,z1
        elif kind==GeomAbs_Cone:
            co=ad.Cone();a=np.array(co.Axis().Direction().Coord())
            angle=abs(math.degrees(co.SemiAngle())*2)
            row.update(state='cone angle, confirm countersink or transition',included_deg=angle)
            axis=XYZ[int(abs(a).argmax())] if abs(a).max()>1.-1.e-8 else 'OBL'
            special.append(dict(kind='cone',form='CONE',axis=axis,angle=angle,faces=[i],values=[None,None,None],state='CHECK'))
        elif kind in (GeomAbs_Torus,GeomAbs_Sphere):
            if kind==GeomAbs_Torus:
                t=ad.Torus();x,y=t.MinorRadius(),t.MajorRadius();name='TORUS'
            else:x,y,name=ad.Sphere().Radius(),None,'SPHERE'
            row.update(state='radii, confirm blend or functional surface',radii_mm=[x,y])
            special.append(dict(kind=name.lower(),form=name,axis='-',angle=None,faces=[i],values=[x,y,None],state='CHECK'))
    for ids in edges.values():
        for i in ids:supports[i].update(ids-{i})
    slots=_slots(halves,supports,walls,records)
    chains=_chains(body,base,records)
    for r in records:r['adjacent']=sorted(supports[r['face']])
    for i,t in enumerate(chains+slots+special,1):
        t['id']='M'+str(i).zfill(3)
        for f in t['faces']:records[f-1]['ref']=t['id']
    # One representative per class first; complete numerical list accompanies the pages.
    rank={'STEP -':0,'STEP +':0,'STACK':0,'SLOT':1,'BORE':2,'OD STEP':3,'OUTER':4,'CONE':5,'TORUS':6,'SPHERE':7,'SLOPE':8}
    ordered=sorted(chains+slots+special,key=lambda q:(rank[q['form']],0 if q['state'].startswith('STOP') else 1,q['id']))
    first={}
    for t in ordered:first.setdefault((t['form'],t['state']),t)
    allrows=list(first.values())+[q for q in ordered if q not in first.values()]
    # A plane-only body still has a traceable overall bounding frame.
    if not allrows:allrows.append(dict(id='BOX',kind='box',form='EXTENTS',axis='XYZ',values=base['overall_mm'],angle=None,faces=[],state='CHECK'))
    pending=[r['face'] for r in records if not r['evidence']]
    return dict(sha256=base['sha256'],origin_mm=base['origin_mm'],overall_mm=base['overall_mm'],faces=records,
                features=allrows,chains=len(chains),slots=len(slots),classifications=dict(Counter(t['form'] for t in allrows)),
                review_faces=pending,review_counts=dict(Counter(r['state'] for r in records if not r['evidence'])),
                approved=False,production_missing=['functional datums','manufacturing limits and fits','thread and cutter intent',
                'geometric tolerances','material, heat treatment and surface finish'])

class EvidencePage(Page):
    def build(self,folder):
        result=super().build(folder)
        if self.first_page:
            with (Path(folder)/'machining159.json').open('x',encoding='utf8') as f:
                json.dump(self.meta,f,ensure_ascii=False,allow_nan=False,indent=1)
        return result

def _detail(page,feature,cy):
    name=feature['id'];s=page.s
    parts=feature['segments'];path=[];d0,d1,L=feature['values']
    for seg in parts:
        y=seg['dia']/2
        a,b=seg['start']-feature['start'],seg['end']-feature['start']
        path.extend([[a,y],[b,y]])
    wall=np.array(path,dtype=float)
    q=page.locate(dict(name=name,paths=[wall,wall*[1,-1]],proof={'model_faces':feature['faces']}),[91.,cy])
    o=q['origin'];left=o[0];right=left+L
    page.line(left/s-2,cy,right/s+2,cy,'center')
    page.text(32,cy+42,name+'   /   '+feature['axis']+' AXIS    '+feature['state'])
    maxr=float(max(wall[:,1]))
    dimension(page,q['layer'],[left,o[1]-d0/2],[left,o[1]+d0/2],[left-10*s,o[1]],1,'minus diameter',True)
    if abs(d0-d1)>EPS:
        dimension(page,q['layer'],[right,o[1]-d1/2],[right,o[1]+d1/2],[right+10*s,o[1]],1,'plus diameter',True)
    dimension(page,q['layer'],[left,o[1]-d0/2],[right,o[1]-d1/2],[(left+right)/2,o[1]-maxr-10*s],0,'wall length')
    if len(parts)>1:
        index=0 if d0>=d1 else len(parts)-1;seg=parts[index]
        a,b=wall[2*index:2*index+2]+o
        dimension(page,q['layer'],a,b,[(a[0]+b[0])/2,o[1]+maxr+10*s],0,'end span')

def pages(step,key,title,start=2,full=False):
    info=register(step);rows=info['features']
    rev='REV   1.6.0' if full else 'REV   1.5.9'
    shown=rows if full else rows[:2*LIMIT];n=math.ceil(len(shown)/LIMIT);info['pages']=n;info['shown']=len(shown)
    allpages=[]
    for j in range(n):
        cells=shown[j*LIMIT:(j+1)*LIMIT]
        shapes=[t for t in cells if t['kind']=='chain']
        selected=[];seen=set()
        for t in shapes:
            sig=(t['form'],t['state'],tuple(t['values']))
            if sig not in seen:selected.append(t);seen.add(sig)
            if len(selected)>=2:break
        span=max([.5]+[max(t['values'][2]/77,max(q['dia'] for q in t['segments'])/43) for t in selected])
        scale=scale_for(max(1.,span),key)
        p=EvidencePage(key,title,scale,info,TITLE,start+j);p.first_page=j==0
        for ent in p.entities:
            if ent.get('value','').startswith('REV   '):ent['value']=rev
        p.notes=[rev if v.startswith('REV   ') else v for v in p.notes]
        p.line(157,36,157,269)
        p.text(32,257,'WALL TRACES   /   MIN TO MAX')
        for k,t in enumerate(selected):_detail(p,t,[201,101][k])
        if not selected:
            p.text(32,232,'SEE FULL FACE REGISTER')
            p.text(32,216,'CHECK PROFILES AND EDGES')
            p.text(32,200,'XYZ ENVELOPE')
            from size157 import _gauge
            for i,val in enumerate(info['overall_mm']):
                # A page without wall details uses real envelope sizes for orientation.
                if val/p.s<75 and val>.001:_gauge(p,i+4,XYZ[i]+' TOTAL',val)
        p.text(32,42,'AXIS PATH ONLY   /   CHECK TOOL')
        p.text(163,257,'FEATURES   '+str(j*LIMIT+1)+' - '+str(j*LIMIT+len(cells))+'   /   '+str(len(rows))+'     OTHER FACES   '+str(len(info['review_faces'])))
        data=[]
        for t in cells:
            data.append([t['id'],t['form'],t['axis'],*[p.number(v,4) if v is not None else '-' for v in t['values']],
                         '-' if t['angle'] is None else ('%.3f'%t['angle']).replace('.',',' if key=='DE-M' else '.'),t['state']])
        table(p,'MODEL GEOMETRY   /   VERIFY DESIGN INTENT',['REF','FORM','AX','A','B','LEN','DEG','PATH'],data,[23,40,21,32,32,32,29,34],163,249)
        p.text(163,72,'BORE OR OD    A,B = END DIAMETERS    /    STEP SIDE BY SIGN',2.8)
        p.text(163,59,'SLOT    WIDTH AND PITCH    /    TORUS    MINOR AND MAJOR R',2.8)
        p.text(163,46,'CONE    INCLUDED ANGLE    /    SLOPE    NORMAL TO AXIS',2.8)
        p.items.extend(cells);allpages.append(p)
    info['native_dimensions']=sum(len(p.expected_dims) for p in allpages)
    return allpages,info
