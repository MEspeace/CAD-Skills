"""Sequential, overlapping enlargement when an elongated view cannot fit an A3.
Unlike a broken shaft, every station is retained and registration overlaps are explicit."""
import math
from collections import defaultdict
import ezdxf,numpy as np,shapely as sh
from draft_sheet import ratio
from draft_sources import require
from audit156 import on,poly
from audit158 import same,read_fill
from native14 import read,digest
from reading157 import validated_master
from draft154 import save
from layout158 import page,axes,add_axes
from focus158 import clip
from detail158 import export
from draft_check import check_page
from legibility157 import analyze

NAMES=['FRONT','TOP','RIGHT','A-A']


def divide(b):
    span=b[1]-b[0];k=int(np.argmax(span));width,thin=span[k],span[1-k]
    for sc in [8,6,5,4,3,2.5,2,1.5,1,.5,1/3,.25,.2,.1,.05,.02,.01]:
        if thin/sc<17.5:continue
        length=329 if k==0 else 170
        n=max(2,math.ceil((width/sc-8)/(length-8)))
        spacing=(205 if not k else 373)/n
        if spacing<thin/sc+(13 if not k else 10):continue
        plans=[]
        for i in range(n):
            j=i if not k else n-1-i
            window=b.copy()
            window[0,k]=b[0,k]+width*j/n-(4*sc if j else .01)
            window[1,k]=b[0,k]+width*(j+1)/n+(4*sc if j<n-1 else .01)
            window[0,1-k]-=.02;window[1,1-k]+=.02
            place=[224,254-(i+.5)*spacing] if not k else [33+(i+.5)*spacing,147]
            plans.append(dict(bounds=window,anchor=place))
        return sc,k,plans
    raise ValueError('NEED_LARGER_PAPER')


def design(m,doc,idx,st,n):
    orig=m['views'][idx]
    ink=np.vstack(orig['paths']+orig['hidden'])
    b=np.array([ink.min(0),ink.max(0)])
    s,k,plans=divide(b)
    version=st['version'].split('-')[0]
    p=page(m,st['title']+'   /   '+NAMES[idx],s,'STRIP DETAIL',n)
    for t in p.entities:
        if t.get('value')=='REV   1.5.8':t['value']='REV   '+version
    p.notes=['REV   '+version if t=='REV   1.5.8' else t for t in p.notes]
    p.text(31,258,'TOP TO BOTTOM' if k==0 else 'LEFT TO RIGHT',3.1)
    p.text(118,258,'FOLLOW SEQUENCE    /    8 MM PAPER OVERLAP    /    NO LENGTH OMITTED',3.1)
    p.line(25,254,415,254)
    A=axes(doc,m,idx)
    for j,d in enumerate(plans,1):
        x,y=d['anchor'];box=d['bounds'];window=sh.box(*box.flatten())
        part=clip(orig,window,True);require(part['paths'],'EMPTY_STRIP')
        ink=np.vstack(part['paths'])
        c=(ink.min(0)+ink.max(0))/2
        q=p.locate(part,np.array([x,y])+(c-box.mean(0))/s,name=NAMES[idx]+' / '+str(j))
        add_axes(p,A,q['origin'],window)
        p.text(31 if not k else x-3.2,y-1.6 if not k else 241,str(j).zfill(2),3.6)
        if j>1:
            if k==0:p.line(25,254-205*(j-1)/len(plans),415,254-205*(j-1)/len(plans))
            else:
                t=33+373*(j-1)/len(plans);p.line(t,46,t,254)
    p.routes.append(dict(view=idx,strips=plans,axis=k))
    return p


def verify(src,loc):
    m,doc=validated_master(src);proof=read(loc/'proof.json');n=loc/'native'
    ck=read(loc/'checks.json')
    for key,f in [('dwg_hash','sheet.dwg'),('readback_hash','readback.dxf'),('pdf_hash','sheet.pdf')]:
        require(digest(n/f)==ck[key],'TILE_FILE')
    out=ezdxf.readfile(n/'readback.dxf');s=proof['scale'];unit=25.4 if doc.units==1 else 1.
    a=proof['notes'][0];idx=a['view'];k=a['axis']
    require(doc.units==out.units and abs(s-out.header['$LTSCALE']*unit)<1.e-8,'TILE_SCALE')
    o=np.array(m['views'][idx]['origin'])
    master=defaultdict(list)
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer.startswith('V%02d'%(idx+1)):
            master[layer[4:] or 'FACE'].append(sh.LineString(poly(e)*unit-o))
    total=0;windows=[]
    for j,d in enumerate(a['strips'],1):
        box=sh.box(*np.array(d['bounds']).flatten());windows.append(box)
        origin=np.array(d['anchor'])*s-np.array(d['bounds']).mean(0)
        found=defaultdict(list)
        for e in out.modelspace():
            if e.dxf.layer.startswith('V%02d'%j):
                require(on(out,e),'TILE_HIDDEN')
                found[e.dxf.layer[4:] or 'FACE'].append(sh.LineString(poly(e)*unit-origin));total+=1
        for layer,paths in master.items():same([p.intersection(box) for p in paths],found[layer],'TILE_'+layer)
    for x,y in zip(windows,windows[1:]):
        overlap=x.intersection(y)
        require(not overlap.is_empty and abs(np.ptp(np.array(overlap.bounds).reshape(2,2),axis=0)[k]/s-8)<.0001,'TILE_JOIN')
    cover=sh.union_all(windows)
    require(all(cover.covers(p) for rows in master.values() for p in rows),'TILE_GAP')
    check_page(n,proof,True);require(not analyze(loc)['flags'],'TILE_PAPER')
    return dict(view=idx,strips=len(windows),scale=ratio(s),paths=total,approved=False)


def run(src,full,out,dll,start):
    m,doc=validated_master(src);st=read(src/'status.json')
    ids=sorted({v for p in full.glob('*/requires_detail.json') for v in read(p)['views']})
    reports=[]
    for j,idx in enumerate(ids):
        p=design(m,doc,idx,st,start+j)
        loc=out/str(j+1)
        export(p,loc,dll)
        reports.append(verify(src,loc))
    if reports:save(out/'coverage.json',dict(views=ids,pages=reports,approved=False))
    return reports
