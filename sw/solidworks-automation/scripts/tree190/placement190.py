"""Verify the short dimension on an isolated profile review page before/after relocation."""
from pathlib import Path
import sys,json,subprocess,tempfile,hashlib
import ezdxf
import numpy as np
from PIL import Image
from plan190 import sha,read,check

def evidence(folder,id):
    path=folder/(id+'.dxf')
    doc=ezdxf.readfile(path)
    check(doc.units==4,'millimetre sheet required')
    dim,=list(doc.modelspace().query('DIMENSION'))
    check(dim.dxf.text in ('<>',''),'manually written dimension')
    entities=list(dim.virtual_entities())
    lines=[e for e in entities if e.dxftype()=='LINE' and abs(e.dxf.start.y-e.dxf.end.y)<1.e-6 and abs(e.dxf.start.x-e.dxf.end.x)>2]
    check(len(lines)==2,'expected two horizontal extension lines')
    text,=[e for e in entities if e.dxftype()=='MTEXT']
    check(abs(text.dxf.text_direction.y)>.9999,'unexpected orientation')
    model=read(folder/(id+'-views.json'))
    check(model['source']==id+'.SLDPRT' and len(model['views'])==4,'stale drawing')
    view,=[v for v in model['views'] if v['dimensions']]
    d,=view['dimensions'];witness=sorted(float(e.dxf.start.y) for e in lines)
    check(abs((witness[1]-witness[0])/view['scale']-d['mm'])<1.e-5,'witness measurement')
    check(abs(d['mm']-float(''.join(d['display'])))<1.e-5,'display')
    check(float(text.plain_text().strip())==d['mm'],'DXF text')
    clean={k:v for k,v in d.items() if k in ('id','mm','raw_m','unitCode','display')}
    # Clearance here refers to vertices in the exported dimension block, not OCR.
    return dict(model_sha256=sha(folder/(id+'.SLDPRT')),drawing_sha256=sha(folder/(id+'.SLDDRW')),
                display=clean,extension_y_mm=witness,DXF_origin_y_mm=text.dxf.insert.y,
                position_mm=[q*1000 for q in d['position'][:2]],gap_mm=text.dxf.insert.y-witness[1],
                views=[{k:v for k,v in v.items() if k!='dimensions'} for v in model['views']])

def verify(before,after,id):
    a,b=[evidence(folder,id) for folder in (before,after)]
    for key in ('model_sha256','display','extension_y_mm'):
        check(a[key]==b[key],'unplanned change '+key)
    for i,(u,v) in enumerate(zip(a['views'],b['views'])):
        for k in ('orientation','configuration','scale'):check(u[k]==v[k],'view changed')
        for k in ('outline','position','transform'):check(np.allclose(u[k],v[k],atol=1.e-8,rtol=0),'view moved')
    check(a['gap_mm']<0 and b['gap_mm']>2,'unresolved short dimension')
    with tempfile.TemporaryDirectory() as tmp:
        images=[]
        for i,folder in enumerate((before,after)):
            t=Path(tmp)/str(i)
            subprocess.run(['pdftoppm','-singlefile','-scale-to','4200','-gray','-png',str(folder/(id+'.pdf')),str(t)],check=True,capture_output=True)
            with Image.open(t.with_suffix('.png')) as im:images.append(np.asarray(im.convert('L')))
        check(images[0].shape==images[1].shape and images[0].shape[1]==4200,'sheet size')
        y,x=np.where(images[0]!=images[1])
        check(len(x)>0,'unchanged plot')
        x=x/10;y=297-y/10
        x0,y0=a['position_mm'];x1,y1=b['position_mm']
        inside=(abs(x-x0)<7)&(y>y0-8)&(y<y1+10)
        check(inside.all(),'outside region changed')
        return dict(status='REVIEW',approved=False,before=a,after=b,total_changed_pixels=len(x),
                    changed_outside_dimension=int((~inside).sum()),changed_box_mm=[x.min(),y.min(),x.max(),y.max()])

if __name__=='__main__':
    first,last=map(Path,sys.argv[1:3]);report=verify(first,last,sys.argv[3])
    with (last/'placement.json').open('x',encoding='utf8') as f:json.dump(report,f,allow_nan=False,ensure_ascii=False,indent=1)
    print(last.name,report['before']['gap_mm'],report['after']['gap_mm'],report['changed_box_mm'])
