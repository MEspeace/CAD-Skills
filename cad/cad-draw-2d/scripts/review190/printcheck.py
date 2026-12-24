"""Match posted text in paper coordinates. Full raster coverage is independent of AI opinion."""
from .tiles import layout,verify
from .ledger import require,file_hash
import subprocess,tempfile,math,re,xml.etree.ElementTree as xml
from PIL import Image
from pathlib import Path
import numpy as np

def render(j,pdf,contract):
    raw=subprocess.run(['pdftotext','-bbox','-enc','UTF-8',str(pdf),'-'],capture_output=True,timeout=90,check=True)
    pages=xml.fromstring(raw.stdout).findall('.//{*}page')
    require(0<len(pages)<=80,'PAGE_LIMIT')
    # Poppler reports an unrotated media box but already rotates the word boxes.
    meta=subprocess.run(['pdfinfo','-f','1','-l',str(len(pages)),str(pdf)],capture_output=True,timeout=60,check=True)
    rotations={int(k):int(v)%360 for k,v in re.findall(rb'Page\s+(\d+)\s+rot:\s*(-?\d+)',meta.stdout)}
    require(set(rotations)==set(range(1,len(pages)+1)),'UNKNOWN_PAGE_ROTATION')
    keys=[];dims=None;spec=contract.get('paper')
    j.meta['papers']=[]
    for n,p in enumerate(pages,1):
        width,height=[float(p.attrib[k])*25.4/72 for k in ['width','height']]
        if rotations[n] in (90,270):width,height=height,width
        if spec and (len(pages)!=1 or abs(width-spec[0])>.45 or abs(height-spec[1])>.45):j.issue('PAPER_MISMATCH',[width,height],'FLAG')
        words=[]
        for node in p.findall('.//{*}word'):
            x0,y0,x1,y1=[float(node.attrib[k])*25.4/72 for k in ['xMin','yMin','xMax','yMax']]
            words.append(((x0+x1)/2,height-(y0+y1)/2,node.text or ''))
        if len(pages)==1:dims=words
        side=min(4600,max(1730,round(max(width,height)*4.1)))
        with tempfile.TemporaryDirectory() as folder:
            name=Path(folder)/'paper'
            subprocess.run(['pdftoppm','-f',str(n),'-l',str(n),'-scale-to',str(side),'-singlefile','-png',str(pdf),str(name)],
                        capture_output=True,timeout=90,check=True)
            with Image.open(name.with_suffix('.png')) as im:
                w,h=im.size;tiles=layout(w,h,max_tile=856,overlap=48)
                verify(w,h,tiles)
                gray=np.asarray(im.convert('L'))
                j.meta['papers'].append(dict(page=n,mm=[width,height],rotation=rotations[n],px=[w,h],tiles=len(tiles),words=len(words)))
                j.put('PAGE',n,'OK' if (gray<180).any() else 'FLAG',j.meta['papers'][-1],'raster and search coverage')
                for i,t in enumerate(tiles):
                    key='P%dT%d'%(n,i+1);keys.append(key)
                    a,b,c,d=t['core'];ink=int((gray[b:d,a:c]<185).sum())
                    img=j.out/(key+'.png');im.crop(t['box']).save(img)
                    result=j.put('TILE',key,'OK',dict(page=n,core=t['core'],pixels=t['box'],sha256=file_hash(img),ink=ink),
                                 'partition and raster integrity only',['PAGE/'+str(n)])
                    j.tiles.append(dict(id=key,token=result['token'],kind='tile',data=result['evidence']))
    j.expect('TILE',keys)
    return dims
