"""Generate independent, marked magnifications for crowded hidden traces. Never replace source views."""
from pathlib import Path
import math
import numpy as np
import shapely as sh
import ezdxf
from .drawing import base_doc,FAC,style
from .ledger import read,write,require,file_hash
from .dash182 import analyze
from hidden182 import sequence
from native14 import backend

def check_paths(A,B):
    require(A.keys()==B.keys(),'DETAIL_HANDLES')
    for key,e in A.items():
        x=B[key]
        require(x.dxftype()==e.dxftype() and style(e)==style(x),'DETAIL_STYLE')
        if e.dxftype()=='LWPOLYLINE':
            require(e.dxf.flags==x.dxf.flags and len(e)==len(x) and np.allclose(e.get_points(),x.get_points(),rtol=0,atol=1e-7),'DETAIL_PATH_CHANGED')
        if e.dxftype()=='TEXT':require(e.dxf.text==x.dxf.text and e.dxf.insert.isclose(x.dxf.insert,abs_tol=1e-7),'DETAIL_CAPTION')

def details(folder,out,dll):
    from geom190 import drawing_points
    src=Path(folder);dst=Path(out);cfg=read(src/'contract.json')
    dxf=src/'native/readback.dxf';pdf=src/'native/sheet.pdf'
    report=analyze(pdf,dxf,cfg);items=[(r['layer'],b) for r in report for b in r['unresolved']]
    if not items:return dict(approved=False,status='NO_LONG_TRACE_ALERT')
    doc,entities=base_doc(dxf);f=FAC[doc.units];s=cfg['scale']
    views={v['hidden_layer']:v for v in cfg['views'] if v.get('hidden_layer')}
    paths={}
    for e in entities.values():
        if e.dxf.layer in views or any(e.dxf.layer==v['layer'] for v in views.values()):
            paths.setdefault(e.dxf.layer,[]).append(drawing_points(e,f)/s)
    results=[]
    for start in range(0,len(items),6):
        dest=dst/('detail-'+str(1+start//6));dest.mkdir(parents=True,exist_ok=False)
        a=ezdxf.new('R2013',setup=True,units=4);ms=a.modelspace()
        a.linetypes.add('DASH182',pattern=[4.,3.,-1.])
        a.layers.add('PANEL',color=7,lineweight=18)
        a.layers.add('CONTOUR',color=7,lineweight=35)
        a.layers.add('OCCLUDED',color=7,lineweight=18,linetype='DASH182')
        def caption(x,y,t,height=3.5):
            ms.add_text(t,height=height,dxfattribs={'layer':'PANEL'}).set_placement((x,y))
        def border(x,y,X,Y):
            ms.add_lwpolyline([(x,y),(X,y),(X,Y),(x,Y)],close=True,dxfattribs={'layer':'PANEL'})
        caption(15,401,'TRACE REVIEW   /   '+cfg['number']+'    '+cfg['name'],5)
        caption(15,391,'LEFT   LOCAL GEOMETRY      /      RIGHT   ISOLATED HIDDEN PATH       /       CLIPPED REVIEW WINDOWS ONLY')
        caption(15,9,'SOURCE    '+file_hash(dxf)[:14].upper()+'      /      PAGE POSITIONS IN MM      /      NOT A DIMENSIONED VIEW')
        log=[];targets=[]
        for i,(layer,b) in enumerate(items[start:start+6]):
            view=views[layer];lo,hi=np.array(b['box_mm']);c=(lo+hi)/2
            x=15+286*(i%2);y=266-122*(i//2)
            zoom=max(z for z in (16,12,10,8,6,5,4,3,2,1,.5,.25,.1) if np.max((hi-lo)*z)<91.)
            caption(x,y+107,'D%02d   %s  /  %s   +   %.1f, %.1f   /   %g x PAPER'%(start+i+1,view['id'],layer,c[0],c[1],zoom))
            def transform(p,offset):return (p-c)*zoom+[x+65+offset,y+50]
            border(x,y,x+130,y+100);border(x+136,y,x+266,y+100)
            cut=sh.box(x+1,y+1,x+129,y+99)
            for role,group in [(view['layer'],'CONTOUR'),(layer,'OCCLUDED')]:
                for p in paths.get(role,[]):
                    geom=sh.LineString(transform(p,0))
                    if not cut.intersects(geom):continue
                    for g in sh.get_parts(geom.intersection(cut)):
                        if g.geom_type=='LineString' and g.length>1e-7:
                            ms.add_lwpolyline(g.coords,dxfattribs={'layer':group,'flags':128 if role==layer else 0})
            target=[z for z in sequence([p*s for p in paths[layer]]) if np.allclose(np.array([z.min(0),z.max(0)])/s,[lo,hi],atol=.00008,rtol=0) and abs(sh.LineString(z).length/s-b['length_mm'])<1e-6]
            require(len(target)==1,'UNRESOLVED_ISOLATION')
            name='TRACE'+str(i+1)
            a.layers.add(name,color=7,lineweight=25,linetype='DASH182')
            ms.add_lwpolyline(transform(target[0]/s,136),dxfattribs={'layer':name,'flags':128})
            targets.append(dict(hidden_layer=name,hidden_sequence='CONTINUOUS_DASH'))
            log.append(dict(view=view['id'],layer=layer,box_mm=b['box_mm'],paper_zoom=zoom,points=len(target[0])))
        a.saveas(dest/'detail.dxf');n=dest/'native'
        backend(dest/'detail.dxf',n,dict(scale=1.,paper=[594,420],frames=[],rows=[],table=[0,0],widths=[],census180=True),dll)
        _,A=base_doc(dest/'detail.dxf');_,B=base_doc(n/'readback.dxf')
        check_paths(A,B)
        proof=analyze(n/'sheet.pdf',n/'readback.dxf',dict(views=targets,scale=1.,paper=[594,420],mm_per_unit=1.))
        ok=len(proof)==len(log) and all(not p['unresolved'] and not p['style'] and p['gaps']>0 for p in proof)
        result=dict(status='REVIEW' if ok else 'HOLD',scope='ISOLATED_TRACE_ONLY',approved=False,source=file_hash(dxf),
                    dwg=file_hash(n/'sheet.dwg'),pdf=file_hash(n/'sheet.pdf'),targets=log,checks=proof)
        write(dest/'review.json',result);results.append(result)
    return dict(status='HOLD',scope='ORIGINAL_SHEET',approved=False,details=results)
