"""Reflow 1.5.7 SW plot groups onto vector A3 reading sheets. No native file changes."""
from pathlib import Path
import io,json,sys,copy,hashlib,subprocess,math,argparse,re
import numpy as np
from PIL import Image
from pypdf import PdfReader,PdfWriter,Transformation
from pypdf.generic import RectangleObject
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

def need(ok,reason):
    if not ok:raise ValueError(reason)
def image_mask(pdf,dpi=127):
    p=subprocess.run(['pdftoppm','-gray','-singlefile','-r',str(dpi),str(pdf)],capture_output=True,check=True,timeout=60)
    with Image.open(io.BytesIO(p.stdout)) as x:return np.asarray(x,dtype=np.uint8)[::-1,:]<215

def gap(a,b,projection,tag):
    # Find a fully empty boundary. No clipping through text or leaders.
    a,b=math.ceil(a),math.floor(b)
    stop=np.r_[a-1,np.flatnonzero(projection[a:b])+a,b]
    k=np.argmax(np.diff(stop))
    need(stop[k+1]-stop[k]>=6,'No whitespace for '+tag)
    return int((stop[k+1]+stop[k])//2)

def groups(pdf,doc):
    ink=image_mask(pdf)
    H,W=ink.shape
    points=np.array([a['outline'] for a in doc['views']])*5000.
    need(len(points)==5,'Unexpected view count')
    v=doc['views']
    need(v[4]['section'] is not None,'Missing A-A')
    # Detect blank strips framing the title, footer, and two view rows.
    low=gap(46,points[:,1].min()-5,ink.any(axis=1),'footer')
    high=gap(points[:,3].max()+5,H-72,ink.any(axis=1),'title')
    y=gap(H*.44,H*.56,ink.any(axis=1),'two rows')
    top=[0,2,4] if points[0,1]>y else [1,3];bot=[1,3] if 0 in top else [0,2,4]
    cells={};covered=np.zeros_like(ink)
    for ids,b,t in [(top,y,high),(bot,low,y)]:
        cuts=[0]+[gap(points[a,2]+2,points[c,0]-2,ink[b:t,:].any(axis=0),'views') for a,c in zip(ids,ids[1:])]+[W]
        for ix,l,r in zip(ids,cuts,cuts[1:]):
            crop=ink[b:t,l:r]
            yy,xx=np.nonzero(crop)
            need(len(xx)>30,'Empty region')
            bounds=np.array([max(l,l+min(xx)-11),max(b,b+min(yy)-11),min(r,l+max(xx)+12),min(t,b+max(yy)+12)])
            x0,y0,x1,y1=bounds
            mid=(points[ix,:2]+points[ix,2:])/2
            need(x0<mid[0]<x1 and y0<mid[1]<y1,'Incorrect view group')
            need(x0>l and y0>b and x1<r and y1<t,'Insufficient separation')
            covered[y0:y1,x0:x1]=True
            cells[ix]=bounds.astype(float)/5.
    need(not (ink[low:high]&~covered[low:high]).any(),'Lost marks')
    return cells,int(ink[low:high].sum())

@lru_cache(maxsize=1)
def font():
    pdfmetrics.registerFont(TTFont('Review',str(Path('C:/Windows/Fonts/msyh.ttc')),subfontIndex=0))
    return 'Review'
def make_page(src,group,key,name,rev,doc,cells,num):
    labels=['主视图','俯视图与厚度','侧视图','轴测图','A-A 剖视图']
    f=font()
    out=io.BytesIO()
    cv=canvas.Canvas(out,pagesize=(420*mm,297*mm),pageCompression=1)
    def text(x,y,s,size=12,col='#153752'):
        cv.setFillColor(HexColor(col));cv.setFont(f,size);cv.drawString(x*mm,y*mm,str(s))
    def line(x,y,u,v):
        cv.setStrokeColor(HexColor('#b8cbd1'));cv.setLineWidth(.7);cv.line(x*mm,y*mm,u*mm,v*mm)
    state={'R00':'原始','R01':'改参','R02':'回退'}[rev]
    heading=name+'   /   '+state+'  '+rev
    text(13,281,heading,18)
    reported=[]
    for v in doc['views']:
        for field in v['dimensions']:
            need(not field['manual'] and not field['dangling'] and field['visible'] and
                 abs(field['mm']-field['linkedMM'])<1.e-6,'Unverified source annotation')
            factor=25.4 if doc['unit']=='in' else 1.
            raw=''.join(field['txt']).strip().replace('<MOD-DIAM>','⌀')
            mark=re.search(r'([0-9]*[.,][0-9]+|[0-9]+)$',raw)
            need(mark is not None,'Unknown dimension style')
            value=mark[1].replace(',','.')
            digits=len(value.split('.')[-1]) if '.' in value else 0
            need(abs(float(value)-field['mm']/factor)<=.50001*10**(-digits)+1e-7,'Cached text mismatch')
            display=(('0' if value.startswith('.') else '')+value)
            prefix=raw[:mark.start()].replace('⌀','Ø').strip().replace('X','×')
            name0='板厚' if field['id'].startswith('Thickness@') else '孔组'
            reported.append(name0+' '+prefix+display)
    summary='     '.join(reported)
    right=key+'     '+('第一角' if doc['projection']=='first' else '第三角')+'     '+doc['unit']+'      /      分视阅读     '+str(num)+' / 2'
    left=max(118,21+pdfmetrics.stringWidth(heading,f,18)/mm)
    right_x=407-pdfmetrics.stringWidth(right,f,14)/mm
    need(left+pdfmetrics.stringWidth(summary,f,15)/mm+8<=right_x,'Header collision')
    text(left,282,summary,15,'#00675b')
    text(right_x,282,right,14)
    line(12,275,408,275)
    # Select among fixed, non-overlapping arrangements by legibility gain.
    if num==1:
        options=[[(13,126,394,145),(13,18,394,104)],[(13,110,394,161),(13,18,394,88)],[(13,18,189,253),(216,18,191,253)]]
    else:
        options=[[(13,139,215,132),(13,18,215,117),(241,18,166,253)],
                 [(13,18,138,253),(159,18,79,253),(246,18,161,253)],
                 [(13,170,394,101),(13,18,125,147),(150,18,257,147)]]
    def fit(i,slot):
        a,b,c,d=cells[i];x,y,w,h=slot
        return min((w-7)/(c-a),(h-20)/(d-b),4.8)
    def score(z):
        gains=[fit(i,slot) for i,slot in zip(group,z)]
        return min(gains)+.14*sum(gains)
    slots=max(options,key=score);items=[]
    for i,(x,y,w,h) in zip(group,slots):
        gain=fit(i,(x,y,w,h))
        a,b,c,d=cells[i];ww=(c-a)*gain;hh=(d-b)*gain
        left=x+(w-ww)/2;bottom=y+(h-14-hh)/2
        text(x+1,y+h-9,labels[i],15,'#00665e')
        text(x+w-33,y+h-9,'放大 %.2f 倍'%gain,11,'#4c6778')
        line(x+1,y+h-13,x+w-1,y+h-13)
        need(gain>1.05 and left>=10 and bottom>=17 and left+ww<=410 and bottom+hh<y+h-13,'Invalid view bounds')
        items.append((i,left,bottom,ww,hh,gain))
    line(12,15,408,15)
    text(13,7,'原始视图局部放大，原图比例标记仅对原页有效。请按标注数值读图，勿在本页量取尺寸。',11)
    text(322,7,'SOLIDWORKS    /    1.5.7    ·    复核稿',11)
    cv.showPage();cv.save()
    target=PdfReader(io.BytesIO(out.getvalue())).pages[0]
    for i,x,y,w,h,k in items:
        a,b,c,d=cells[i]
        clip=copy.copy(src)
        clip.cropbox=RectangleObject([float(t*mm) for t in (a,b,c,d)])
        target.merge_transformed_page(clip,Transformation().scale(k,k).translate((x-a*k)*mm,(y-b*k)*mm),expand=False)
    return target,items

def run(args):
    base,dest=args;name=base.parent.name;rev=base.name
    doc=json.loads((base/'views.json').read_text('utf-8-sig'))
    source=base/'sheet.pdf';folder=dest/name/rev;folder.mkdir(parents=True,exist_ok=True)
    pdf=PdfReader(source);old=pdf.pages[0]
    if old.rotation:old.transfer_rotation_to_content()
    need(len(pdf.pages)==1 and np.allclose(np.array([float(old.mediabox.width),float(old.mediabox.height)])/mm,np.array(doc['properties'][5:7])*1000,atol=.45),'Source size mismatch')
    cells,pixels=groups(source,doc)
    output=PdfWriter();meta=[]
    for j,ids in enumerate([[0,4],[1,2,3]],1):
        page,items=make_page(old,ids,doc['profile'],name,rev,doc,cells,j)
        output.add_page(page)
        meta.append([dict(view=i,dest_mm=[x,y,w,h],gain=g,source_mm=cells[i].tolist()) for i,x,y,w,h,g in items])
    with (folder/'reading.pdf').open('wb') as f:output.write(f)
    for j,slots in enumerate(meta,1):
        subprocess.run(['pdftoppm','-png','-f',str(j),'-l',str(j),'-singlefile','-scale-to','2000',folder/'reading.pdf',folder/str(j)],check=True,capture_output=True)
        with Image.open(folder/(str(j)+'.png')) as im:
            ink=np.asarray(im.convert('L'))[::-1,:]<190
            for r in slots:
                x,y,w,h=np.array(r['dest_mm'])*im.width/420.
                cut=ink[round(y):round(y+h),round(x):round(x+w)]
                need(cut.sum()>60 and not (cut[0].any() or cut[-1].any() or cut[:,0].any() or cut[:,-1].any()),'Possible clipping '+name+' '+str(r['view']))
    data=dict(name=name,state=rev,profile=doc['profile'],unit=doc['unit'],source_pixels=pixels,views=meta,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    (folder/'layout.json').write_text(json.dumps(data,indent=1),'utf8')
    return name,rev,min(s['gain'] for item in meta for s in item)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model_root',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    jobs=[(f.parent,a.out) for f in sorted(a.model_root.glob('*/*/views.json'))]
    with ProcessPoolExecutor(3) as pool:
        futures=[pool.submit(run,arg) for arg in jobs];failed=0
        for job,f in zip(jobs,futures):
            try:print(f.result(),flush=True)
            except Exception as exc:print(job[0],repr(exc),flush=True);failed+=1
    if failed:sys.exit(1)
