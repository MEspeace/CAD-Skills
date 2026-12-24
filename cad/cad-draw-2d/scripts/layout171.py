"""Sheet-space decisions resolved from startup values. All coordinates here are paper mm."""
import numpy as np
from startup171 import require

ROWS=[
    [('NAME',88),('NUMBER',60),('REV',32)],
    [('ORG',75),('TYPE',45),('PROFILE',30),('FORMAT',30)],
    [('MATERIAL',49),('MASS',27),('SCALE',27),('UNIT',21),('VIEW',30),('PAGE',26)],
    [('DESIGNED',34),('CHECKED',34),('APPROVED',34),('DATE',38),('STATUS',40)]]
CAPTIONS={
    'CN-M':'名称 图号 版次 单位 图种 标准 图幅 材料 重量 比例 单位 投影 张次 设计 校核 批准 日期 状态'.split(),
    'JP-M':'名称 図番 改訂 組織 種別 規格 用紙 材質 質量 縮尺 単位 投影 頁 設計 検図 承認 日付 状態'.split()
}

def title(s):
    w,h=s['paper_mm'];left,bottom,right,top=s['margin']
    a=1.6 if s['role']=='assembly' else 1.
    x0=w-right-180*a;y0=bottom
    require(x0>left and y0+56*a<h-top,'TITLE_AREA')
    cells={};lines=[[(x0,y0),(x0,y0+56*a)]]
    captions=CAPTIONS.get(s['title']['PROFILE'])
    for j,row in enumerate(ROWS):
        x=x0;y=y0+14*a*(3-j)
        lines.append([(x,y+14*a),(w-right,y+14*a)])
        for i,(tag,dx) in enumerate(row):
            if i:lines.append([(x,y),(x,y+14*a)])
            label=captions[len(cells)] if captions else tag
            cells[tag]=dict(box=[x,y,x+dx*a,y+14*a],value=[x+2*a,y+2.4*a],
                            caption=[x+2*a,y+9.6*a],label=label)
            x+=dx*a
    return cells,lines

def locate(s,stock,zheight):
    L,W,T=stock;w,h=s['paper_mm'];l,b,r,t=s['margin'];q=s['ratio']
    first=s['title']['VIEW']=='FIRST';part=s['role']=='part'
    # Multi-view bay with fixed right-hand schedules and an independent lower title band.
    k=1. if part else 1.6
    bay=w-r-(154 if part else 254)
    width=bay-l
    space=width-(L+zheight)*q
    require(space>43*k,'BAY_WIDTH')
    side=space*.31
    fx=(bay-side-L*q/2 if first else l+side+L*q/2)
    rx=l+side+zheight*q/2 if first else bay-side-zheight*q/2
    if part:
        fy=h-t-100 if first else b+131
        ty=b+80 if first else h-t-52
        if not first:fx+=5
    else:
        fy=h-t-211 if first else b+214
        ty=b+99 if first else h-t-106
        if first:fx-=8
        else:rx-=14
    require(abs(fy-ty)>(W+zheight)*q/2+(40 if part else 80),'BAY_HEIGHT')
    require(fy+W*q/2+25*k < h-t and fy-W*q/2-34*k>b,'BAY_LIMITS')
    centres=np.array([[fx,fy],[fx,ty],[rx,fy]],float)
    orig=centres/q-np.array([[L,W],[L,-zheight],[-zheight,W]])/2
    return orig

def schedules(s):
    w,h=s['paper_mm'];l,b,r,t=s['margin']
    if s['role']=='part':
        cols=[12,21,22,22,22,22,22]
        return [w-r-sum(cols)-3,h-t-26],cols,9.
    cols=[21,62,100,24,81]
    return [w-r-sum(cols),b+56*1.6+94],cols,15.

def bbox(s):
    w,h=s['paper_mm'];l,b,r,t=s['margin']
    return (l,b,w-r,h-t)


def chain_points(task,s,origin,stock,zheight):
    L,W,T=stock;q=s['ratio'];m=s['preset']
    d=m['first_offset'];pitch=m['pitch'];lo,hi=0,L
    src={x:y for x,y in task['assembly_mm']['seats']}
    rows=[]
    for span in sorted(task['spans'],key=lambda z:(z['tier'],z['lo'])):
        x,y=span['lo'],span['hi']
        a=np.array([x,src.get(x,0)])+origin[0];b=np.array([y,src.get(y,0)])+origin[0]
        line=origin[0][1]-(d+pitch*span['tier'])/q
        rows.append(dict(id=span['id'],role=span['role'],p=a,q=b,axis=0,base=[(a[0]+b[0])/2,line]))
    a=origin[0];b=a+[0,W]
    rows.append(dict(id='W',role='control',p=a,q=b,axis=1,base=[a[0]-d/q,(a[1]+b[1])/2]))
    a=origin[2]+[-zheight,0];b=origin[2]
    if s['role']=='assembly':
        y=task['assembly_mm']['seats'][0][1]-task['assembly_mm']['head_d']/2
        a=a+[0,y]
    rows.append(dict(id='T' if s['role']=='part' else 'Z',role='control',p=a,q=b,axis=0,base=[(a[0]+b[0])/2,origin[2][1]-d/q]))
    return rows
