"""Verify effective printed dashes on long hidden traces on calibrated project sheets."""
from pathlib import Path
import numpy as np,subprocess,tempfile,math
from PIL import Image
from .drawing import FAC,base_doc
from .ledger import require
from hidden182 import sequence

def analyze(pdf,dxf,cfg):
    from geom190 import drawing_points
    doc,es=base_doc(dxf)
    w,h=cfg['paper'];f=FAC[doc.units];scale=cfg['scale']
    require(scale>0 and f==cfg['mm_per_unit'],'DASH_UNITS')
    with tempfile.TemporaryDirectory() as folder:
        dst=Path(folder)/'plot'
        subprocess.run(['pdftoppm','-singlefile','-scale-to','5400','-gray','-png',str(pdf),str(dst)],capture_output=True,check=True,timeout=90)
        with Image.open(dst.with_suffix('.png')) as im:ink=np.asarray(im.convert('L'))<190
    # Register the diagnostic raster to the actual vector border. A plotter
    # can round the printable window by several pixels at a far corner.
    border=[x for x in es.values() if x.dxf.layer=='BORDER' and x.dxftype()=='LWPOLYLINE' and x.closed and len(x)==4]
    anchor=None
    if len(border)==1:
        xy=drawing_points(border[0],f)/scale
        def axis(points,span,sums):
            lo,hi=min(points),max(points);n=len(sums)
            nominal=np.array([lo,hi])*n/span
            coords=[]
            for t in nominal:
                nearby=np.flatnonzero((np.abs(np.arange(n)+.5-t)<max(4,n*.8/span))&(sums>max(sums)*.74))
                if not len(nearby) or np.any(np.diff(nearby)>1):return None
                coords.append(float(nearby.mean()+.5))
            a,b=coords
            if abs((b-a)/(hi-lo)/(n/span)-1)>.002:return None
            return (float(lo),float(hi),a,b)
        anchor=[axis(xy[:,0],w,ink.sum(0)),axis(h-xy[:,1],h,ink.sum(1))]
        if any(x is None for x in anchor):anchor=None
    def map_axis(data,i):
        n,span=[(ink.shape[1],w),(ink.shape[0],h)][i]
        if anchor:
            lo,hi,a,b=anchor[i]
            return np.floor(a+(data-lo)*(b-a)/(hi-lo)).astype(int)
        return np.floor(data*n/span).astype(int)
    out=[]
    for v in cfg['views']:
        layer=v.get('hidden_layer')
        if not layer:continue
        items=[x for x in es.values() if x.dxf.layer==layer]
        if not items:continue
        lt=doc.layers.get(layer).dxf.linetype
        pat=doc.linetypes.get(lt).simplified_line_pattern()
        locked=v.get('hidden_sequence')=='CONTINUOUS_DASH'
        failures=[]
        if not pat:failures.append('NO_DASH_PATTERN')
        if locked:
            if len(pat)!=2 or not np.allclose(np.asarray(pat)*doc.header['$LTSCALE']*f/scale,[3.,1.],rtol=0,atol=.001):
                failures.append('DASH_PITCH')
            for x in items:
                if x.dxf.linetype.upper()!='BYLAYER' or abs(x.dxf.ltscale-1)>1e-7 or (
                    x.dxftype()=='LWPOLYLINE' and len(x)>2 and not x.dxf.flags&128):
                    failures.append(x.dxf.handle)
        rows=[drawing_points(x,f) for x in items]
        period=sum(pat)*doc.header['$LTSCALE']*f/scale if pat else 4.
        long=0;probes=0;bad=[];gaps=0
        for p in sequence(rows):
            p=p/scale;s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            if s[-1]<max(12.,3*period):continue
            long+=1;t=np.arange(.25,s[-1]-.25,.08)
            a=map_axis(np.interp(t,s,p[:,0]),0)
            b=map_axis(h-np.interp(t,s,p[:,1]),1)
            require(a.min()>1 and b.min()>1 and a.max()<ink.shape[1]-2 and b.max()<ink.shape[0]-2,'PRINT_CLIP')
            dark=np.logical_or.reduce([ink[b+i,a+j] for i in (-1,0,1) for j in (-1,0,1)])
            probes+=len(dark)
            edges=np.where(np.diff(np.r_[0,(~dark).astype(int),0]))[0].reshape(-1,2)
            spaces=sum(int(b-a>=3) for a,b in edges)
            gaps+=spaces
            if spaces<1 or not np.any(dark):
                bad.append(dict(box_mm=np.round([p.min(0),p.max(0)],4).tolist(),length_mm=float(s[-1]),dark=int(dark.sum())))
        out.append(dict(layer=layer,registration=anchor,style=failures,unresolved=bad,long_paths=long,probes=probes,gaps=gaps))
    return out
def audit(j,pdf,dxf,cfg):
    checks=analyze(pdf,dxf,cfg)
    j.expect('DASH_PRINT',[c['layer'] for c in checks])
    for c in checks:
        j.put('DASH_PRINT',c['layer'],'FLAG' if c['style'] or c['unresolved'] else 'OK',c,
              'generated hidden style and calibrated long-path raster gaps only')
    j.meta['dash_print']=checks
