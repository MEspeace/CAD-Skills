"""Model-first evidence sheet adapter for the offset-section workspace. Metric coordinates, native display units."""
from pathlib import Path
import numpy as np,math,re
from native14 import read,digest,write,backend

def require(ok,why):
    if not ok:raise ValueError('SHEET180_'+why)
def freeze(step,route,profile,projection,name,rev='B2',note='CHECK FIT BEFORE RELEASE'):
    from model157 import inventory,decode,bounds
    from draft_sheet import scale_for
    require(profile in [x+'-M' for x in 'CN ISO EN DE UK US JP'.split()] and projection in ('first','third'),'PROFILE')
    for v in [name,rev,note]:require(re.fullmatch(r'[A-Z0-9][ A-Z0-9._/-]{0,38}',v),'TEXT')
    src=inventory(Path(step));frame,legs=decode(src,route)
    w,h,d=np.ptp(bounds(src[3],frame),axis=0)
    return dict(name=name,profile=profile,angle=projection,revision=rev,count=len(src[1]),route=route,
        unit='in' if profile=='US-M' else 'mm',scale=scale_for(max(.25,w/94,h/56,d/56),profile),format='A3',sheet=1,
        purpose='Review nominal geometry and request fit checks only. No machining, joining, material, process or release instruction is authorized.',
        note=note,template='OFFSET-180',binding='left',style='A3-REVIEW',scope='GEOMETRY_REVIEW_ONLY')
def generate(step,job,out):
    from model157 import inventory,views
    from sheet157 import main_page
    step=Path(step);out=Path(out)
    require(freeze(step,job['route'],job['profile'],job['angle'],job['name'],job['revision'],job['note'])==job,'LOCK')
    src=inventory(step);v=views(src,job['route'])
    page=main_page(step,job['profile'],job['name'],src,job['route'],v,job['angle'])
    require(abs(page.s-job['scale'])<1.e-10,'SCALE')
    for ent in page.entities:
        text=ent.get('value','')
        if text.startswith('REV   '):ent['value']='REV   '+job['revision']
        elif text.startswith('REFERENCE ONLY'):ent['value']='REVIEW ONLY    /    NO RELEASE'
        elif text in ('BODY INDEX ON SHEET 2','SEE SIZE SHEETS'):ent['value']=job['note']
    page.build(out);require(digest(step)==job['route']['source'],'SOURCE_CHANGED')
    write(out/'model-plan.json',dict(page.native,census180=True))
    return page
def publish_review(step,contract,out,dll):
    job=read(contract);out=Path(out)
    generate(step,job,out)
    backend(out/'draft.dxf',out/'native',read(out/'model-plan.json'),dll)
    return {'status':'PENDING_AUDIT','approved':False}
