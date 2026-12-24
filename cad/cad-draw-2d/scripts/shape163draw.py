"""Auxiliary UV view, removed material section, slot true shape and native angles."""
from pathlib import Path
import math,subprocess
import numpy as np,shapely as sh,ezdxf
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN
from shape163 import recognize,need,unit
from section156 import resolved
from draft_sheet import Page,scale_for,ratio
from draft_sources import paths
from derive14 import load
from native14 import read,digest,backend
from draft154 import save
from repair_views import uncovered
from mc_intersection import section
from detail151 import table


def select(rec,plane=None):
    groups={}
    for feature in rec['features']:
        groups.setdefault(feature['plane'],[]).append(feature)
    valid=[k for k,row in groups.items() if len(row)==2 and {r['kind'] for r in row}=={'slot','boss'} and
           (plane is None or k==plane) and all(h['plane']!=k for h in rec['holds'])]
    need(len(valid)==1,'SELECT_ONE_UNAMBIGUOUS_PAIR')
    row=groups[valid[0]]
    return next(f for f in row if f['kind']=='slot'),next(f for f in row if f['kind']=='boss')


def removed(body,slot,boss):
    c=np.array(slot['center']);e=unit(np.array(boss['center'])-c);z=np.array(slot['normal'])
    direction=np.cross(e,z)
    contours=section(body,direction,float(c@direction),e,z,sag=.00025)
    lines=sh.union_all([sh.LineString(p) for p in contours],grid_size=.000001)
    cells=sh.get_parts(sh.polygonize(sh.get_parts(lines)))
    tool=BRepClass3d_SolidClassifier(body)
    regions=[]
    for area in cells:
        pt=area.representative_point()
        w=pt.x*e+pt.y*z+(direction@c)*direction
        tool.Perform(gp_Pnt(*w),1.e-7)
        if tool.State()==TopAbs_IN:regions.append(area)
    need(regions,'EMPTY_REMOVED_SECTION')
    border=sh.union_all([p.boundary for p in regions])
    need(lines.difference(border.buffer(.00001)).length<.00001,'SECTION_DANGLE')
    rings=[dict(outer=np.array(p.exterior.coords),holes=[np.array(t.coords) for t in p.interiors]) for p in regions]
    return dict(name='REMOVED A-A',paths=paths(border),rings=rings,proof={}),e


def linear(p,a,b,base,axis,role,diameter=False):
    p.add('linear',p=np.asarray(a).tolist(),q=np.asarray(b).tolist(),base=np.asarray(base).tolist(),angle=90*axis,diameter_symbol=diameter)
    p.expected_dims.append(dict(points=[a,b],base=base,axis=axis,mm=abs(a[axis]-b[axis]),diameter=diameter,role=role))


def degrees(t):
    a=math.radians(t)
    return np.array([math.cos(a),math.sin(a)])


def diagram(px,angle,clockwise):
    anchor=np.array([px,101. if clockwise else (55. if angle>65 else 64.)])
    t1,t2=(-angle,0.) if clockwise else (0.,angle)
    return anchor,anchor+36*degrees(t1),anchor+36*degrees(t2),anchor+46*degrees((t1+t2)/2)


def angular(doc,p,px,angle,clockwise=False):
    k=p.s/p.factor
    anchor,a,b,arc=diagram(px,angle,clockwise)
    model=doc.modelspace()
    dim=dict(dimtxt=3.*k,dimasz=2.5*k,dimexo=.8*k,dimexe=1.25*k,dimgap=.75*k,
        dimlfac=1.,dimdec=2,dimdsep=44 if p.key=='DE-M' else 46,dimscale=1.,dimlunit=2,dimaunit=0,dimadec=2)
    d=model.add_angular_dim_3p(base=arc*k,center=anchor*k,p1=a*k,p2=b*k,
        dimstyle='EZ_CURVED',override=dim,dxfattribs={'layer':'dim'})
    d.render()


