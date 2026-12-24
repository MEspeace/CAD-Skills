"""Native, controlled new samples. The producer is never imported by the review service."""
import hashlib,sys,os,json,traceback,copy,shutil
from pathlib import Path
import numpy as np,ezdxf
from native14 import read,write,digest,backend
from sheet180 import freeze,generate
from audit156 import poly
CASES=[
('FFC394','REAR RIM','CN','drop','rev'),
('FAF23','LIGHT RING','US','duplicate','body'),
('FFC695','DRIVE SPROCKET','ISO','gap','title'),
('FFC302','JUMPER CAP','JP','cut','angle'),
('FVU300','FRAME CORNER','DE','dash','rev'),
('FVH237','FLASH PACKAGE','UK','shift','units'),
('FKC1634','TERMINAL BLOCK','EN','replace','title'),
('FVU209','REAR HANDLE','CN','fill','semantic')]
def mutate(doc,recipe,job,kind):
    m=doc.modelspace();unit=25.4 if doc.units==1 else 1.
    def label(old,new):
        e,=[e for e in m.query('TEXT') if old(e.dxf.text)]
        s=e.dxf.text;e.dxf.text=new
        return dict(handle=e.dxf.handle,before=s,after=new)
    if kind=='rev':return label(lambda s:s.startswith('REV   '),'REV   R8')
    if kind=='title':return label(lambda s:s==job['name'],'SPARE BLOCK')
    if kind=='body':return label(lambda s:' BODY / ' in s,str(job['count']+1)+' BODY / 3 CUT LEGS')
    if kind=='angle':return label(lambda s:s.endswith(' ANGLE'),'FIRST ANGLE' if job['angle']=='third' else 'THIRD ANGLE')
    if kind=='units':return label(lambda s:s==job['profile']+'    /    MM',job['profile']+'    /    IN')
    if kind=='semantic':return label(lambda s:s==job['note'],'REAM BORES BEFORE ASSEMBLY')
    if kind=='fill':
        e=list(m.query('HATCH'))[0];a=e.dxf.handle;m.delete_entity(e);return dict(handle=a)
    if kind=='override':
        e=list(m.query('DIMENSION'))[0];e.dxf.text='999';e.render();return dict(handle=e.dxf.handle)
    def ok(e):
        if e.dxftype() not in ('LINE','LWPOLYLINE'):return False
        l=e.dxf.layer
        if kind=='cut':return l=='V04-CUT'
        if kind=='dash':return l in ('V01-HID','V02-HID','V03-HID')
        if kind in ('gap','reverse') and e.dxftype()!='LINE':return False
        return l in ('V01','V02','V03')
    def length(e):return float(np.linalg.norm(np.diff(poly(e),axis=0),axis=1).sum()*unit)
    pool=sorted([e for e in m if ok(e)],key=length,reverse=True)
    if not pool and kind=='reverse':pool=[e for e in m if e.dxftype()=='LWPOLYLINE' and e.dxf.layer in ('V01','V02','V03')]
    e=pool[0];meta=dict(handle=e.dxf.handle,layer=e.dxf.layer,length=length(e))
    if kind in ('cut','drop','dash'):m.delete_entity(e)
    elif kind=='gap':
        if length(e)<.3:raise ValueError('short segment')
        e.dxf.end+=(e.dxf.start-e.dxf.end).normalize(.147/unit)
    elif kind=='duplicate':m.add_entity(e.copy())
    elif kind=='shift':e.translate(.35/unit,0,0)
    elif kind=='replace':
        other=next(t for t in pool[1:] if t.dxf.layer==e.dxf.layer and abs(length(t)-length(e))>.001)
        m.delete_entity(e);m.add_entity(other.copy())
    elif kind=='reverse':
        if e.dxftype()=='LINE':e.dxf.end,e.dxf.start=e.dxf.start,e.dxf.end
        else:e.set_points(e.get_points()[::-1])
    else:raise ValueError(kind)
    return meta
def make(h,i,phase):
    k,title,region,err,second=CASES[i]
    route=read(h/'pre'/(k+'_0_3.json'))
    if not route['ok']:raise ValueError('preflight rejected')
    step=h/'samples'/(k+'.step');base=h/'producer'/k
    if not base.exists():
        job=freeze(step,route['route'],region+'-M','third' if region in ('US','UK','JP') else 'first',title)
        p=h/'contracts'/(k+'.json');p.parent.mkdir(exist_ok=True)
        if not p.exists():write(p,job)
        generate(step,job,base)
    job=read(h/'contracts'/(k+'.json'))
    plan=read(base/'model-plan.json')
    label=hashlib.sha256(('blind18-'+k+'/'+str(phase)).encode()).hexdigest()[:8].upper()
    loc=h/'raw'/label
    if (loc/'ready.json').exists():return
    loc.mkdir(parents=True,exist_ok=True)
    controls=[[],[err,second],['reverse'] if i%2==0 else ['override']]
    doc=ezdxf.readfile(base/'draft.dxf')
    changes={kind:mutate(doc,plan,job,kind) for kind in controls[phase]}
    doc.saveas(loc/'draft.dxf')
    backend(loc/'draft.dxf',loc/'native',plan,h/'bin/CadReview14.dll')
    truth=h/'truth'/(label+'.json');truth.parent.mkdir(exist_ok=True)
    write(truth,dict(k=k,phase=phase,changes=changes))
    write(loc/'ready.json',dict(k=k))
    print('DONE',label,k,phase,flush=True)

if __name__=='__main__':
    h=Path(sys.argv[1])
    for phase in (1,0,2):
        for i in [int(z) for z in sys.argv[2:]] or range(len(CASES)):
            try:make(h,i,phase)
            except Exception:print('ERROR',i,phase,flush=True);traceback.print_exc()
