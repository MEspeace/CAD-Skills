"""Enlarge thin true faces intact. Repeated dimensions are not added."""
from native14 import read,digest
from draft154 import save
from draft_sheet import Page
from draft_sources import require
from detail158 import export
from layout158 import choose
from incline163 import load
from axisview163 import support
from axischeck163 import support as audit_support,trace_at,compare
from draft_check import check_page
from audit156 import poly,on
import numpy as np,shapely as sh,ezdxf
from legibility157 import analyze


def verify(step,case):
    task=read(case/'request.json');t=task['target']
    root=case/'detail';n=root/'native';d=ezdxf.readfile(n/'readback.dxf')
    f=25.4 if task['profile']=='US-M' else 1.;s=d.header['$LTSCALE']*f
    require(d.units==(1 if f>1 else 4) and s<t['scale'] and task['sha256']==digest(step),'SCALE_OR_SOURCE')
    face=audit_support(t,load(step)[1][t['body']-1])
    ref=trace_at(face,np.array(t['faceframe']))
    pts=np.vstack([np.array(p.coords) for p in ref])
    offset=np.array([220,153])*s-(pts.max(0)+pts.min(0))/2
    require(min(np.ptp(pts,0))/s>15,'STILL_THIN')
    actual=[sh.LineString(poly(e)*f-offset) for e in d.modelspace() if e.dxf.layer=='V01' and on(d,e)]
    require(len(ref)==len(actual) and not d.modelspace().query('DIMENSION'),'DETAIL_COUNT')
    compare(sh.MultiLineString(ref),sh.MultiLineString(actual),'DETAIL',.0018)
    check_page(n,read(root/'proof.json'),True)
    require(not analyze(root)['flags'],'DETAIL_PAPER')
    ck=read(root/'checks.json')
    for key,file in [('dwg','sheet.dwg'),('pdf','sheet.pdf'),('readback','readback.dxf')]:
        require(ck[key+'_hash']==digest(n/file),'DETAIL_CHANGED')
    return dict(paths=len(actual),scale=s,approved=False)


def add(step,case,dll):
    task=read(case/'request.json');t=task['target'];key=task['profile']
    require(t['view']!='RING','NEED_LOCAL_MAP')
    view=support(load(step)[1][t['body']-1],t)
    w,h=np.ptp(np.vstack(view['paths']),axis=0)
    s=choose(max(w/318,h/157),key)
    require(s<t['scale'],'NEED_LARGER_FORMAT')
    p=Page(key,task['sample'],s,dict(sha256=digest(step)),'FACE DETAIL',1)
    for e in p.entities:
        if e.get('value')=='REV   1.5.4':e['value']='REV   1.6.3'
    p.notes=['REV   1.6.3' if v=='REV   1.5.4' else v for v in p.notes]
    p.text(32,255,'TRUE FACE   /   '+t['id']+'    BODY  '+str(t['body']),3.5)
    p.text(32,46,'SAME LOCAL FRAME    /    SEE PARENT FOR DIMENSIONS')
    p.locate(view,[220,153])
    export(p,case/'detail',dll)
    result=verify(step,case)
    save(case/'detail/audit.json',result);return result
