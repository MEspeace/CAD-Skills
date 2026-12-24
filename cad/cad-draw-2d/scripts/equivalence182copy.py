"""Materialize a new ellipse-preserving DXF. The original drawing and STEP remain untouched."""
import math
import os
import shutil
import tempfile
from pathlib import Path
import json
import ezdxf
import numpy as np
import shapely as sh
from geom190 import review, UNITS, CURVES, drawing_points
from geom190model import require,digest


def _geometry(entity,unit):
    if entity.dxftype() in CURVES:
        return drawing_points(entity,unit)
    return None


def _same(entity,other,unit,ignore_layer=False):
    require(entity.dxftype()==other.dxftype(),'KIND_DRIFT')
    if not ignore_layer:
        require(entity.dxf.layer==other.dxf.layer,'LAYER_DRIFT')
    for name in ('linetype','color','lineweight','invisible','ltscale'):
        require(getattr(entity.dxf,name)==getattr(other.dxf,name),'STYLE_DRIFT')
    a=_geometry(entity,unit);b=_geometry(other,unit)
    if a is not None:
        require(a.shape==b.shape and np.max(abs(a-b))<1.e-7,'COORDINATE_DRIFT')
    else:
        keys=entity.dxfattribs().keys()|other.dxfattribs().keys()
        require(all(getattr(entity.dxf,k)==getattr(other.dxf,k) for k in keys),'NONCURVE_DRIFT')
        if entity.dxftype()=='MTEXT':
            require(entity.text==other.text,'MTEXT_DRIFT')


def normalized(step,dxf,views,witness,out,*,origin_dxf=None,tol_mm=.025):
    from equivalence182 import _process
    out=Path(out)
    original=Path(origin_dxf or dxf)
    require(out.suffix.lower()=='.dxf' and not out.exists(),'NEW_DXF_ONLY')
    source=digest(original)
    require(witness and witness.get('dxf_sha256')==source,'UNBOUND_OR_CHANGED_EXPORT')
    raw=review(step,dxf,views,tol_mm=tol_mm)
    base,edits=_process(step,dxf,views,raw,tol_mm,witness)
    require(edits,'NO_VERIFIED_CONICS')
    src=ezdxf.readfile(original)
    annotated=ezdxf.readfile(dxf)
    original_doc=ezdxf.readfile(original)
    unit=UNITS[src.units]
    old={e.dxf.handle:e for e in original_doc.modelspace()}
    tagged={e.dxf.handle:e for e in annotated.modelspace()}
    require(src.units==annotated.units and set(old)==set(tagged),'REASSIGNMENT_SCOPE')
    for h,e in old.items():
        _same(e,tagged[h],unit,True)
    changes=[]
    for h,(proof,ideal,view) in edits.items():
        entity=src.entitydb[h]
        require(not entity.has_extension_dict and not entity.xdata and not entity.reactors,'PROTECTED_ENTITY')
        center=(np.array(proof['centre_mm'])*view['scale']+view['origin_mm'])/unit
        major=np.array(proof['major_axis_mm'])*view['scale']/unit
        start,end=proof['start'],proof['end']
        a=start%math.tau
        b=math.tau if abs(end-start-math.tau)<1.e-7 else end%math.tau
        props={key:getattr(entity.dxf,key) for key in ('layer','color','linetype','lineweight','ltscale','invisible')}
        model=src.modelspace()
        index=next(i for i,e in enumerate(model) if e is entity)
        model.delete_entity(entity)
        src.entitydb.purge()
        new=model.add_ellipse(center,major,proof['ratio'],start_param=a,end_param=b,dxfattribs=props)
        require(src.entitydb.reset_handle(new,h),'HANDLE')
        require(model.entity_space.pop(-1) is new,'APPEND_ORDER')
        model.entity_space.insert(index,new)
        changes.append(dict(handle=h,before=proof['primitive'],after='ELLIPSE',evidence=proof))
    with tempfile.TemporaryDirectory(prefix='ell182-') as temp:
        target=Path(temp)/'copy.dxf';src.saveas(target)
        check=ezdxf.readfile(target)
        new={e.dxf.handle:e for e in check.modelspace()}
        require(list(old)==list(new) and check.units==src.units,'REOPEN_IDENTITY')
        for h,e in new.items():
            if h in edits:
                proof,ideal,v=edits[h]
                require(e.dxftype()=='ELLIPSE' and e.dxf.layer==old[h].dxf.layer,'WRONG_ELLIPSE')
                locus=sh.LineString((drawing_points(e,unit)-v['origin_mm'])/v['scale'])
                require(ideal.hausdorff_distance(locus)<tol_mm/2,'ELLIPSE_PROJECTION_DRIFT')
            else:
                _same(old[h],e,unit)
            e.dxf.layer=tagged[h].dxf.layer
        for layer in annotated.layers:
            if layer.dxf.name not in check.layers:
                check.layers.new(layer.dxf.name)
        derived=Path(temp)/'tagged.dxf'
        check.saveas(derived)
        reviewed,_=_process(step,derived,views,review(step,derived,views,tol_mm=tol_mm),tol_mm,witness)
        require(reviewed['status']=='REVIEW','RECHECK_HAS_UNRESOLVED_GEOMETRY')
        require(digest(original)==source and digest(step)==raw['source'] and digest(dxf)==raw['dxf'],'INPUT_CHANGED')
        target_hash=digest(target)
        out.parent.mkdir(exist_ok=True,parents=True)
        with target.open('rb') as r,out.open('xb') as w:
            shutil.copyfileobj(r,w)
        require(digest(out)==target_hash,'COPY_DRIFT')
    return dict(status='REVIEW',approved=False,source_sha256=source,dxf_sha256=target_hash,
                checks=reviewed['counts'],remaining=reviewed['equivalence']['remaining_ids'],
                original_flags=base['equivalence']['raw_ids'],unchanged=len(old)-len(changes),changes=changes)
