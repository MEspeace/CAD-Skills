"""Independent CAD and STEP checks. Does not import the plate geometry or sheet writer."""
from collections import Counter
from pathlib import Path
import math,re,json
import numpy as np,shapely as sh,ezdxf
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
from OCP.gp import gp_Pnt
import shapely.affinity
from native14 import digest,read
from draft_check import native_dimensions,extra_geometry,plotted
from draft_sources import projection
from intent_marks import dims
from legibility157 import analyze
from repair_views import uncovered
from audit156 import on,poly
from sizecheck157 import verify_table
from oracle157 import _scene,view


def demand(test,code):
    if not test:raise ValueError('CHECK161_'+code)


def probe(req,step):
    solids,boxes,_=_scene(str(step.resolve()),digest(step))
    L,W,T=req['stock_mm']
    demand(len(solids)==1 and np.max(abs(boxes[0]-[[0,0,0],[L,W,T]]))<.00001,'STOCK')
    solid=solids[0];volume=L*W*T;checks=0
    tool=BRepClass3d_SolidClassifier(solid)
    def test(x,y,z,present):
        nonlocal checks
        tool.Perform(gp_Pnt(x,y,z),1e-7)
        demand(tool.State()==(TopAbs_IN if present else TopAbs_OUT),'SOLID_CLASSIFICATION')
        checks+=1
    for f in req['features']:
        x,y,a,b,k,d=[f[z] for z in ('x','y','a','b','kind','depth')]
        if k in ('corner','notch'):
            volume-=a*b*T
            for dx,dy in ((.1,.1),(.9,.9),(.9,.1),(.1,.9)):
                for z in (.1,.9):test(x+a*dx,y+b*dy,T*z,False)
        elif k in ('through','blind'):
            volume-=math.pi*a*a*d/4
            for z in (.05,.95):
                test(x,y,T-z*d,False);test(x+.48*a,y,T-z*d,False)
            if k=='blind':test(x,y,(T-d)/2,True)
        elif k=='counterbore':
            volume-=math.pi*(a*a*T+(b*b-a*a)*d)/4
            test(x,y,T*.01,False);test(x,y,T*.99,False)
            test(x+(a+b)/4,y,T-d*.5,False);test(x+(a+b)/4,y,(T-d)*.5,True)
        elif k in ('slot_x','slot_y'):
            volume-=(b*(a-b)+math.pi*b*b/4)*T
            for delta in (-.48*a,0,.48*a):
                for z in (.1,.9):test(x+(delta if k=='slot_x' else 0),y+(delta if k=='slot_y' else 0),T*z,False)
        else:raise ValueError('UNKNOWN_FEATURE')
    gp=GProp_GProps();BRepGProp.VolumeProperties_s(solid,gp,1e-9,True,False)
    demand(abs(gp.Mass()-volume)<max(.0001,volume*1.e-8),'VOLUME')
    return solid,dict(model_mm3=gp.Mass(),analytic_mm3=volume,solid_samples=checks)


def numbers(req,doc,raw,f):
    tables=[a for a in raw if a['kind']=='TABLE']
    demand(len(tables)==1,'TABLE_COUNT')
    rows=tables[0]['rows']
    verify_table(doc,rows)
    demand(rows[1]==['REF','TYPE','X','Y','A','B','Z'] and len(rows)==len(req['features'])+2,'TABLE_ROWS')
    codes={'through':'THRU','blind':'BLIND','counterbore':'CB','slot_x':'S-X','slot_y':'S-Y','corner':'STEP','notch':'EDGE'}
    flags=[];checked=0
    for actual,feature in zip(rows[2:],req['features']):
        demand(len(actual)==7 and actual[:2]==[feature['id'],codes[feature['kind']]],'FEATURE_IDENTITY')
        for name,value in zip(['x','y','a','b','depth'],actual[2:]):
            target=feature[name]
            if target is None:
                demand(value=='-','EMPTY_CELL')
                continue
            checked+=1
            sep=',' if req['profile']=='DE-M' else '.'
            demand(re.fullmatch('[0-9]+(?:'+re.escape(sep)+'[0-9]+)?',value),'CELL_VALUE')
            delta=abs(float(value.replace(',','.'))*f-target)
            demand(delta<=f*(.0000051 if f>1 else .000051),'STALE_CELL')
            if delta>1.e-7:flags.append([feature['id'],name,value,target])
    return checked,flags


def coords(entity,unit,origin):
    if entity.dxftype() in ('CIRCLE','ARC'):
        c=np.array(entity.dxf.center)[:2]*unit-origin
        r=entity.dxf.radius*unit
        if entity.dxftype()=='CIRCLE':a,b=0,360
        else:
            a,b=entity.dxf.start_angle,entity.dxf.end_angle
            if b<a:b+=360.
        demand(np.linalg.norm(np.array(entity.dxf.extrusion)-[0,0,1])<1.e-8,'ARC_ORIENTATION')
        angles=np.deg2rad(np.linspace(a,b,int(max(40,math.ceil((b-a)*2)))+1))
        return c+np.c_[np.cos(angles),np.sin(angles)]*r
    return poly(entity)*unit-origin


