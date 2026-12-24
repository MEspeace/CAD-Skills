"""Independent sheet-space tests using Poppler. Checks rendered ink and searchable fields."""
from io import BytesIO
from pathlib import Path
import math,subprocess,tempfile,xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from layout171 import title,bbox,schedules
from startup171 import require

def words(pdf,s):
    cmd=['pdftotext','-bbox','-enc','UTF-8',str(pdf),'-']
    xml=ET.fromstring(subprocess.check_output(cmd,stderr=subprocess.PIPE,timeout=60))
    pages=xml.findall('.//{*}page')
    require(len(pages)==1,'PDF_PAGE_COUNT')
    page=pages[0]
    w,h=[float(page.get(a))*25.4/72 for a in ('width','height')]
    require(np.max(abs(np.array([w,h])-s['paper_mm']))<.4,'PDF_PAGE_SIZE '+str((w,h)))
    tokens=[]
    for node in page.findall('.//{*}word'):
        a,b,c,d=[float(node.get(q))*25.4/72 for q in ('xMin','yMin','xMax','yMax')]
        tokens.append(((a+c)*.5,h-(b+d)*.5,node.text or '',a,c))
    return tokens

def inside(words,rect):
    a,b,c,d=rect
    return sorted([(x,y,z,left,right) for x,y,z,left,right in words if a<x<c and b<y<d])

def compact(t):return ''.join(t.split())

def printed_text(tokens,s,rows,measure):
    cells,_=title(s)
    for tag,expected in s['title'].items():
        rect=cells[tag]['box'][:]
        rect[3]=cells[tag]['caption'][1]-.15
        group=inside(tokens,rect)
        found=''.join(x[2] for x in group)
        require(compact(found)==compact(expected),'PDF_TITLE '+tag+' '+repr(found))
    (x,y),widths,height=schedules(s)
    for i,row in enumerate(rows):
        u=x
        pairs=[(sum(widths),row[0])] if not i else list(zip(widths,row))
        for j,(span,text) in enumerate(pairs):
            cell=inside(tokens,(u,y-(i+1)*height,u+span,y-i*height))
            value=''.join(x[2] for x in cell)
            require(compact(value)==compact(text),f'PDF_TABLE {i},{j} '+repr(value))
            require(all(z[3]>=u-.4 and z[4]<=u+span+.4 for z in cell),f'PDF_TABLE_OVERFLOW {i},{j}')
            u+=span
    checked=0
    for row in measure:
        if row['kind']!='DIM':continue
        b=np.array(row['boxes'][0])/s['paper_factor']
        got=inside(tokens,b+[-.55,-.55,.55,.55])
        require(compact(''.join(x[2] for x in got))==compact(row['values'][0]),'PDF_DIM '+str(row['values']))
        checked+=1
    return dict(words=len(tokens),title=len(cells),table_rows=len(rows),dimensions=checked)

def segments(e):
    d=e.dxf;k=e.dxftype()
    if k=='LINE':return np.array([d.start,d.end])[:,:2]
    if k=='LWPOLYLINE':
        a=np.array(e.get_points('xy'))
        return np.vstack([a,a[0]]) if e.closed else a
    if k in ('CIRCLE','ARC'):
        i=0 if k=='CIRCLE' else math.radians(d.start_angle)
        a=math.tau if k=='CIRCLE' else math.radians((d.end_angle-d.start_angle)%360)
        v=np.linspace(i,i+a,1+max(15,int(150*a)))
        return d.radius*np.c_[np.cos(v),np.sin(v)]+np.array(d.center)[:2]
    raise ValueError('UNSUPPORTED_PRINT_ENTITY')

