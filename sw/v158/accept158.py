"""SolidWorks 1.5.8 detail checking from the original STEP, reopened drawings and paper coordinates."""
from pathlib import Path
import sys
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'v157'))
from prove import *
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
from ezdxf import bbox
from itertools import groupby


def split_index(doc,row,job):
    v=row['views'];p=job['detail'];unit=25.4 if job['profile']=='US-M' else 1.
    require(len(v)==6 and v[5]['detail']=='B' and v[0]['circle']==1 and not any(a['circle'] for a in v[1:]),'DETAIL_PARENT')
    require(np.allclose(v[5]['transform'][:9],v[0]['transform'][:9],atol=1e-7,rtol=0)
            and abs(v[5]['scale']-p['scale'])<1e-7 and v[5]['scale']>v[0]['scale'],'DETAIL_SCALE')
    m=doc.modelspace()
    c=np.array(p['center'])*v[0]['scale']+np.array(v[0]['transform'][9:11])*1000
    r=p['radius']*v[0]['scale']
    ring=[e for e in m.query('CIRCLE[layer=="0"]') if np.linalg.norm(np.array(e.dxf.center)[:2]*unit-c)<.003 and abs(e.dxf.radius*unit-r)<.003]
    labels=[e for e in m.query('MTEXT[layer=="0"]') if e.plain_text()=='B']
    require(len(ring)==len(labels)==1 and np.linalg.norm(np.array(labels[0].dxf.insert)[:2]*unit-c)<r+7,'INDEX_RING_OR_LABEL')
    notes=[t.plain_text().strip() for e in m.query('INSERT') if e.dxf.name.startswith('SW_NOTE_')
           for t in e.virtual_entities() if t.dxftype()=='MTEXT']
    require(notes.count('B')==1,'DETAIL_CAPTION')
    bounds=bbox.extents(labels)
    frame=sh.box(*np.array(bounds.extmin)[:2]*unit,*np.array(bounds.extmax)[:2]*unit)
    for e in ring+labels:m.unlink_entity(e)
    return c,r,frame


def annotation_clearances(doc,row,job,c,r):
    unit=25.4 if job['profile']=='US-M' else 1.
    m=doc.modelspace()
    targets=[next(g) for _,g in groupby(job['holes'],key=lambda h:h['diameter'])]
    origin=np.array(row['views'][0]['transform'][9:11])*1000
    dimensions=[e for e in m.query('DIMENSION') if e.dxf.dimtype&15==3]
    clear=1.e6
    for dim in row['views'][0]['dimensions']:
        n=int(re.match(r'BoreDia(\d+)',dim['id'])[1])-1
        dest=np.array(dim['position'][:2])*1000
        ent=next(e for e in dimensions if np.linalg.norm(np.array(e.dxf.text_midpoint)[:2]*unit-dest)<.05)
        lines=[LineString(np.array([e.dxf.start,e.dxf.end])[:,:2]*unit) for e in ent.virtual_entities() if e.dxftype()=='LINE']
        leader=unary_union(lines)
        center=np.array(targets[n]['center'])*job['scale']+origin
        radius=dim['linkedMM']*job['scale']/2
        require(any(abs(np.linalg.norm(np.array(l.coords[0])-center)-radius)<.015 for l in lines),'LEADER_WRONG_BORE')
        gap=leader.distance(Point(c))-r
        require(gap>.2,'LEADER_DETAIL_RING')
        clear=min(clear,gap)
        for other in dimensions:
            if other is ent:continue
            require(leader.distance(Point(np.array(other.dxf.text_midpoint)[:2]*unit))>=5,'LEADER_TO_TEXT')
    return round(clear,3)


def clipped(target,job,detail,t):
    p=job['detail']
    axis=gp_Ax2(gp_Pnt(*p['center'],-1),gp_Dir(0,0,1))
    tool=BRepPrimAPI_MakeCylinder(axis,p['radius'],t+2).Shape()
    cut=BRepAlgoAPI_Common(target,tool)
    require(cut.IsDone() and measure(cut.Shape())>.0001,'DETAIL_EMPTY')
    shapes=project(cut.Shape(),detail)
    require(shapes[0],'NO_DETAIL_EXPECTED')
    return shapes

def figure(home,j,t,source,mutants=False,diameter=None):
    d=ezdxf.readfile(home/'sheet.dxf');row=read(home/'views.json')
    us=j['profile']=='US-M';f=25.4 if us else 1.;name=j['id']
    require(row['profile']==j['profile'] and row['projection']==j['projection'] and row['sha256']==j['sha256'] and row['part']==name+'.SLDPRT','IDENTITY')
    require(d.units==(1 if us else 4) and row['unit']==('in' if us else 'mm'),'DXF_UNITS')
    require(all(not e.dxf.invisible and not d.layers.get(e.dxf.layer).is_off() and not d.layers.get(e.dxf.layer).is_frozen() and d.layers.get(e.dxf.layer).dxf.plot for e in d.modelspace()),'DISABLED')
    notes=[' '.join(t.plain_text().split()) for t in d.modelspace().query('MTEXT')]
    require(any(j['profile']+' / '+j['projection'].upper()+' ANGLE / '+row['unit'] in s for s in notes) and any(j['sha256'][:12].upper() in s for s in notes),'TITLE')
    v=row['views'];s=j['scale'];first=j['projection']=='first'
    require(len(v)==6 and (row['properties'][4]!=0)==first and row['properties'][0]==(2 if us else 8),'PAGE')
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
    c,r,frame=split_index(d,row,j)
    clearance=annotation_clearances(d,row,j,c,r)
    centers=center_check(d,f,j,v[0])
    remove=arrow_check(row,d,f,level)
    current=solid(home/'body.step');target=expect(source,j,t,diameter)
    volumes=match(target,current)
    M=2*max(j['extent'])+100
    op=BRepAlgoAPI_Common(target,BRepPrimAPI_MakeBox(gp_Pnt(-M,-M,-M),gp_Pnt(M,level,M)).Shape())
    require(op.IsDone(),'CLIP')
    ref={i:project(op.Shape() if i==4 else target,v[i]) for i in (0,1,2,4)}
    ref[5]=clipped(target,j,v[5],t)
    edges=section(target,[0,1,0],level,[1,0,0],[0,0,-1],sag=.0003)
    hatch=[sh.LineString(np.asarray(l)*s+np.asarray(v[4]['transform'][9:11])*1000) for l in edges]
    marks=prior.fills(v,d,f,hatch)
    for e in remove:d.modelspace().unlink_entity(e)
    paths=decompose(d,v)
    prior.contours(paths,ref,v)
    bclear=frame.distance(unary_union(paths[0][0]+paths[0][1]))
    require(bclear>.2,'DETAIL_LABEL_ON_CONTOUR')
    require(frame.distance(Point(c))>r+.2,'DETAIL_LABEL_ON_RING')
    require(not any(sh.equals_exact(a,b,.002,normalize=True) for i,a in enumerate(paths[5][0]) for b in paths[5][0][:i]),'DETAIL_DUPLICATE')
    dots=prior.ink(home/'sheet.pdf',row['properties'],paths)
    return dict(dimensions=sizes,volume=measure(current),missing=volumes[0],extra=volumes[1],centers=centers,
                hatch_edges=marks,printed=dots,tree=row['tree'],projection=5,detail_edges=len(paths[5][0]),detail_ratio=v[5]["scale"]/s,ring_clearance_mm=clearance,index_clearance_mm=round(bclear,3))
