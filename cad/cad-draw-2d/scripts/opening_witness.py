"""Source-backed horizontal sections through axis-aligned rectangular wall hosts.
For explicit project evidence only. Preserve both the raw and analytical result.
"""
import itertools,math
from pathlib import Path
import numpy as np
import shapely as sh
from native14 import digest
from ifc_cut import extract,grouped

def box8(points):
    a,b=points.min(0),points.max(0)
    if len(points)!=8 or len(np.unique(points,axis=0))!=8 or not np.all((abs(points-a)<1e-5)|(abs(points-b)<1e-5)):
        raise ValueError('not an axis-aligned box')
    return a,b
def host_slice(model,rule,level):
    import ifcopenshell.geom as geom
    cfg=geom.settings();cfg.set('use-world-coords',True);cfg.set('disable-opening-subtractions',True)
    def vertices(element):
        obj=geom.create_shape(cfg,element)
        return np.array(obj.geometry.verts).reshape(-1,3)*1000
    wall=model.by_id(rule['host'])
    lo,hi=box8(vertices(wall));shape=sh.box(*lo[:2],*hi[:2])
    if not wall.is_a('IfcWall') or not lo[2]<level<hi[2]:raise ValueError('not an intersected wall')
    evidence=[]
    for rel in wall.HasOpenings:
        obj=rel.RelatedOpeningElement
        p=vertices(obj);record=dict(id=obj.id(),name=obj.Name)
        a,b=p.min(0),p.max(0)
        if a[1]>lo[1]+1e-6 or b[1]<hi[1]-1e-6:raise ValueError('partial depth opening')
        if str(obj.id()) in rule.get('arches',{}):
            data=rule['arches'][str(obj.id())]
            cx,z,r=data['centre_x'],data['spring_z'],data['radius']
            curve=p[p[:,2]>=z-1.e-5]
            err=abs(np.hypot(curve[:,0]-cx,curve[:,2]-z)-r)
            lower=p[p[:,2]<z-1.e-5]
            if (r<=0 or len(np.unique(curve[:,0]))<7 or err.max()>.01 or
                np.max(abs(np.array([a[0],b[0]])-[cx-r,cx+r]))>.01 or
                not np.all(abs(abs(lower[:,0]-cx)-r)<.01) or not z<=level<z+r):
                raise ValueError('declared arch unsupported by IFC')
            half=math.sqrt(r*r-(level-z)**2);x1,x2=cx-half,cx+half
            record.update(kind='authored semicircle',max_sample_residual_mm=float(err.max()),half_chord_mm=half)
        else:
            a,b=box8(p);x1,x2=a[0],b[0]
            if min(abs(a[2]-level),abs(b[2]-level))<1.e-6:
                if rule.get('sill_policy')!='closed_material':raise ValueError('ambiguous coplanar sill or head')
                evidence.append(dict(**record,kind='coplanar contact',z_mm=level));continue
            if not a[2]<level<b[2]:continue
            record['kind']='through opening'
        shape=shape.difference(sh.box(x1,lo[1]-1,x2,hi[1]+1));evidence.append(record)
    return shape.boundary,evidence

def recut(file,manifest,method='solid'):
    import ifcopenshell
    if digest(file)!=manifest['model_sha256'] or not manifest.get('source_sha256'):raise ValueError('revision mismatch')
    level=manifest['level_mm'];target=manifest['host'];others=[];hit=[]
    def retain(j,i,edges):
        (hit if i==target else others).extend(edges)
    raw,report=extract(file,[dict(axis=2,level_mm=level,types=['IfcWall'])],method,on_cut=retain)
    if not hit or report['failures'] or report['no_representation']:raise ValueError('incomplete original section')
    cap,events=host_slice(ifcopenshell.open(str(file)),manifest,level)
    return raw[0],sh.union_all([grouped(others),cap],grid_size=1.e-5),events
