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
CASES=[
('GFC2864','CN','T SLOT JOINT',0,'remove','number'),
('GAF21','US','MOTOR SHIELD',1,'extra','override'),
('GVU51','JP','CHAIN ANCHOR',2,'shift','revision'),
('GKC5931','EN','ANGLED TERMINAL',3,'duplicate','name'),
('GVU111','DE','SHEET STOP',4,'hidden','override'),
('GFC670','ISO','SPROCKET 16T',5,'gap','number'),
('GVU453','UK','TURBO DUCT',6,'remove','override'),
('NEW01','CN','LIFTING YOKE',7,'shift','override'),
('NEW02','ISO','ROLLER CARRIAGE',8,'duplicate','number'),('GVC210','CN','ELECTRONIC PANEL',7,'shift','override'),
('GUM177','EN','MODULE 2242-A',9,'remove','number'),('GVH1','UK','VENTED PCB COVER',10,'duplicate','revision'),
('GVU453R','UK','TURBO DUCT',6,'remove','override'),
('GVU51R','JP','CHAIN ANCHOR',2,'shift','revision'),('GVC210R','CN','ELECTRONIC PANEL',7,'shift','override')]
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
    l,r,b,t=25,w-9,31,h-26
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
    original=key.removesuffix('R')
    return home/'samples'/(original+'.step')

def create(home,idx):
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
    # Explicit paper allocation for each fixture, including archived A3 pilot runs.
    large=arr not in (0,2,4,7) or k.endswith('R')
    w,h=([594,420] if large else [420,297])
    paper='A3' if w==420 else 'A2'
    job=dict(profile=profile,name=name,unit='in' if reg=='US' else 'mm',revision='C1',number='MD-'+str(101+arr),paper=[w,h],format=paper,
             angle='third' if third else 'first',source=digest(step),views=[],dimensions=[],texts=[],mm_per_unit=f,standard=styles['basis'],
             scope='GEOMETRY_REVIEW',basis='Explicit metric paper, object-space units, orthographic envelopes and one rotated axonometric. No process data.',
             card=digest(REF/styles['card']))
    body,solids,boxes,box,info=inventory(step)
    job['count']=len(solids)
    slots=layout(w,h,arr,third);needs=[]
    for i,slot in enumerate(slots):
        l,b,r,t=slot
        tilt=[16.25,-32.,41.5,-8.6,22.6,6.8,-18.3,28.7,-24.6,32.7,23.5][arr] if i==3 else (31.7 if arr==9 and i==1 else 0.)
        plane=frame(i,tilt)
        if arr in (7,9):layer=['CHARLIE','NINE','PLANET','ECHO'][i]
        else:layer='V0'+str(i+1)
        hidden=(layer+('-B' if arr in (7,9) else '-HID')) if i!=3 else None
        v=dict(id='V0'+str(i+1),layer=layer,hidden_layer=hidden,frame=plane.tolist(),origin_mm=[0.,0.],scale=1.,mm_per_unit=f,angle_deg=tilt)
        extents=np.abs(plane[:2])@(box[1]-box[0])
        needs.extend([extents[0]/(r-l-54),extents[1]/(t-b-48)])
        job['views'].append(v)
    s=next(x for x in [.05,.1,.2,.25,.4,.5,1,2,2.5,4,5,10,20] if x>=max(needs))
    job['scale']=s;K=s/f
    doc=ezdxf.new('R2013',setup=True,units=1 if f>1 else 4);ms=doc.modelspace()
    doc.header['$LTSCALE']=K;doc.header['$MEASUREMENT']=1
    doc.styles.new('LAT190',dxfattribs={'font':styles['caption']})
    doc.linetypes.add('HX190',pattern=[4,3,-1])
    for layer,width in [('BORDER',50),('TEXT',25),('DIM',25),('GUIDES',18)]:
        doc.layers.add(layer,color=7,lineweight=width)
    def line(a,b,layer='GUIDES'):ms.add_line(np.array(a)*K,np.array(b)*K,dxfattribs={'layer':layer})
    def text(x,y,txt,size=3.5):
        ms.add_text(txt,height=size*K,dxfattribs=dict(style='LAT190',layer='TEXT')).set_placement((x*K,y*K))
        job['texts'].append(txt)
    ms.add_lwpolyline(np.array([[25,7],[w-9,7],[w-9,h-8],[25,h-8]])*K,close=True,dxfattribs={'layer':'BORDER'})
    for y in (31,h-26):line([25,y],[w-9,y],'BORDER')
    text(31,h-19,name,5);text(w-179,h-19,job['number'],4);text(w-110,h-19,'REV '+job['revision'],4)
    text(w-63,h-19,profile+' / '+paper,4)
    text(31,20,'GEOMETRY REVIEW  /  NOT FOR RELEASE')
    text(31,11,'MODEL UNITS '+job['unit'].upper()+'   /   '+job['angle'].upper()+' ANGLE')
    text(w-171,20,'SCALE '+(f'1:{s:g}' if s>=1 else f'{1/s:g}:1'))
    text(w-171,11,'NATIVE DIMENSIONS   /   '+str(len(solids))+(' BODY' if len(solids)==1 else ' BODIES'))
    text(w-67,20,'SHEET 1 / 1');text(w-67,11,'HOLD')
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
        for key,rows in geo.items():
            hidden=key==v['hidden_layer']
            doc.layers.add(key,color=7,linetype='HX190' if hidden else 'Continuous',lineweight=18 if hidden else 35)
            for p in rows:
                if len(p)==2:ms.add_line(*p,dxfattribs={'layer':key})
                else:ms.add_lwpolyline(p,dxfattribs={'layer':key})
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