def prepare(step,rec,folder,key,title,plane=None):
    slot,boss=select(rec,plane)
    need(rec['sha256']==digest(step),'SOURCE_CHANGED')
    # For a drawing use one full solid. Local recognition can operate on
    # other solids in a multi-body input without claiming an assembly view.
    root,parts=load(step)
    need(len(parts)==1,'ASSEMBLY_NEEDS_CONTEXT')
    u,v,n=np.array(slot['frame']);O=np.array(slot['origin'])
    c=np.array(slot['center']);b=np.array(boss['center'])
    visible=resolved(root,n,u)
    raw=resolved(root,n,u,hidden=True)
    hid=[np.array(t.coords) for t in uncovered(raw,visible,.003) if t.length>.002] if not raw.is_empty else []
    shape=dict(name='FACE NORMAL',paths=paths(visible),hidden=hid,proof={})
    section_view,e=removed(root,slot,boss)
    support=np.vstack(shape['paths']);cut=np.vstack(section_view['paths'])
    width,height=np.ptp(support,axis=0)
    length,depth=np.ptp(cut,axis=0)
    L=slot['length'];W=slot['diameter'];R=boss['diameter']/2
    s=scale_for(max(width/176,height/86,length/180,depth/71,L/102,W/31,.1),key)
    need(min(width/s,height/s)>35 and min(W/s,2*R/s)>9,'SPLIT_AUXILIARY')
    p=Page(key,title,s,dict(sha256=rec['sha256']),'AUXILIARY UV',1)
    for a in p.entities:
        if a.get('value')=='REV   1.5.4':a['value']='REV   1.6.3'
    p.notes=['REV   1.6.3' if z=='REV   1.5.4' else z for z in p.notes]
    p.text(142,278,'FACE '+str(slot['plane'])+'   /   '+ratio(s),3.5)
    p.line(261,36,261,269,'outline');p.line(25,135,261,135)
    p.text(31,258,'01    U RIGHT    V UP     /    P0   LOWER LEFT',3.2)
    p.text(31,124,'02   REMOVED SECTION  A-A',3.2)
    p.text(269,257,'03   SLOT    /    TRUE SIZE',3.3)
    p.line(261,119,415,119)
    p.text(269,108,'SLOT   /   ANGLE',3.1);p.text(344,108,'FACE NORMAL',3.1)
    q=p.locate(shape,[143.,199.]);o=q['origin'];lo,hi=q['bounds']
    # Datum coordinates are keyed to actual support minima. Avoid
    # silently measuring from a projected stock feature behind that face.
    datum=O@np.array([u,v]).T+o
    need(np.max(abs(datum-lo))<.001,'SUPPORT_NOT_OUTERMOST')
    first=c@np.array([u,v]).T+o;second=b@np.array([u,v]).T+o
    for center,sign in [(first,-1),(second,1)]:
        corner=[lo[0],hi[1] if sign>0 else lo[1]]
        linear(p,corner,center,[center[0],corner[1]+10*s*sign],0,'centre-U')
        corner=[hi[0] if sign>0 else lo[0],lo[1]]
        linear(p,corner,center,[corner[0]+13*s*sign,center[1]],1,'centre-V')
        p.add('line',p=(center-[3*s,0]).tolist(),q=(center+[3*s,0]).tolist(),layer='center')
        p.add('line',p=(center-[0,3*s]).tolist(),q=(center+[0,3*s]).tolist(),layer='center')
    d=unit(second-first)
    def reach(c,direction):
        free=[((hi[k] if value>0 else lo[k])-c[k])/value for k,value in enumerate(direction) if abs(value)>1.e-8]
        return c+(min(free)+6*s)*direction
    a=reach(first,-d);end=reach(second,d)
    p.add('line',p=a.tolist(),q=end.tolist(),layer='center')
    # Observer on e x n side. Arrows point from the observer into the work.
    forward=np.array([-d[1],d[0]])
    for point in (a/s,end/s):
        base=point-forward*6.
        p.line(*base,*point,'outline')
        for eps in (-.85,.85):p.line(*point,*(point-2.3*forward+eps*d),'fine')
        p.text(*(point+2*forward-[1.5,0]),'A',3.1)
    t=p.locate(section_view,[143.,84.]);o2=t['origin']
    distance=np.linalg.norm(b-c)
    pivot=np.array([c@e,c@n])+o2
    radius=boss['diameter']/2
    point=pivot+[distance,0.]
    top=point+[0.,boss['depth']]
    linear(p,top-[radius,0.],top+[radius,0.],top+[0.,10*s],0,'boss-diameter',True)
    linear(p,point+[radius,0.],top+[radius,0.],[(t['bounds'][1][0]+12*s),top[1]],1,'boss-height')
    # Actual intersection of the obround and the oblique A-A cut plane.
    starts=np.vstack(section_view['paths'])+o2
    wall=starts[abs(starts[:,1]-pivot[1])<.00002]
    wall=wall[wall[:,0]<pivot[0]-.0001]
    need(len(wall)>0,'SLOT_WALL_NOT_FOUND')
    left=wall[np.argmax(wall[:,0])]
    low=left-[0.,slot['depth']]
    need(np.min(np.linalg.norm(starts-low,axis=1))<.00005,'NON_VERTICAL_SLOT_WALL')
    linear(p,left,low,[t['bounds'][0][0]-12*s,left[1]],1,'slot-depth')
    for loc,z in [(pivot,-slot['depth']),(point,boss['depth'])]:
        p.add('line',p=(loc-[0.,2*s]).tolist(),q=(loc+[0.,z+2*s*np.sign(z)]).tolist(),layer='center')
    p.text(31,41,'SLOT   /   '+slot['termination'].upper(),3)
    p.text(143,41,'SECTION    /    MATERIAL ONLY',3)
    # Reorient the slot's own true plane for native linear sizing.
    rr=W/2;run=(L-W)/2
    bars=[np.array([[-run,z],[run,z]]) for z in (-rr,rr)]
    local=p.locate(dict(name='SLOT',paths=bars,proof={}),[331.,227.]);o3=local['origin']
    linear(p,o3-[L/2,0],o3+[L/2,0],o3-[0,rr+10*s],0,'slot-overall')
    linear(p,o3+[run,-rr],o3+[run,rr],o3+[L/2+12*s,0],1,'slot-width')
    p.add('line',p=(o3-[L/2+2*s,0]).tolist(),q=(o3+[L/2+2*s,0]).tolist(),layer='center')
    for pt in (o3-[run,0.],o3+[run,0.]):
        p.add('line',p=(pt-[0,rr+2*s]).tolist(),q=(pt+[0,rr+2*s]).tolist(),layer='center')
    tilt=slot['tilt_deg'];phi=slot['in_plane_deg']
    tilt_source='+Z' if tilt<=90 else '-Z'
    beta=min(tilt,180-tilt)
    alpha=abs(phi)
    if alpha<8:alpha=90-alpha;alpha_ref='V'
    else:alpha_ref='U'
    if beta<8:beta=90-beta;tilt_source='XY'
    clockwise=phi<0 if alpha_ref=='U' else phi>=0
    for anchor,t_deg,cw in [(272.,alpha,clockwise),(346.,beta,False)]:
        c0,a,b,arc=diagram(anchor,t_deg,cw)
        for pt in [a,b]:p.line(*c0,*pt,'fine')
    p.text(270,46,'SLOT   '+('CCW' if phi>=0 else 'CW')+' FROM +U' if alpha_ref=='U' else 'TO '+('+' if phi>=0 else '-')+'V',3.)
    p.text(345,46,'N FROM '+tilt_source,3.)
    rows=[]
    for label,vec in [('P0',O),('U',u),('N',n)]:
        rows.append([label]+[(p.number(x,5) if label=='P0' else ('%.6f'%x).replace('.',',' if key=='DE-M' else '.')) for x in vec])
    table(p,'P0  '+p.unit.upper()+'    /    U N  UNIT VECTORS',['REF','X','Y','Z'],rows,[18,40,40,40],269,189)
    proof=p.build(folder)
    path=folder/'draft.dxf';doc=ezdxf.readfile(path)
    for x,start,stop in ((-run,90,270),(run,270,360+90)):
        mid=o3+[x,0.]
        doc.modelspace().add_arc(mid/p.factor,rr/p.factor,start,stop%360,dxfattribs=dict(layer='V03'))
        a=np.deg2rad(np.linspace(start,stop,181))
        local['paths'].append(np.c_[np.cos(a),np.sin(a)]*rr+[x,0.]);local['layers'].append('V03')
    angular(doc,p,272.,alpha,clockwise);angular(doc,p,346.,beta)
    doc.saveas(path)
    save(folder/'proof.json',proof)
    return proof


def native(step,folder,key,title,dll,plane=None):
    folder=Path(folder);source=recognize(step)
    proof=prepare(step,source,folder,key,title,plane)
    save(folder/'registration.json',source)
    out=folder/'native'
    backend(folder/'draft.dxf',out,proof['native'],dll)
    subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','2360',out/'sheet.pdf',out/'sheet'],capture_output=True,check=True,timeout=70)
    return source