def resolve_dash(pdf,pts,dist,step=20):
    """Refine a faint interruption locally at 508 dpi without allocating a second A1 raster."""
    page_height=ET.fromstring(subprocess.check_output(['pdftotext','-bbox',pdf,'-'],
        stderr=subprocess.PIPE,timeout=35)).find('.//{*}page')
    H=math.ceil(float(page_height.get('height'))*step*25.4/72)
    x0,y0=np.floor(pts.min(0)*step).astype(int)-8
    x1,y1=np.ceil(pts.max(0)*step).astype(int)+8
    require(0<(x1-x0)*(y1-y0)<32_000_000,'DETAIL_WINDOW')
    raw=subprocess.check_output(['pdftoppm','-singlefile','-gray','-r','508','-x',str(x0),'-y',str(H-y1),
        '-W',str(x1-x0),'-H',str(y1-y0),pdf],stderr=subprocess.PIPE,timeout=35)
    with Image.open(BytesIO(raw)) as patch:im=np.array(patch)<196
    st=np.r_[0,dist.cumsum()];sample=np.linspace(0,dist.sum(),1+math.ceil(dist.sum()/.025))
    x,y=[np.rint(step*np.interp(sample,st,pts[:,j])).astype(int) for j in (0,1)]
    hits=np.zeros(len(sample),dtype=bool)
    for dx in range(-3,4):
        for dy in range(-3,4):hits|=im[y1-1-y+dy,x-x0+dx]
    return float((np.diff(np.r_[-1,np.where(hits)[0],len(x)]).max()-1)*dist.sum()/(len(x)-1))


def ink(pdf,doc,s):
    # 254 dpi grayscale = 10 pixels per millimetre. 50 MP for landscape A1.
    step=10
    with tempfile.TemporaryDirectory() as tmp:
        prefix=Path(tmp)/'paper'
        subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',pdf,prefix],timeout=70,capture_output=True,check=True)
        with Image.open(BytesIO(prefix.with_suffix('.pgm').read_bytes())) as photo:
            im=np.asarray(photo)<196
    H,W=im.shape
    require(np.max(abs(np.array([W,H])/step-s['paper_mm']))<.5,'PLOT_EXTENT')
    K=s['paper_factor'];results={};no_gaps=0;short=0;refined=[]
    for e in doc.modelspace():
        layer=e.dxf.layer.upper()
        if not (layer.startswith('V0') or layer in ('BORDER','AUX','CALLOUT','AXIS','AXIS-S')):continue
        if e.dxftype()=='TEXT' and layer=='CALLOUT':continue
        pts=segments(e)/K
        dist=np.linalg.norm(np.diff(pts,axis=0),axis=1);total=dist.sum()
        if total<.000001:raise ValueError('DEGENERATE_PRINT_GEOMETRY')
        st=np.r_[0,dist.cumsum()];sample=np.linspace(0,total,max(2,math.ceil(total/.105)+1))
        x,y=[np.interp(sample,st,pts[:,j]) for j in (0,1)]
        x=np.round(x*step).astype(int);y=H-1-np.round(y*step).astype(int)
        require(min(x.min(),y.min(),W-1-x.max(),H-1-y.max())>=3,'PDF_CROP '+layer)
        hits=np.zeros(len(x),dtype=bool)
        for dx in range(-2,3):
            for dy in range(-2,3):hits|=im[y+dy,x+dx]
        prev=np.r_[-1,np.where(hits)[0],len(x)]
        gap=float((np.diff(prev).max()-1)*total/(len(x)-1))
        v=results.setdefault(layer,dict(paths=0,points=0,longest_blank=0.))
        v['longest_blank']=max(gap,v['longest_blank']);v['points']+=len(x);v['paths']+=1
        if layer.endswith('-HID') or layer=='AXIS':
            limit=6.5*s['preset']['weights'][1]/100+.25
            if total<2:short+=1
            if total>15 and gap==0:
                gap=resolve_dash(pdf,pts,dist)
                refined.append(dict(layer=layer,dpi=508,longest_blank_mm=gap))
                if gap==0:no_gaps+=1
        else:limit=.45
        require(gap<=limit,'PDF_INK '+layer+' '+str(round(gap,3)))
    require('BORDER' in results and all('V0'+str(j) in results for j in (1,2,3)),'PDF_INCOMPLETE')
    require(no_gaps==0,'PDF_DASH_NOT_RESOLVED')
    return dict(dpi=254,refined=refined,layer=results,short_dashes=short,unresolved_dash_patterns=no_gaps,
                points=sum(x['points'] for x in results.values()))

def verify(pdf,doc,s,rows,raw):
    tokens=words(pdf,s)
    return dict(text=printed_text(tokens,s,rows,raw),ink=ink(pdf,doc,s))
