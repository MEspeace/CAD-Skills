"""Build neutral drawing-space witnesses only from an independent model and view registration.
Each witness is in mm, with no original drawing geometry or list of injected faults.
"""
from pathlib import Path
import math
import shapely as sh
from shapely.affinity import translate
from native14 import digest
LAYERS=('MC-PRIMARY','MC-SECTION')
def witness(model,view):
    if digest(Path(model))!=view['source_sha256']:raise ValueError('model revision differs')
    if tuple(view['managed_layers'])!=LAYERS or view['unit'] not in ('in','mm'):raise ValueError('unsupported layer registration or units')
    origins=view['origin_mm']
    if len(origins)!=2 or any(len(p)!=2 or not all(math.isfinite(i) for i in p) for p in origins):raise ValueError('invalid view placement')
    if view['kind']=='step':
        from outline_guard import model_witness
        plan=view['route']
        data=dict(source_sha256=view['source_sha256'],kind=plan['kind'],plan=plan)
        sheet=dict(projection_origin_mm=origins[0],section_origin_mm=origins[1],split=False)
        result=model_witness(Path(model),data,sheet)
        refs=[result['view0.'],result['view1.']]
        report=dict(method='STEP / front half-space subtraction followed by HLR and planar clipping')
        tolerance=.01
    elif view['kind']=='ifc':
        from ifc_cut import extract
        planes=view['planes']
        if len(planes)!=2:raise ValueError('two IFC cuts required')
        sections,report=extract(Path(model),planes,'solid')
        if report['failures'] or report['no_representation']:raise ValueError('incomplete IFC geometry, hold for review')
        refs=[translate(g,*p) for g,p in zip(sections,origins)]
        tolerance=.05
    else:raise ValueError('unknown reference type')
    if any(not geom.is_valid or geom.is_empty or geom.length<1.e-4 for geom in refs):raise ValueError('empty witness')
    if digest(Path(model))!=view['source_sha256']:raise ValueError('model changed during extraction')
    return dict(zip(LAYERS,refs)),report,tolerance

def corroborate(model,view):
    """A second computation from the registered source only, without an original drawing."""
    if digest(Path(model))!=view['source_sha256']:raise ValueError('wrong source model')
    from ifc_cut import grouped
    if view['kind']=='step':
        import numpy as np
        from derive14 import projection,load,cut
        body,solids=load(model)
        if len(solids)!=1:raise ValueError('single solid required')
        route=view['route'];u,_,z=np.array(route['axes'])
        pieces,back,_=cut(solids[0],route)
        geoms=[grouped(projection(body,z,u)),grouped(back+[p for part in pieces for p in [part['outer']]+part['holes']])]
    else:
        from ifc_cut import extract
        geoms,evidence=extract(model,view['planes'],'mesh')
        if evidence['failures'] or evidence['no_representation']:raise ValueError('incomplete secondary model')
    return {layer:translate(g,*p) for layer,g,p in zip(LAYERS,geoms,view['origin_mm'])}
