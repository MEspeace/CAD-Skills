"""Experimental free-layout review sheets for a blinded mechanical audit. All coordinates mm unless stated."""
from pathlib import Path
from collections import Counter
import json,os,sys,traceback,hashlib,math,shutil,copy
import numpy as np,ezdxf
from native14 import digest,read,write,backend
from draw190paths import outlines
from model157 import inventory
from audit156 import poly
from startup171 import REF
from ezdxf.enums import TextEntityAlignment
from draw190tangent import classes as tangent_edges
import shapely as sh
CASES=[
('PCN','CN','TRUNNION SUPPORT',0,'remove','number'),
('PISO','ISO','INDEX WHEEL',1,'curve','revision'),
('PEN','EN','SEALED PUMP CAP',2,'hidden','override'),
('PDE','DE','CROSS DRILLED CAM',3,'shift','name'),
('PUK','UK','DRIVE COUPLING',4,'duplicate','revision'),
('PUS','US','GAUGE SHOE',5,'gap','override'),
('PJP','JP','TWIN GUIDE SLIDE',6,'hidden','number'),
('HKC5927','EN','TANGENCY STUDY',7,'tangent','revision'),
('HVU72','UK','PREHEAT COVER',8,'curve','name'),
('HAF481','US','CELL HOLDER',9,'hidden','override'),
('HVU368','ISO','NOZZLE WIPER',10,'remove','revision'),
('HFC401','DE','FORMED SHELL',11,'curve','number'),
('HVU495','JP','CONNECTOR BASE',12,'curve','number')]
def tangencies(body,geo,v):
    # Exclude RG-N seams and Rg1 intervals entirely covered by visible sharp strokes.
    visible=sh.union_all([sh.LineString(a) for a in geo[v['layer']]])
    support=visible.buffer(.001/v['mm_per_unit']);traces=[];witness=[]
    for tag,i,pts,xyz,typ in tangent_edges(body,v):
        if tag!='tangency':continue
        curve=sh.LineString(pts)
        if curve.difference(support).length<.0001/v['mm_per_unit']:continue
        traces.append(pts);witness.append(dict(index=i,kind=typ,starts=xyz[0].tolist(),ends=xyz[-1].tolist()))
    if not traces:raise ValueError('NO_TANGENCY')
    return traces,witness

def frame(i,deg):
    if i==3:
        n=np.array([1.,-1.,1.])/np.sqrt(3)
        u=np.array([1.,1.,0.])/np.sqrt(2)
    else:
        n=np.eye(3)[[2,1,0][i]]
        u=np.eye(3)[0] if i!=2 else -np.eye(3)[2]
    r=math.radians(deg);x=np.cos(r)*u+np.sin(r)*np.cross(n,u)
    return np.array([x,np.cross(n,x),n])

def layout(w,h,arr,third):
    l,r,b,t=25,w-9,47,h-26
    if arr==9:
        # Vertical strip and upper/lower windows with an auxiliary roll.
        return [[l,b,185,t],[185,(t+b)*.56,r,t],[185,b,410,(t+b)*.56],[410,b,r,(t+b)*.56]]
    if arr==10:return [[l,(t+b)/2,201,t],[201,b,439,t],[l,b,201,(t+b)/2],[439,b,r,t]]
    half=(b+t)/2
    u=l+(r-l)*[.5,.53,.47,.58,.4,.5,.46,.54,.49][arr%9]
    if arr%3==2:
        # Horizontal pairs with unequal rows.
        half=b+(t-b)*.42
    boxes=[[l,half,u,t],[u,half,r,t],[l,b,u,half],[u,b,r,half]]
    order=[2,0,3,1] if third else [1,3,0,2]
    return [boxes[i] for i in order]

def source_path(home,key):
    original=key
    return home/'samples'/(original+'.step')

