"""Build local 1.6.1 A3 reading sets. Keep verified master and feature schedules unchanged."""
from pathlib import Path
import argparse
import numpy as np
from native14 import read,digest
from draft_sources import require
from draft154 import save
from draft_sheet import Page,ratio
from detail158 import export
from reading157 import validated_master
from layout158 import axes,add_axes
from multi159 import corner,draw
from express161 import select,pack
from audit156 import poly


def route(p,doc,m,q):
    strokes=[e for e in doc.modelspace().query('LWPOLYLINE') if e.dxf.layer=='center']
    require(len(strokes)==1,'ROUTE_UNCLEAR')
    pts=poly(strokes[0])*p.factor-m['views'][0]['origin']+q['origin']
    p.add('polyline',points=pts.tolist(),closed=False,layer='center')
    for point,sgn in [(pts[0],-1),(pts[-1],1)]:
        x,y=point/p.s;t=x+7*sgn
        p.line(t,y,x,y,'outline');p.line(t,y-2.5,t,y+3,'outline')
        for shift in (-.85,.85):p.line(t,y-2.5,t+shift,y-.15,'fine')
        p.text(t-1.3,y+4.3,'A',3.5)


def spans(p,q,row):
    k=row['axis'];side=row['side'];pts=np.array(row['witnesses'])+q['origin']
    for e in row['proposal']['edges']:
        a,b=pts[[e['i'],e['j']]]
        base=(a+b)/2
        base[1-k]=q['bounds'][int(side==1),1-k]+side*(15+10*e['lane']+(6 if k else 0))*p.s
        p.add('linear',p=a.tolist(),q=b.tolist(),base=base.tolist(),angle=90*k)
        p.expected_dims.append(dict(view=q['layer'],axis=k,role=e['role'],points=[a,b],base=base,mm=e['mm']))


def label(p,q,z,j,first,others):
    from shapely import LineString,box
    win=np.array(z['window']).reshape(2,2)
    corner(p,q['origin'],win,min(3,.28*min(z['width'],z['height'])/p.s))
    start=(win+q['origin'])/p.s;opts=[]
    for k in ([0,1] if j==1 else [1,0]):
        for sign in (1,-1):
            a=start.mean(0);a[k]=start[int(sign>0),k]
            b=a.copy();b[k]=q['bounds'][int(sign>0),k]/p.s+9*sign
            for swing in [0,8,-8,15,-15,24,-24]:
                c=b.copy();c[1-k]+=swing;t=c.copy();t[k]+=sign*4
                if not (33<t[0]<407 and 43<t[1]<285):continue
                line=LineString([a,c]);text=box(*(t-4),*(t+4))
                if any(line.intersects(o) or text.intersects(o) for o in others):continue
                if any(text.intersects(box(*(v['bounds']/p.s).flatten()).buffer(3)) for v in p.views):continue
                penalty=0 if k==1 and j==2 and sign>0 else 40 if j==2 else 0
                if j==1 and k==1 and sign==(1 if first else -1):penalty+=20
                if j==0 and (sign==(1 if first else -1) or k==0):penalty+=50
                opts.append((line.length+penalty+abs(swing),a,c,t,line,text))
    require(opts,'INDEX_NEEDS_SPACE')
    _,a,b,t,line,text=min(opts,key=lambda u:u[0]);others.extend([line.buffer(1),text])
    p.line(*a,*b,'fine');p.text(*(t-[1.55,1.68]),z['letter'],3.5)
    z.update(leader=[a.tolist(),b.tolist()],letter_xy=t.tolist())


