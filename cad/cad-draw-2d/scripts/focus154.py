"""Magnify a previously verified section while retaining source identities and open trim edges."""
from pathlib import Path
import argparse,numpy as np,shapely as sh
from draft_sheet import Page,scale_for
from draft_sources import paths,compare,require
from draft153 import save
from draft_check import check_page
from native14 import read,digest,backend

def clipped(view,lo,hi):
    a=[];tags=[];witness=[]
    frame=sh.box(*lo,*hi)
    for idx,(name,g) in enumerate(zip(view['tags'],view['paths'],strict=True)):
        wire=sh.LineString(g)
        first=wire.intersection(frame)
        if first.length<.00001:continue
        second=sh.clip_by_rect(wire,*lo,*hi)
        proof=compare(first,second,.0001,'CLIP '+name)
        p=paths(second)
        a.extend(p);tags+=[name]*len(p);witness.append(dict(source=idx,tag=name,**proof))
    require(a,'EMPTY_CLIP')
    return dict(name='LOCAL SECTION',paths=a,tags=tags,proof=dict(window_mm=[lo,hi],references=witness,source_plane=view['proof']))

def feature(page,placed,points,axis):
    a,b=np.array(points)+placed['origin'];base=(a+b)*.5
    base[1-axis]=placed['bounds'][1,1-axis]+page.s*13
    page.add('linear',p=a.tolist(),q=b.tolist(),base=base.tolist(),angle=90*axis)
    page.expected_dims.append(dict(view=placed['layer'],axis=axis,mm=abs(b[axis]-a[axis]),base=base,points=[a,b],role='feature'))

def make(folder,key,title,out,dll):
    folder=Path(folder);out=Path(out)
    r=read(folder/'register.json');status=read(folder/'status.json')
    require(status['status']=='NATIVE_REVIEW','SOURCE_NOT_CHECKED')
    seam=bool(r['seams']);mode='WATER BARRIER' if seam else 'ANCHORS'
    page=next(p for p in status['pages'] if p['mode']==mode)
    path=folder/str(page['page'])
    f=path/'proof.json';plan=read(f);src=plan['views'][0]
    require(check_page(path/'native',plan,True)['total']==page['entities'],'SOURCE_RECHECK')
    require(plan['source']==r['files'][0]['sha256'],'SOURCE_CHANGE')
    if seam:
        q=r['seams'][0];keys=[q['a'],q['b']]
    else:
        q=min((a for a in r['anchors'] if a['host'] and a['bar_gap_mm'] is not None),key=lambda a:a['bar_gap_mm'])
        keys=[q['id']]
    groups=[np.vstack([points for t,points in zip(src['tags'],src['paths']) if t.split('-')[0]==i]) for i in keys]
    if seam:
        require(q['axis']=='X' and src['proof']['axis']==1,'USE_ORTHOGONAL_DETAIL')
        g,h=sorted(groups,key=lambda g:np.mean(g[:,0]))
        a=g[np.lexsort((g[:,1],g[:,0]))[-1]];b=h[np.lexsort((h[:,1],h[:,0]))[0]]
        require(abs(a[1]-b[1])<.0001,'OFFSET_SHEETS')
        ref=q['distance_mm'] if q['finding']=='OPEN GAP' else q['lap_span_mm']
        require(ref is not None and ref>0 and abs(abs(a[0]-b[0])-ref)<.0001,'LOCAL_SEAM_VARIATION')
        mid=(a+b)/2;span=np.array([max(24.,abs(a[0]-b[0])+30.),38.])
        detail='SEAM SECTION';axis=0
    else:
        g=groups[0];require(q['axis']=='Z' and src['proof']['axis']!=2,'VERTICAL_SECTION_REQUIRED')
        a=g[np.lexsort((-g[:,0],g[:,1]))[0]];b=g[np.lexsort((g[:,0],g[:,1]))[-1]]
        require(abs(b[1]-a[1]-q['host_span_mm'])<.0001,'DIFFERENT_ANCHOR_SPAN')
        mid=(g.min(0)+g.max(0))*.5;span=np.ptp(g,axis=0)+[250,70]
        detail='ANCHOR DETAIL';axis=1
    v=clipped(src,mid-span/2,mid+span/2)
    s=scale_for(max(span/[209.,142.]),key)
    p=Page(key,title,s,dict(sha256=plan['source']),detail,1)
    p.line(281,36,281,269);p.text(32,256,'SECTION   /   '+', '.join(keys)+'    LOCAL VIEW')
    loc=p.locate(v,[148,153]);feature(p,loc,[a,b],axis)
    notes=['SOURCE CUT   '+str(page['page']),'VIEW UNITS   '+p.unit.upper()]
    if seam:notes+=['SEAM   '+q['finding'],'LAP BASIS    '+p.number(q['required_mm']),'GAP    '+p.number(q['distance_mm']),'CHECK RETURN AND SEAL']
    else:notes+=['HOST    '+q['host'],'NEAREST BAR   '+q['bar'],'3D GAP   '+p.number(q['bar_gap_mm'],5),'SPAN IS NOT CAPACITY']
    for i,n in enumerate(notes):p.text(291,243-22*i,n,3.)
    p.text(32,49,'CROP LIMITS OPEN    /    MEASURED GEOMETRY ONLY')
    p.items=[q];p.routes.append(dict(reference_sha256=digest(f),basis=mode))
    spec=p.build(out);save(out/'proof.json',spec)
    pp=read(out/'proof.json');check_page(out,pp,False)
    backend(out/'draft.dxf',out/'native',spec['native'],dll)
    c=check_page(out/'native',pp,True)
    save(out/'checks.json',dict(native=c,dwg_hash=digest(out/'native/sheet.dwg'),pdf_hash=digest(out/'native/sheet.pdf')))
    return c['total']

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('survey',type=Path)
    parser.add_argument('--out',type=Path,required=True);parser.add_argument('--profile',required=True)
    parser.add_argument('--title',default='NODE DETAIL');parser.add_argument('--dll',type=Path,required=True)
    x=parser.parse_args();print('NATIVE_REVIEW',make(x.survey,x.profile,x.title,x.out,x.dll))