def create(home,idx,paper_mm=None):
    k,reg,name,arr,*_=CASES[idx]
    dest=home/'base'/k
    if (dest/'draft.dxf').exists():
        if digest(source_path(home,k))!=read(dest/'contract.json')['source']:raise ValueError('STALE_SAMPLE')
        return
    dest.mkdir(exist_ok=True,parents=True)
    step=source_path(home,k)
    profile=reg+'-M';third=reg in ('US','JP','UK');f=25.4 if reg=='US' else 1.
    styles=read(REF/'startup171.json')['regional'][profile]
    assert (Path(os.environ['WINDIR'])/'Fonts'/styles['caption']).is_file()
    large=arr not in (7,8)
    w,h=([594,420] if large else [420,297])
    if paper_mm:w,h=paper_mm
    paper={(1189,841):'A0',(841,594):'A1',(594,420):'A2',(420,297):'A3'}[w,h]
    job=dict(profile=profile,name=name,unit='in' if reg=='US' else 'mm',revision='E2',number='ME-'+str(201+arr),paper=[w,h],format=paper,
             angle='third' if third else 'first',source=digest(step),views=[],dimensions=[],texts=[],mm_per_unit=f,standard=styles['basis'],
             scope='GEOMETRY_REVIEW',basis='Explicit metric paper, object-space units, orthographic envelopes and one rotated axonometric. No process data.',
             card=digest(REF/styles['card']))
    body,solids,boxes,box,info=inventory(step)
    job['count']=len(solids)
    if k.startswith('P'):
        source=read(home/'spec'/(k+'.json'))
        assert source['card']==job['card'] and source['display_unit']==job['unit']
        assert np.allclose(source['dimensions_mm'],np.ptp(box,axis=0),rtol=0,atol=.0001)
        job['frozen_inputs_sha256']=digest(home/'spec'/(k+'.json'))
        job['extents_mm']=source['dimensions_mm']
    slots=layout(w,h,arr,third);needs=[]
    for i,slot in enumerate(slots):
        l,b,r,t=slot
        tilt=[8.75,-17.,24.5,-12.8,15.6,27.3,-26.3,-16.4,36.7,32.7,-22.3,14.5,-27.5][arr] if i==3 else (31.7 if arr==9 and i==1 else 0.)
        plane=frame(i,tilt)
        if arr in (7,9):layer=['CHARLIE','NINE','PLANET','ECHO'][i]
        else:layer='V0'+str(i+1)
        hidden=(layer+('-B' if arr in (7,9) else '-HID')) if i!=3 else None
        v=dict(hidden_sequence='CONTINUOUS_DASH',id='V0'+str(i+1),layer=layer,hidden_layer=hidden,frame=plane.tolist(),origin_mm=[0.,0.],scale=1.,mm_per_unit=f,angle_deg=tilt)
        if i==3 and k=='HKC5927':v['tangent_layer']=v['layer']+'-TAN';v['tangent_policy']='ALL_VISIBLE_RG1'
        extents=np.abs(plane[:2])@(box[1]-box[0])
        needs.extend([extents[0]/(r-l-47),extents[1]/(t-b-(44 if i<3 else 26))])
        job['views'].append(v)
    s=next(x for x in [.05,.1,.2,.25,.4,.5,1,2,2.5,4,5,10,20] if x>=max(needs))
    job['scale']=s;K=s/f
    doc=ezdxf.new('R2013',setup=True,units=1 if f>1 else 4);ms=doc.modelspace()
    doc.header['$LTSCALE']=K;doc.header['$MEASUREMENT']=1
    doc.styles.new('LAT190',dxfattribs={'font':styles['caption']})
    doc.linetypes.add('HX190',pattern=[4,3,-1])
    for layer,width in [('BORDER',50),('TEXT',25),('DIM',25),('GUIDES',18),('TITLE',25)]:
        doc.layers.add(layer,color=7,lineweight=width)
    def line(a,b,layer='GUIDES'):ms.add_line(np.array(a)*K,np.array(b)*K,dxfattribs={'layer':layer})
    def text(x,y,txt,size=3.5):
        ms.add_text(txt,height=size*K,dxfattribs=dict(style='LAT190',layer='TEXT')).set_placement((x*K,y*K))
        job['texts'].append(txt)
    ms.add_lwpolyline(np.array([[25,7],[w-9,7],[w-9,h-8],[25,h-8]])*K,close=True,dxfattribs={'layer':'BORDER'})
    for y in (47,h-26):line([25,y],[w-9,y],'BORDER')
    text(31,h-19,'MECHANICAL STUDIO   /   GEOMETRY REVIEW',4.5)
    text(w-147,h-19,'PROJECTION   /   '+job['angle'].upper()+' ANGLE   /   '+paper,3.5)
    title_left=w-281
    for x in (title_left,w-160,w-94,w-53):line([x,7],[x,47],'TITLE')
    line([title_left,27],[w-9,27],'TITLE')
    for x,header,value,h2,value2 in [
        (title_left,'DESCRIPTION',name,'DOCUMENT','LOCAL STUDY   /   HOLD'),
        (w-160,'DRAWING NO.',job['number'],'SCALE',('1:'+f'{s:g}' if s>=1 else f'{1/s:g}:1')),
        (w-94,'PROFILE',profile,'UNITS',job['unit'].upper()),
        (w-53,'REVISION','REV '+job['revision'],'SHEET','1 / 1')]:
        text(x+3,41,header,2.5);text(x+3,31,value,4.2)
        text(x+3,21,h2,2.5);text(x+3,11,value2,3.5)
    text(31,37,'REFERENCE ONLY',3.5)
    text(31,26,str(len(solids))+(' BODY' if len(solids)==1 else ' BODIES')+'   /   4 VIEWS',3.5)
    text(31,15,'NO PROCESS AUTHORITY',3)
    job['title_mm']=[title_left,7,w-9,47]
    doc.dimstyles.new('D190',dxfattribs=dict(dimtxt=3.5*K,dimexe=1.5*K,dimexo=1*K,dimasz=2.5*K,dimgap=.85*K,
        dimlfac=1.,dimtad=1,dimdec=4 if reg=='US' else 2,dimdsep=ord(styles['decimal']),dimzin=8,
        dimscale=1.,dimtxsty='LAT190',dimclrd=256,dimclre=256,dimclrt=256,dimlwd=-1,dimlwe=-1))
    def dim(id,view,p,q,base,axis):
        p,q,base=[np.asarray(x,float) for x in (p,q,base)]
        # Compare text length in paper coordinates before rendering. Small spans
        # require the native text point outside both witness lines.
        value=abs(q[axis]-p[axis])/f;chars=len(f"{value:.{4 if reg=='US' else 2}f}".rstrip('0').rstrip('.'))
        location=None
        if value/K < chars*2.8+3.:
            at=base.copy()
            at[axis]=max(p[axis],q[axis])+(10.+1.5*chars)*s
            at[1-axis]+=3.5*s
            location=at/f
        d=ms.add_linear_dim(base=base/f,p1=p/f,p2=q/f,location=location,angle=90*axis,dimstyle='D190',text='<>',dxfattribs=dict(layer='DIM'));d.render()
        job['dimensions'].append(dict(id=id,mm=abs(q[axis]-p[axis]),handle=d.dimension.dxf.handle,kind='linear',factor=1,
                                     p1_mm=p.tolist(),p2_mm=q.tolist(),axis_deg=90*axis,view=view))
    events={}
    for i,(v,(l,b,r,t)) in enumerate(zip(job['views'],slots)):
        n=v['id'];center=np.array([(r+l)/2+3,(t+b)/2])
        a=np.asarray(v['frame']);v['origin_mm']=(center*s-a[:2]@box.mean(0)).tolist()
        text(l+6,t-9,['01   FRONT','02   TOP'+('   /   ROLL '+str(v['angle_deg'])+' DEG' if i==1 and v['angle_deg'] else ''),'03   RIGHT','04   AXONOMETRIC   /   ROLL '+str(v['angle_deg'])+' DEG'][i],3)
        events[n]=[];geo=outlines(body,v,events=events[n])
        if v.get('tangent_layer'):
            geo[v['tangent_layer']],events[n+'_G1']=tangencies(body,geo,v)
        for key,rows in geo.items():
            hidden=key==v['hidden_layer']
            doc.layers.add(key,color=7,linetype='HX190' if hidden else 'Continuous',lineweight=13 if key==v.get('tangent_layer') else 18 if hidden else 35)
            for p in rows:
                if np.min(p/K-[l,b])<-.002 or np.min([r,t]-p/K)<-.002:raise ValueError('VIEW_OVERFLOW')
                if len(p)==2:ms.add_line(*p,dxfattribs={'layer':key})
                else:ms.add_lwpolyline(p,dxfattribs={'layer':key,'flags':128 if hidden else 0})
        v['clip_mm']=[l,b,r,t]
        if i==0:
            p,q=box[:,:2]+v['origin_mm'];x,y=p;X,Y=q
            dim('X',n,[x,y],[X,y],[x,y-11*s],0)
            dim('Y',n,[x,y],[x,Y],[x-12*s,y],1)
        elif i==2:
            x,y=np.asarray(v['origin_mm'])+[-box[1,2],box[0,1]];X=x+box[1,2]-box[0,2]
            dim('Z',n,[x,y],[X,y],[x,y-11*s],0)
    write(dest/'projection-log.json',events)
    write(dest/'contract.json',job)
    write(dest/'native-plan.json',dict(paper=[w,h],frames=[],rows=[],scale=K,widths=[],table=[0,0],census180=True))
    doc.saveas(dest/'draft.dxf')
    print('DRAFT',k,job['count'],info['faces'],s,len(ms),flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1])
    rc=0
    for i in sys.argv[2:]:
        try:create(h,int(i))
        except Exception:traceback.print_exc();rc=1
    raise SystemExit(rc)
