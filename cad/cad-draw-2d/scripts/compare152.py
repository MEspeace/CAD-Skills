"""Paired plot comparison. Identical paper, plotting settings and trusted revision required."""
import numpy as np
from pathlib import Path
import subprocess,tempfile
from draft_sources import require
from native14 import digest

def raster(file,rect,ppi):
    from PIL import Image
    from io import BytesIO
    x,y,w,h=rect
    args=['-singlefile','-f','1','-gray','-r',str(ppi),'-x',str(x),'-y',str(y),'-W',str(w),'-H',str(h)]
    with tempfile.TemporaryDirectory() as t:
        dst=Path(t)/'page'
        subprocess.run(['pdftoppm',*args,str(file),str(dst)],check=True,capture_output=True,timeout=120)
        with Image.open(BytesIO(dst.with_suffix('.pgm').read_bytes())) as im:
            require(im.size==(w,h),'PLOT_FRAME')
            return np.asarray(im).astype(np.int16)

def compare_prints(control,candidate,plan,index=0,ppi=508):
    # Scope the comparison to a specified view, excluding sheet number, date and revision.
    limits=np.asarray(plan['views'][index]['bounds'])/plan['scale']
    dots=ppi/25.4
    left,bottom=np.floor((limits[0]-3)*dots).astype(int)
    right,top=np.ceil((limits[1]+3)*dots).astype(int)
    rect=[int(left),int(round(297*dots)-top),int(right-left),int(top-bottom)]
    ref=raster(control,rect,ppi);test=raster(candidate,rect,ppi)
    delta=test-ref
    removed=delta>64;added=delta< -64
    result=dict(reference=digest(control),candidate=digest(candidate),dpi=ppi,view=index+1,
                less_ink=int(removed.sum()),more_ink=int(added.sum()),window_px=rect)
    result['changed']=bool(removed.any() or added.any())
    for sign,mask in [('loss',removed),('gain',added)]:
        if mask.any():
            y,x=np.nonzero(mask)
            j=int(np.argmax(np.abs(delta[y,x])))
            result[sign]=[float((left+x[j]+.5)/dots),float((top-y[j]-.5)/dots)]
    return result

if __name__=='__main__':
    import argparse,json
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ['reference','candidate','proof']:cli.add_argument(name,type=Path)
    cli.add_argument('--view',default=1,type=int)
    opt=cli.parse_args()
    data=compare_prints(opt.reference,opt.candidate,json.loads(opt.proof.read_text('utf8')),opt.view-1)
    print(json.dumps(data))
    raise SystemExit(1 if data['changed'] else 0)
