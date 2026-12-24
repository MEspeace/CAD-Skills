"""Reading supplement for thin projections. Use a continuous view before dividing it."""
from pathlib import Path
import numpy as np
from draft154 import save
from native14 import read
from reading157 import validated_master
from layout158 import choose,page,axes,add_axes
from draft_sources import require
from detail158 import export
from tiles159 import design,verify,NAMES
from draft_sheet import centre


def supplement(m,doc,st,idx,number):
    view=m['views'][idx];p=np.vstack(view['paths']+view['hidden'])
    box=np.array([p.min(0),p.max(0)]);W,H=box[1]-box[0]
    sc=choose(max(W/327,H/161),m['profile'])
    if min(W,H)/sc<17.5:
        return design(m,doc,idx,dict(st,version='1.6.1-local'),number)
    d=page(m,st['title']+'   /   '+NAMES[idx],sc,'WHOLE VIEW',number)
    for e in d.entities:
        if e.get('value')=='REV   1.5.8':e['value']='REV   1.6.1'
    d.notes=['REV   1.6.1' if x=='REV   1.5.8' else x for x in d.notes]
    d.text(32,256,'UNBROKEN   /   FULL '+NAMES[idx]+' VIEW')
    d.master_scale=m['scale']
    anchor=np.array([220.,150.]);q=d.locate(view,anchor+(centre(view)-box.mean(0))/sc)
    add_axes(d,axes(doc,m,idx),q['origin'])
    d.routes.append(dict(view=idx,axis=int(W<H),strips=[dict(bounds=box+[[-.01,-.01],[.01,.01]],anchor=anchor)]))
    return d


def add(src,dest,dll):
    layout=read(dest/'layout.json');ids=layout['unresolved_small_views']
    if not ids:return []
    m,doc=validated_master(src);st=read(src/'status.json');results=[]
    for i,j in enumerate(ids,1):
        p=supplement(m,doc,st,j,i)
        require(p.s<layout['locator_scale'],'NO_GAIN')
        loc=dest/'reading'/str(i)
        export(p,loc,dll);results.append(verify(src,loc))
    save(dest/'reading/coverage.json',dict(pages=results,views=ids,approved=False))
    return results


def checked(src,dest,layout):
    ids=layout['unresolved_small_views'];out=[]
    for i,j in enumerate(ids,1):
        loc=dest/'reading'/str(i);p=read(loc/'proof.json')
        require(p['scale']<layout['locator_scale'] and p['notes'][0]['view']==j,'THIN_IDENTITY')
        out.append(verify(src,loc))
    return out
