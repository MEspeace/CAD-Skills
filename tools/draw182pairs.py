"""After native reopen, verify which exact objects changed. Blind review never imports this benchmark."""
from pathlib import Path
import sys,json,tempfile,subprocess,collections
import numpy as np
from PIL import Image,ImageChops
import ezdxf
from audit156 import poly
from native14 import digest,read

def collect(home,label):
    p=home/'cases'/label;job=read(p/'contract.json')
    raw=read(p/'native/measured.json');doc=ezdxf.readfile(p/'native/readback.dxf')
    assert doc.units==(1 if job['unit']=='in' else 4)
    assert digest(p/'model.step')==job['source']
    ids={v['id']:v for v in raw if v['kind']=='DIM'}
    f=job['mm_per_unit'];target={x['handle']:x['mm'] for x in job['dimensions']}
    assert set(ids)==set(target)
    for h,d in ids.items():
        assert abs(d['measure']*f-target[h])<1e-5 and d['linearFactor']==1
    snap=lambda p:tuple(np.round(np.asarray(p,float)*f,7))
    lines={};sign={};raw_xy={}
    for e in doc.modelspace():
        h=e.dxf.handle;k=e.dxftype();d=e.dxf
        if k in ('LWPOLYLINE','LINE'):
            pts=tuple(snap(x) for x in (np.asarray(e.get_points('xy')) if k=='LWPOLYLINE' else poly(e)))
            raw_xy[h]=pts
            data=min(pts,pts[::-1])
        elif k=='DIMENSION':data=(d.text,tuple(ids[h]['values']),round(ids[h]['measure']*f,8),snap(d.defpoint2),snap(d.defpoint3))
        elif k=='TEXT':data=(d.text,d.style,snap(d.insert))
        else:raise ValueError(k)
        sign[h]=(k,d.layer,d.linetype,d.lineweight,data)
    return sign,raw_xy,job,p
def raster(p,q):
    with tempfile.TemporaryDirectory() as td:
        imgs=[]
        for j,folder in enumerate([p,q]):
            out=Path(td)/str(j)
            subprocess.run(['pdftoppm','-singlefile','-scale-to','3000','-gray','-png',str(folder/'native/sheet.pdf'),str(out)],capture_output=True,check=True)
            with Image.open(out.with_suffix('.png')) as im:imgs.append(im.copy())
        diff=ImageChops.difference(*imgs).convert('L')
        return dict(changed_pixels=sum(diff.histogram()[1:]),bounds=diff.getbbox())
def check(h,group):
    a,x,job,p=collect(h,group[0]);b,y,job2,q=collect(h,group[1]);c,z,job3,r=collect(h,group[2])
    assert job==job2==job3
    assert a==c
    truth=read(h/'truth'/(group[1]+'.json'))
    rev=read(h/'truth'/(group[2]+'.json'))['changes'][0]['handle']
    assert x[rev]!=z[rev] and x[rev]==z[rev][::-1]
    delta={key for key in a.keys()|b.keys() if a.get(key)!=b.get(key)}
    wanted={row.get('added',row['handle']) for row in truth['changes']}
    assert delta==wanted and len(wanted)==2,(group,delta,wanted)
    return dict(name=truth['k'],ids=group,delta=sorted(delta),reversed=rev,reverse_equal=True,pixel_check=raster(p,r),units=job['unit'])
if __name__=='__main__':
    h=Path(sys.argv[1]);ids=read(h/'selection.json')['all_ids']
    out=h/'pairs';out.mkdir(exist_ok=True)
    for i in range(0,len(ids),3):
        labels=ids[i:i+3];f=out/(labels[0]+'.json')
        if not f.exists():f.write_text(json.dumps(check(h,labels),indent=1),'utf8')
        print(read(f)['name'],read(f)['pixel_check'],flush=True)
