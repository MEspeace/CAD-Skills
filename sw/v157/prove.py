"""Native SW replica verification using the untouched external solid as the geometric reference."""
from pathlib import Path
import importlib.util,sys,re,hashlib,io,json,copy,math,tempfile,subprocess
from collections import Counter
from functools import lru_cache
import ezdxf,shapely as sh,numpy as np
from recover import *
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('prior156',ROOT/'sw/v156/verify.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
from silhouette import project,decompose,gaps,compare
from mc_intersection import section
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.gp import gp_Pnt
require=check
normal,check_value=prior.normal,prior.check_value

def dimensions(row,x,name,us,doc,t,d1):
    unit=25.4 if us else 1.
    target={'Thickness@Blank':t};seen={};texts=[]
    holes=Counter(p['diameter'] for p in x['holes'])
    prefixes={'Thickness@Blank':''}
    for i,(dia,cnt) in enumerate(sorted(holes.items()),1):
        key='BoreDia%d@Bores%dSketch'%(i,i)
        target[key]=d1 if i==1 else dia
        prefixes[key]=((str(cnt)+('X' if us else '-')) if cnt>1 else '')+'Ø'
    candidates=list(doc.modelspace().query('DIMENSION'))
    for ix,v in enumerate(row['views']):
        for dim in v['dimensions']:
            k,owner,model=dim['id'].split('@');key=k+'@'+owner
            require(key in target and key not in seen and model==name+'.Part','MODEL_REFERENCE')
            require(ix==(0 if owner.endswith('Sketch') else 1),'WRONG_VIEW')
            require(dim['visible']==1 and not dim['dangling'] and not dim['manual'],'UNLINKED_OR_OVERRIDE')
            require(dim['unitCode']==(3 if us else 0),'OVERRIDDEN_UNIT')
            mm=target[key]
            require(max(abs(dim[f]-mm) for f in ['linkedMM','mm'])<2e-5,'PARAMETER_VALUE')
            prefix=prefixes[key]
            require(normal(dim['prefix'])==prefix,'PREFIX')
            check_value(''.join(dim['txt']),prefix,mm,unit)
            pos=np.array(dim['position'][:2])*1000
            require(all(np.linalg.norm(pos-xy)>5 for xy in texts),'DUPLICATE_OR_OVERLAPPING')
            texts.append(pos)
            matches=[e for e in candidates if np.linalg.norm(np.array(e.dxf.text_midpoint)[:2]*unit-pos)<.05]
            require(len(matches)==1,'MEASUREMENT_LOCATION '+k)
            ent=matches[0];candidates.remove(ent)
            require(abs(ent.get_measurement()*unit/v['scale']-mm)<.00002,'MEASUREMENT_GEOMETRY')
            require(normal(ent.dxf.text)==prefix.replace('Ø','')+'<>','VALUE_REPLACED')
            printed=''.join(t.dxf.text for t in ent.virtual_entities() if t.dxftype() in ('TEXT','MTEXT'))
            check_value(printed,prefix,mm,unit)
            seen[key]=mm
    require(seen.keys()==target.keys() and not candidates,'INCOMPLETE_DIMENSIONS')
    return seen


def arrow_check(row,doc,unit,level):
    v=row['views'];sec=v[4]['section'];expect=np.array(v[0]['position'])*1000
    lines=np.array(sec['line']).reshape(-1,2,3)[:,:,:2]*v[0]["scale"]*1000+expect
    arrows=np.array(sec['arrows']).reshape(-1,2,3)[:,:,:2]*1000
    require(len(arrows)==2 and all(abs(arr[0,0]-arr[1,0])<.001 and arr[0,1]>arr[1,1]+1 for arr in arrows),'ARROW_DIRECTION')
    y=expect[1]+level*v[0]["scale"]
    require(all(min(abs(arr[:,1]-y))<.001 for arr in arrows),'ARROW_NOT_AT_CUT')
    targets=list(np.vstack([lines,arrows]));remove=[];tips=list(arrows[:,1])
    for e in doc.modelspace():
        if e.dxf.layer!='0':continue
        if e.dxftype()=='LINE':
            pair=np.array([e.dxf.start,e.dxf.end])[:,:2]*unit
            for i,planned in enumerate(targets):
                if np.max(abs(pair-planned))<.0001:
                    targets.pop(i);remove.append(e);break
        elif e.dxftype()=='MTEXT':
            require(e.plain_text()=='A','EXTRA_TEXT');remove.append(e)
        elif e.dxftype()=='SOLID' or (e.dxftype()=='INSERT' and e.dxf.name in ('_Open30','_Closed')):
            if e.dxftype()=='SOLID':
                tri=np.asarray(e.vertices())[:,:2]*unit
                tip=tri[np.argmin(tri[:,1])]
                require(np.count_nonzero(tri[:,1]>tip[1]+1)==2,'REVERSED_TIP')
            else:
                tip=np.array(e.dxf.insert)[:2]*unit
                vertices=[np.array(t)[:2]*unit for l in e.virtual_entities() for t in [l.dxf.start,l.dxf.end]]
                require(min(p[1] for p in vertices)>tip[1]-.001 and max(p[1] for p in vertices)>tip[1]+1,'OPEN_ARROW')
            indexes=[i for i,pt in enumerate(tips) if np.linalg.norm(pt-tip)<.003]
            require(len(indexes)==1,'ARROW_TIP');tips.pop(indexes[0]);remove.append(e)
    require(not targets and not tips,'MISSING_CUT_SYMBOL')
    return remove


from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2,gp_Dir
def expect(step,job,t,d1):
    require(sha(step)==job['sha256'],'SOURCE_REVISION')
    src=canon(solid(step),job['coordinates'])
    b=bounds(src)
    require(abs(b[0,2])<.00002 and abs(b[1,2]-job['thick'])<.00002,'THICKNESS_REF')
    if abs(t-job['thick'])<1.e-7 and (not job['holes'] or abs(job['holes'][0]['diameter']-d1)<1.e-7):return src
    start=[]
    for e in each(src,TopAbs_FACE):
        f=TopoDS.Face(e)
        if abs(bounds(f)[:,2]).max()<.00002:start.append(f)
    require(len(start)==1,'AMBIGUOUS_BASE')
    body=BRepPrimAPI_MakePrism(start[0],gp_Vec(0,0,t)).Shape()
    if job['holes'] and d1>job['holes'][0]['diameter']+1e-7:
        for h in job['holes']:
            if h['diameter']!=job['holes'][0]['diameter']:continue
            axis=gp_Ax2(gp_Pnt(*h['center'],-1),gp_Dir(0,0,1))
            tool=BRepPrimAPI_MakeCylinder(axis,d1/2,t+2).Shape()
            op=BRepAlgoAPI_Cut(body,tool)
            require(op.IsDone(),'CYLINDER_REBUILD')
            body=op.Shape()
    return body

def center_check(doc,unit,job,v):
    centers=[a['center'] for a in job['holes']]
    xy=np.array(v['transform'][9:11])*1000
    inserts=[e for e in doc.modelspace().query('INSERT') if e.dxf.name.startswith('SW_CENTERMARKSYMBOL_')]
    size=0
    for c in centers:
        location=xy+np.array(c)*v['scale']
        markers=[e for e in inserts if np.linalg.norm(np.array(e.dxf.insert)[:2]*unit-location)<.005]
        require(markers,'MISSING_CENTER '+str(c))
        lines=[e for g in markers for e in g.virtual_entities() if e.dxftype()=='LINE']
        vec=np.array([np.array(t.dxf.end)[:2]-np.array(t.dxf.start)[:2] for t in lines])
        require(len(lines)>=2 and np.linalg.matrix_rank(vec,tol=1e-7)==2,'LOST_CENTER_CROSS')
        size+=1
    return size

def figure(home,j,t,source,mutants=False,diameter=None):
    d=ezdxf.readfile(home/'sheet.dxf');row=read(home/'views.json')
    us=j['profile']=='US-M';f=25.4 if us else 1.;name=j['id']
    require(row['profile']==j['profile'] and row['projection']==j['projection'] and row['sha256']==j['sha256'] and row['part']==name+'.SLDPRT','IDENTITY')
    require(d.units==(1 if us else 4) and row['unit']==('in' if us else 'mm'),'DXF_UNITS')
    require(all(not e.dxf.invisible and not d.layers.get(e.dxf.layer).is_off() and not d.layers.get(e.dxf.layer).is_frozen() and d.layers.get(e.dxf.layer).dxf.plot for e in d.modelspace()),'DISABLED')
    notes=[' '.join(t.plain_text().split()) for t in d.modelspace().query('MTEXT')]
    require(any(j['profile']+' / '+j['projection'].upper()+' ANGLE / '+row['unit'] in s for s in notes) and any(j['sha256'][:12].upper() in s for s in notes),'TITLE')
    v=row['views'];s=j['scale'];first=j['projection']=='first'
    require(len(v)==5 and (row['properties'][4]!=0)==first and row['properties'][0]==(2 if us else 8),'PAGE')
    side=1 if first else -1;top=[1,0,0,0,0,1,0,-1,0]
    for item,angles in zip(v,([1,0,0,0,1,0,0,0,1],top,[0,0,-side,0,1,0,side,0,0],None,top)):
        require(abs(item['scale']-(s if angles else s*.8))<1.e-7,'SCALE')
        if angles:require(np.allclose(item['transform'][:9],angles,atol=1.e-7),'PROJECTION_METHOD')
    sec=v[4]['section'];level=j['level']
    require(sec and sec['label']=='A' and max(abs(np.array(sec['line'][1::3])*1000-level))<.00002,'CUT_LOCATION')
    base=j['holes'][0]['diameter'] if j['holes'] else 0
    if diameter is None:diameter=j['editDia'] if abs(t-j['edit'])<1e-7 else base
    require(abs(row['diameter']-diameter)<.00002 and abs(row['thickness']-t)<.00002,'DRIVER_MISMATCH')
    sizes=dimensions(row,j,name,us,d,t,diameter)
    from leader157 import conflicts
    clashes=conflicts(row,d)
    require(not clashes,'READABILITY '+','.join(clashes))
    centers=center_check(d,f,j,v[0])
    remove=arrow_check(row,d,f,level)
    current=solid(home/'body.step');target=expect(source,j,t,diameter)
    volumes=match(target,current)
    M=2*max(j['extent'])+100
    op=BRepAlgoAPI_Common(target,BRepPrimAPI_MakeBox(gp_Pnt(-M,-M,-M),gp_Pnt(M,level,M)).Shape())
    require(op.IsDone(),'CLIP')
    ref={i:project(op.Shape() if i==4 else target,v[i]) for i in (0,1,2,4)}
    edges=section(target,[0,1,0],level,[1,0,0],[0,0,-1],sag=.0003)
    hatch=[sh.LineString(np.asarray(l)*s+np.asarray(v[4]['transform'][9:11])*1000) for l in edges]
    marks=prior.fills(v,d,f,hatch)
    for e in remove:d.modelspace().unlink_entity(e)
    paths=decompose(d,v)
    prior.contours(paths,ref,v)
    dots=prior.ink(home/'sheet.pdf',row['properties'],paths)
    return dict(dimensions=sizes,volume=measure(current),missing=volumes[0],extra=volumes[1],centers=centers,
                hatch_edges=marks,printed=dots,tree=row['tree'],projection=4)

if __name__=='__main__':
    folder=Path(sys.argv[1]);cases=read(folder.parent/'plan/jobs.json')
    for j in cases:
        path=folder/j['id'];source=folder.parent/'candidates'/(j['id']+'.step')
        for tag,t in [('R00',j['thick']),('R01',j['edit']),('R02',j['thick'])]:
            home=path/tag
            if not (home/'sheet.pdf').exists():continue
            try:
                print(j['id'],tag,figure(home,j,t,source)['printed'],flush=True)
            except Exception as e:print(j['id'],tag,str(e)[:170],flush=True)