def check(req,step,doc,raw):
    key=req['profile'];first=req['projection']=='first'
    unit=25.4 if key=='US-M' else 1.
    demand(doc.units==(1 if unit>1 else 4),'UNITS')
    scale=doc.header['$LTSCALE']*unit
    demand(.01<scale<1000,'SCALE')
    solid,report=probe(req,step)
    L,W,T=req['stock_mm']
    origins=np.array([[170,175],[170,77],[47,175]] if first else [[135,122],[135,219],[257,122]])*scale
    origins-=np.array([[L,W],[L,-T],[-T,W]])*.5
    frames=np.array([np.eye(3),[[1,0,0],[0,0,-1],[0,1,0]],[[0,0,-1],[0,1,0],[1,0,0]]])
    texts=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e)]
    demand([t for t in texts if t.startswith('REV   ')] in (['REV   1.6.1'],['REV   1.7.0']) and any(t.startswith('SOURCE   '+digest(step)[:12].upper()) for t in texts),'SOURCE')
    demand(any(t.startswith(('FIRST' if first else 'THIRD')+' ANGLE') for t in texts)
            and any(t.startswith(key+'   /') for t in texts),'PROJECTION')
    for row in req['features']:demand(texts.count(row['id'])==1,'MISSING_FEATURE_LABEL')
    circles=[];arcs=[];views=[];data=[]
    for index,frame in enumerate(frames):
        layer='V%02d'%(index+1);ink=[];hidden=[]
        for entity in doc.modelspace():
            if entity.dxf.layer not in (layer,layer+'-HID'):continue
            demand(on(doc,entity) and entity.dxf.linetype=='BYLAYER','HIDDEN_ENTITY')
            origin=origins[index]
            if entity.dxftype() in ('CIRCLE','ARC'):
                demand(index==0,'ROUND_ENTITY_ON_EDGE')
                c=np.array(entity.dxf.center)[:2]*unit-origin
                record=[*c,entity.dxf.radius*unit*2]
                if entity.dxftype()=='CIRCLE':circles.append(record)
                else:arcs.append(record)
            chain=sh.LineString(coords(entity,unit,origin))
            if entity.dxf.layer==layer:ink.append(chain)
            else:hidden.append(chain)
        seen=sh.union_all(ink);dashed=sh.union_all(hidden)
        demand(seen.length>0 and abs(seen.length-sum(a.length for a in ink))<.00002,'DUPLICATE_OR_EMPTY')
        demand(abs(dashed.length-sum(a.length for a in hidden))<.00002,'DUPLICATE_HIDDEN')
        vis=view(step,frame,seen)
        ref_hidden=projection(solid,frame[2],frame[0],hidden=True)
        ref_ink=projection(solid,frame[2],frame[0])
        target=sh.union_all(uncovered(ref_hidden,ref_ink,.003)) if not ref_hidden.is_empty else sh.LineString()
        missing=target.difference(dashed.buffer(.015)).length
        extra=dashed.difference(target.buffer(.015)).length
        demand(max(missing,extra)<.0001,'HIDDEN_STROKES')
        views.append(dict(visible=len(ink),hidden=len(hidden),missing_mm=vis['missing_mm'],extra_mm=vis['extra_mm'],
                        hidden_missing_mm=missing,hidden_extra_mm=extra))
        data.append(sh.affinity.translate(seen,xoff=origin[0],yoff=origin[1]))
    for row in req['features']:
        k,x,y,a,b=[row[t] for t in ['kind','x','y','a','b']]
        expected=[]
        if k in ('through','blind','counterbore'):
            expected=[(circles,[x,y,a])]
            if k=='counterbore':expected.append((circles,[x,y,b]))
        elif k in ('slot_x','slot_y'):
            for sign in (-1,1):
                d=sign*(a-b)/2
                expected.append((arcs,[x+(d if k=='slot_x' else 0),y+(d if k=='slot_y' else 0),b]))
        for found,wanted in expected:
            match=[i for i,t in enumerate(found) if np.linalg.norm(np.subtract(t,wanted))<.00001]
            demand(len(match)==1,'CENTER_OR_DIAMETER');found.pop(match[0])
    demand(not circles and not arcs,'EXTRA_CUT')
    marks=dims(doc,unit)
    demand(len(marks)==3,'DIMENSION_COUNT')
    for span,axis,j in [(L,0,0),(W,1,0),(T,0,2)]:
        demand(any(m['axis']==axis and abs(m['amount']-span)<.00001 and
                all(sh.Point(m[n]).distance(data[j])<.00001 for n in ['a','b']) for m in marks),'SIZE_OR_DATUM')
    cells,rounding=numbers(req,doc,raw,unit)
    report.update(profile=key,projection=req['projection'],views=views,dimensions=len(marks),cells=cells,rounding=rounding)
    return report


def audit(req,folder):
    root=Path(folder);page=root/'page';n=page/'native';step=root/'plate.step'
    doc=ezdxf.readfile(n/'readback.dxf');raw=read(n/'measured.json')
    report=check(req,step,doc,raw)
    proof=read(page/'proof.json');extra_geometry(proof,doc)
    native_dimensions(proof,doc,raw)
    paper=analyze(page)
    demand(not paper['flags'],'READABILITY '+str(paper['flags']))
    plot=plotted(n/'sheet.pdf',proof)
    demand(not plot['failures'],'PLOT '+str(plot['examples'][:2]))
    report.update(status='REVIEW',approved=False,paper=paper,plot=plot,dwg_sha256=digest(n/'sheet.dwg'),pdf_sha256=digest(n/'sheet.pdf'),
                dxf_sha256=digest(n/'readback.dxf'),step_sha256=digest(step))
    return report