def compose(m,doc,st,reg,layout):
    sheet=layout['sheet'];s=sheet['scale'];first=sheet['projection']=='first'
    title=st['title'];key=m['profile'];opts=layout['requested']
    p=Page(key,title,s,dict(sha256=m['source']),'ARRANGEMENT',1)
    p.master_scale=m['scale'];p.entities=[];p.notes=[]
    p.job['purpose']='Mechanical A3 review'
    p.box(25,5,415,292,'outline')
    p.line(25,36,415,36,'outline');p.line(221,5,221,36,'outline')
    p.line(221,20,415,20)
    for a in [306,361]:p.line(a,5,a,36)
    p.text(229,25,title[:19],5);p.text(229,10,('FIRST' if first else 'THIRD')+' ANGLE   /   '+key,3.4)
    p.text(312,26,'A3    '+ratio(s),3.5);p.text(312,10,'UNIT   '+p.unit.upper(),3.5)
    p.text(368,26,'REV  1.6.1',3.4);p.text(368,10,'01   /   0'+str(1+int(bool(layout['zones']))),3.5)
    p.text(33,25,('ASSY' if st['solids']>1 else 'PART')+'   /   REVIEW    '+m['source'][:10].upper(),3.4)
    p.text(33,11,'NOMINAL   /   VERIFY PROCESS AND TOLERANCES',3.2)
    if layout['zones']:p.text(164,25,'+'.join(z['letter'] for z in layout['zones'])+'   /   02',3.5)
    for j,anchor in enumerate(sheet['anchors']):
        q=p.locate(m['views'][j],anchor)
        add_axes(p,axes(doc,m,j),q['origin'])
        if j==0 and layout['section']:route(p,doc,m,q)
        if j==3:p.text(anchor[0]-6,q['bounds'][1,1]/s+7,'A-A',4.)
    layout['chains']=[]
    for k,letter in enumerate(('x','y')):
        row=pack(m,reg,k,s,opts.get(letter))
        spans(p,p.views[0],row);layout['chains'].append(row)
    p.dimension(p.views[2],0,-13)
    others=[]
    for z in layout['zones']:label(p,p.views[layout['parent']],z,layout['parent'],first,others)
    p.routes.append(dict(projection=sheet['projection'],section=layout['reason'],chains=layout['chains']))
    if not layout['zones']:return [p]
    # Native scale per sheet, no scaling of copied geometry or substituted text.
    _,detail=draw(m,doc,layout,title,1,'1.6.1')
    detail.job['purpose']='Mechanical A3 review'
    for e in detail.entities:
        if e.get('value','').startswith('SEE '):
            new='SEE SHEET 01   /   OPEN CORNERS ARE CROP MARKS'
            detail.notes[detail.notes.index(e['value'])]=new;e['value']=new
    return [p,detail]


def run(step,src,dest,dll=None,register=None,options=None):
    from sizecheck159 import _register
    m,doc=validated_master(src);st=read(src/'status.json')
    require(digest(step)==m['source']==st['source_sha256'],'SOURCE_CHANGED')
    require(m['profile']==st['profile'] and m['notes'][0]['projection']==st['projection'],'PROFILE')
    reg=read(register) if register else {}
    if register:
        require(st['solids']==1 and reg['sha256']==m['source'],'REGISTER_SOURCE')
        _register(step,reg)
    dest.mkdir(parents=True,exist_ok=False)
    try:
        layout=select(m,step,options)
        pages=compose(m,doc,st,reg,layout)
        save(dest/'layout.json',layout)
        for i,p in enumerate(pages,1):export(p,dest/str(i),dll)
        if dll:
            from inspect161 import check
            from thin161 import add
            add(src,dest,dll)
            report=check(step,src,dest,register,options)
        else:report=dict(status='DRAFT_ONLY',approved=False)
        save(dest/'audit.json',report);return report
    except Exception as exc:
        save(dest/'audit.json',dict(status='HOLD',reason=str(exc)[:280],approved=False));raise


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for s in ('step','master','out'):a.add_argument(s,type=Path)
    for s in ('register','options','dll'):a.add_argument('--'+s,type=Path)
    arg=a.parse_args()
    settings=read(arg.options) if arg.options else None
    if arg.options and not isinstance(settings,dict):a.error('options must be a JSON object')
    print(run(arg.step,arg.master,arg.out,arg.dll,arg.register,settings))
