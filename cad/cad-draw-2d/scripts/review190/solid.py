"""Native SOLIDWORKS adapters. Use actual view transforms and sheet-space DXF, never a layout constant."""
from .ledger import read,write,Ledger,file_hash,require
from .drawing import base_doc,graphics,FAC,signature
from .models import native_et,geometry
from .printcheck import render
from pathlib import Path
import re,math,tempfile
import numpy as np

def inspect_sw(out,*,source,et,step=None,views=None,dxf=None,pdf=None,drawing=None,tree=None,prior=None,witness=None,normalize=False):
    files=locals().copy();files.pop('out');files.pop('normalize')
    j=Ledger(files,out,'SW_NATIVE')
    native_et(j,et,prior,source)
    if tree:
        r=read(tree);features=r['features'];j.expect('HISTORY',range(len(features)))
        for i,x in enumerate(features):
            unknown=x.get('type')=='ProfileFeature' and x.get('constraint')!=3
            j.put('HISTORY',i,'FLAG' if x.get('error') else 'UNKNOWN' if unknown or x.get('warn') else 'OK',x,'native tree rebuild and sketch state')
        if r.get('under'):j.issue('UNDERDEFINED_SKETCHES',r['under'])
    if not views:
        if step:geometry(j,Path(step),None,None)
        return j.seal()
    require(step and dxf and pdf and drawing,'INCOMPLETE_SW_SET')
    spec=read(views);require(Path(source).name==spec['source'],'DOCUMENT_MISMATCH')
    native_views=read(witness) if witness else None
    if native_views is not None:
        require(native_views['source']==Path(drawing).name and native_views['sha256']==file_hash(drawing),'SW_WITNESS_DRAWING')
        require(native_views.get('dxf_sha256')==file_hash(dxf) and native_views.get('step_sha256')==file_hash(step),'UNBOUND_EXPORT')
        for key,path in (('pdf_sha256',pdf),('view_readback_sha256',views)):
            if key in native_views:require(native_views[key]==file_hash(path),'SW_WITNESS_'+key)
        require(len(native_views['views'])==len(spec['views'])>0,'WITNESS_VIEW_COUNT')
        for original,fresh in zip(spec['views'],native_views['views']):
            require(fresh['model_sha256']==file_hash(source) and fresh['source']==Path(source).name and
                    fresh['config']==original['configuration'] and fresh['name']==original['name'],'MODEL_OR_CONFIG_CHANGED')
    require(not normalize or native_views is not None,'NATIVE_VIEW_EVIDENCE_REQUIRED')
    paper=[n*1000 for n in spec['paper'][5:7]];words=render(j,pdf,dict(paper=paper)) or []
    doc,entities=base_doc(dxf);unit=FAC[doc.units]
    names=[];dims={};candidates=[];all_views=spec['views'];j.expect('SW_VIEW',range(len(all_views)))
    for i,v in enumerate(all_views):
        a=v['transform'];s=v['scale'];frame=np.array(a[:9]).reshape(3,3).T
        require(np.isfinite(frame).all() and s>0 and abs(a[12]-s)<1e-8,'VIEW_TRANSFORM')
        layer='SW_VIEW_'+str(i);hidden=layer+'_HIDDEN'
        for l in (layer,hidden):
            require(l not in doc.layers,'REVIEW_LAYER_EXISTS')
            doc.layers.new(l)
        names.append(dict(id='SW'+str(i),layer=layer,hidden_layer=hidden if i!=len(all_views)-1 or v.get('show_hidden') else None,
            scale=s,origin_mm=[a[9]*1000,a[10]*1000],frame=frame.tolist(),mm_per_unit=unit))
        candidates.append(np.array(v['outline'])*1000)
        j.put('SW_VIEW',i,'OK',dict(name=v['name'],pose=a,scale=s,bounds=v['outline']), 'recorded drawing transform')
        for n,c in enumerate(v['dimensions']):
            dims[(i,n)]=c
    dspace={h:e for h,e in entities.items() if e.dxftype()=='DIMENSION'}
    j.expect('DIMENSION',dspace);j.expect('ENTITY',entities);checked=set();covered=set();paper_used=set()
    import geom190
    for h,e in entities.items():
        ty=e.dxftype();orig=e.dxf.layer;sig=signature(e);owners=[]
        if ty in geom190.CURVES:
            pts=geom190.drawing_points(e,unit)
            for i,b in enumerate(candidates):
                if (pts.min(axis=0)>=b[:2]-.01).all() and (pts.max(axis=0)<=b[2:]+.01).all():owners.append(i)
            if len(owners)==1:
                view=names[owners[0]]
                hid='HIDDEN' in e.dxf.linetype.upper()
                if hid and not view['hidden_layer']:view['hidden_layer']=view['layer']+'_HIDDEN'
                e.dxf.layer=view['hidden_layer'] if hid else view['layer']
                covered.add(h)
        j.put('ENTITY',h,'UNKNOWN' if len(owners)>1 or (ty in geom190.CURVES and not owners) else 'OK',
            dict(type=ty,layer=orig,views=owners,signature=sig),'entity ownership')
    for h,e in dspace.items():
        p=np.asarray(e.dxf.text_midpoint)[:2]*unit
        near=[(k,d) for k,d in dims.items() if np.linalg.norm(np.asarray(d['position'][:2])*1000-p)<.1]
        status='UNKNOWN';details=dict(handle=h,display=graphics(e),position_mm=p.tolist(),override=e.dxf.text)
        if len(near)==1 and near[0][0] not in checked:
            (i,n),target=near[0];checked.add((i,n))
            s=names[i]['scale'];m=float(e.get_measurement())*unit/s;value=target['mm']
            ok=abs(m-value)<.0002 and abs(target['raw_m']*1000-value)<.00001 and e.dxf.text in ('','<>',None)
            got=[(math.dist([x,y],p),idx,t) for idx,(x,y,t) in enumerate(words) if idx not in paper_used and math.dist([x,y],p)<4.]
            label=None
            if got:
                _,idx,label=min(got);paper_used.add(idx)
                ok=ok and label.strip() in [v.strip() for v in target['display']]
            details.update(id=target['id'],measured_mm=m,expected_mm=value,raw_m=target['raw_m'],paper_text=label,
                native_display=target['display'],factor=e.override().get('dimlfac'))
            if not details['display'] or not label:status='UNKNOWN' if ok else 'FLAG'
            else:status='OK' if ok and details['display']==[x.strip() for x in target['display']] else 'FLAG'
        row=j.put('DIMENSION',h,status,details,'SW metres, view scale, native reading and plot',['ENTITY/'+h])
        j.dims.append(dict(id='D'+h,kind='dim',token=row['token'],data=details))
    for i,n in dims.keys()-checked:j.put('MISSING_DIM',str(i)+'-'+str(n),'FLAG',dims[(i,n)],'unmapped SW dimension')
    if not dims:j.issue('NO_DIMENSION_REQUIREMENTS')
    j.meta['sw_ownership']=dict(strokes=len(covered),views=len(names),dimensions=len(dims))
    # Assign temporary layers only to a disposable read-only interpretation of the original geometry.
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'views.dxf';doc.saveas(p)
        report=geometry(j,Path(step),p,names,witness=native_views)
        if normalize:
            from equivalence182 import normalize_curves
            candidate=j.out/'normalized.dxf'
            proof=normalize_curves(step,p,names,native_views,candidate,origin_dxf=dxf)
            write(j.out/'curve-review.json',proof)
            j.meta['normalization']=dict(status=proof['status'],approved=False,changed=len(proof.get('changes',[])),reason=proof.get('reason'),remaining=proof.get('remaining'))
            if proof['status']!='REVIEW':j.issue('UNRESOLVED_NORMALIZATION',proof.get('reason'))
    return j.seal()
