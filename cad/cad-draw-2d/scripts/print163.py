"""Independent raster test inside voids of closed hatches on model-space A3 plots."""
import tempfile,subprocess
from pathlib import Path
from PIL import Image
import shapely as sh,numpy as np
from audit156 import poly
from draft_sources import require


def voids(doc,pdf):
    unit=doc.header['$LTSCALE']
    shapes=[];cells=[];lines=[]
    for e in doc.modelspace():
        if e.dxftype()=='HATCH':
            loops=[np.array(p.vertices)[:,:2]/unit for p in e.paths]
            cells.append(sh.Polygon(loops[0],loops[1:]))
            shapes.extend(sh.Polygon(q) for q in loops[1:])
        elif e.dxftype()=='LINE':lines.append(sh.LineString(poly(e)/unit))
        elif e.dxftype()=='LWPOLYLINE' and not e.closed:lines.append(sh.LineString(poly(e)/unit))
        elif e.dxftype()=='DIMENSION':
            lines.extend(sh.LineString(poly(t)/unit) for t in e.get_geometry_block() if t.dxftype()=='LINE')
    if not shapes:return []
    other=sh.union_all(cells)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'sample'
        subprocess.run(['pdftoppm','-r','254','-singlefile','-gray',str(pdf),str(path)],capture_output=True,check=True)
        from io import BytesIO
        with Image.open(BytesIO(path.with_suffix('.pgm').read_bytes())) as im:ink=np.asarray(im)<198
    tree=sh.STRtree(lines);records=[]
    for shape in shapes:
        region=shape.difference(other)
        if region.area<1.e-8:continue
        def mask(edge,clearance):
            hole=region.buffer(-edge)
            for j in tree.query(hole,predicate='intersects'):
                hole=hole.difference(lines[j].buffer(clearance))
            return hole
        holes=mask(.42,.45);n=0
        if not holes.is_empty:
            x0,y0,x1,y1=holes.bounds
            xx,yy=np.meshgrid(np.arange(int(10*x0),int(10*x1)+1),np.arange(int(10*y0),int(10*y1)+1))
            valid=sh.contains_xy(holes,(xx+.5)/10,(yy+.5)/10)
            n=int(valid.sum());dark=int(ink[2969-yy[valid],xx[valid]].sum())
        if n<30:
            # A thin island needs a local high resolution scan, never an empty pass.
            holes=mask(.30,.32)
            require(not holes.is_empty,'VOID_NO_SAFE_INTERIOR')
            x,y,X,Y=holes.bounds
            x0=int(40*x)-2;y0=int(40*(297-Y))-2
            w=int(40*(X-x))+5;h=int(40*(Y-y))+5
            require(0<w*h<24000000,'VOID_REQUIRES_TILING')
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'narrow'
                subprocess.run(['pdftoppm','-singlefile','-r','1016','-gray','-x',str(x0),'-y',str(y0),
                                '-W',str(w),'-H',str(h),str(pdf),str(path)],capture_output=True,check=True)
                with Image.open(BytesIO(path.with_suffix('.pgm').read_bytes())) as im:detail=np.asarray(im)<198
            xx,yy=np.meshgrid(np.arange(w),np.arange(h))
            valid=sh.contains_xy(holes,(xx+x0+.5)/40,297-(yy+y0+.5)/40)
            n=int(valid.sum());dark=int(detail[valid].sum())
        require(n>=30,'VOID_TOO_SMALL')
        require(dark<=max(2,.003*n),'VOID_INK '+str((dark,n)))
        records.append(dict(usable=n,dark=dark))
    return records
