"""1.5.9 Solid long shaft. Refuse nonuniform intervals, preserve end geometry at scale."""
from pathlib import Path
import math, argparse, subprocess
import numpy as np, shapely as sh, ezdxf
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepCheck import BRepCheck_Analyzer
from derive14 import load,g
from section156 import resolved
from repair_views import lines,uncovered
from draft_sheet import Page,scale_for,ratio
from draft_sources import require
from draft154 import save
from native14 import backend,read,digest

PROFILES=('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M')

def gaps(lo,hi,obstacles):
    """Maximal axial intervals outside all other face envelopes."""
    x=lo
    for left,right in sorted(obstacles):
        if left>=hi or right<=x:continue
        if left>x:yield x,left
        x=max(x,right)
    if hi>x:yield x,hi

def plan(step,profile,projection):
    require(profile in PROFILES and projection in ('first','third'),'SHAFT_PROFILE')
    root,parts=load(step)
    require(len(parts)==1 and BRepCheck_Analyzer(root).IsValid(),'SHAFT_REQUIRES_ONE_VALID_SOLID')
    body=parts[0]
    box=np.array(g.bbox(body)).reshape(2,3)
    i=int(np.argmax(np.ptp(box,axis=0)));u,v,n=np.roll(np.eye(3),-i,axis=0)
    extent=box@np.array([u,v,n]).T
    x0,x1=extent[:,0];L=x1-x0;diam=np.max(np.ptp(extent[:,1:],axis=0))
    require(L>5*diam and diam>.05,'SHAFT_SLENDERNESS')
    spans=[];axials=[];holes=[]
    for face in g.sub(body,g.TopAbs_FACE,g.TopoDS.Face):
        t=g.BRepAdaptor_Surface(face)
        limits=np.array(g.bbox(face)).reshape(2,3)@u
        spans.append(tuple(limits))
        if t.GetType()!=GeomAbs_Cylinder:continue
        c=t.Cylinder();direction=np.array(c.Axis().Direction().Coord())
        p=np.array(c.Location().Coord())
        if face.Orientation()==g.TopAbs_REVERSED:
            if abs(direction@n)>.999999999 and abs(t.LastUParameter()-t.FirstUParameter()-math.tau)<1e-6:
                holes.append([float(p@u),float(p@v),float(c.Radius())])
        elif abs(direction@u)>.999999999:
            axials.append((len(spans)-1,p-u*(p@u),c.Radius()))
    proposals=[]
    for index,axis,r in axials:
        lo,hi=spans[index]
        for a,b in gaps(lo,hi,spans[:index]+spans[index+1:]):
            if b-a<max(4*r,L*.24):continue
            guard=max(r,.5)
            a+=guard;b-=guard
            if not (a<x0+.62*L and b>x0+.38*L):continue
            # All other faces, including interior pockets, blind holes, cross
            # bores and stray inner cylinders, restrict the allowed window.
            s=scale_for(max(diam/46,(L-(b-a))/282),profile)
            if diam/s<15 or L/s<=310:continue
            gap=12*s
            want=L-300*s+gap
            if want<max(1.5*diam,24*s) or b-a+1e-6<want:continue
            cut=float(np.clip(.5*(x0+x1-want),a,b-want))
            if min(cut-x0,x1-cut-want)<32*s:continue
            if max(abs((extent[:,1:]-np.array([axis@v,axis@n])).mean(0)))>.0001:continue
            proposals.append((s,abs(cut+.5*want-(x0+x1)/2),dict(
                source=digest(step),profile=profile,projection=projection,frame=np.array([u,v,n]),
                x0=x0,x1=x1,axis=axis,radius=r,start=cut,end=cut+want,span=[lo,hi],
                length=L,scale=s,gap=gap,delta=want-gap,display=L-want+gap,outer=diam,holes=holes)))
    require(proposals,'SHAFT_NO_SAFE_INTERVAL')
    return min(proposals,key=lambda x:x[:2])[2]

def segmented(geom,rule,vertical):
    """Clip real lines, never the enclosing rectangular polygon."""
    left,right=rule['start'],rule['end']
    depth=rule['outer']+1.
    output=[]
    for a,b,t in ((rule['x0']-1,left,0.),(right,rule['x1']+1,rule['delta'])):
        win=sh.box(a,vertical-depth,b,vertical+depth)
        for chain in lines(geom.intersection(win)):
            points=np.asarray(chain.coords)-[rule['x0']+t,vertical]
            if chain.length>1e-6:output.append(points)
    return output

def projection(body,rule,axis):
    u=np.asarray(rule['frame'][0]);axis=np.asarray(axis);up=np.cross(axis,u)
    cen=np.dot(up,rule['axis'])
    face=resolved(body,axis,u)
    hid=resolved(body,axis,u,hidden=True)
    if not hid.is_empty:hid=sh.union_all(uncovered(hid,face,.003))
    x0=rule['start'];x1=rule['end'];r=rule['radius']
    zone=sh.box(x0,cen-rule['outer'],x1,cen+rule['outer'])
    clip=face.intersection(zone)
    expected=sh.MultiLineString([[(x0,cen+d),(x1,cen+d)] for d in (r,-r)])
    require(clip.hausdorff_distance(expected)<1.e-4 and abs(clip.length-expected.length)<2.e-4
             and hid.intersection(zone).length<1.e-5,'SHAFT_FEATURE_IN_CUT')
    return dict(name='BROKEN VIEW',paths=segmented(face,rule,cen),hidden=segmented(hid,rule,cen),proof={})

def put_dim(p,q,points,base,k,role,diameter=False):
    points=np.asarray(points)+q['origin']
    b=np.array(base)+q['origin']
    p.add('linear',p=points[0].tolist(),q=points[1].tolist(),base=b.tolist(),angle=k*90,diameter_symbol=diameter)
    p.expected_dims.append(dict(view=q['layer'],role=role,points=points,base=b,axis=k,diameter=diameter))

def end_height(q,x):
    a=np.vstack(q['paths']);z=a[abs(a[:,0]-x)<.00001,1]
    require(len(z)>1 and np.ptp(z)>.01,'SHAFT_END_UNRESOLVED')
    return np.array([z.min(),z.max()])

def draw(step,rule,title,folder):
    u,v,n=np.array(rule['frame']);s=rule['scale'];f=rule['profile']
    first=rule['projection']=='first'
    body=load(step)[1][0]
    p=Page(f,title,s,dict(sha256=rule['source']),'BROKEN SHAFT',1)
    for e in p.entities:
        if e.get('value','').startswith('REV   '):e['value']='REV   1.5.9'
    p.notes=['REV   1.5.9' if t.startswith('REV   ') else t for t in p.notes]
    p.text(143,278,('FIRST' if first else 'THIRD')+' ANGLE   /   '+ratio(s),3.5)
    p.line(25,153,415,153);p.line(25,52,415,52)
    p.text(32,42,'FULL LENGTH BY STEP   /   REGENERATE AFTER EDIT',3.1)
    p.text(265,42,'OMITTED '+p.number(rule['end']-rule['start'],5)+' '+p.unit.upper(),3.1)
    L=rule['display'];x=rule['start']-rule['x0'];y=rule['radius']
    for j,(normal,caption) in enumerate([(n,'01   FRONT'),(v,'02   TOP')]):
        high=(j==0)==first
        anchor=np.array([220.,211. if high else 102.])
        q=p.locate(projection(body,rule,normal),anchor)
        o=q['origin']
        require(np.max(abs(o-[70*s,anchor[1]*s]))<.0001,'SHAFT_CENTRE')
        p.text(33,258 if high else 142,caption,3.5)
        p.text(308,258 if high else 142,'BREAK   /   '+p.number(2*y)+' OD',3)
        for start in (x,x+rule['gap']):
            # Smooth, matching wave ends meet the actual axial silhouette.
            t=np.linspace(0,1,53)
            curve=np.array([start+1.4*s*np.sin(t*math.tau),y*(2*t-1)]).T
            p.add('polyline',points=(curve+o).tolist(),closed=False,layer='fine')
        for a,b in ((-3*s,x),(x+rule['gap'],L+3*s)):
            p.add('line',p=(o+[a,0]).tolist(),q=(o+[b,0]).tolist(),layer='center')
        for a,hole,r in rule['holes']:
            xp=a-rule['x0']-(rule['delta'] if a>rule['end'] else 0)
            yp=(hole-rule['axis']@v) if not j else 0.
            if j:
                height=rule['outer']/2+2*s
            else:
                height=r+2*s
                if abs(yp)>.001:
                    p.add('line',p=(o+[xp-height,yp]).tolist(),q=(o+[xp+height,yp]).tolist(),layer='center')
            p.add('line',p=(o+[xp,yp-height]).tolist(),q=(o+[xp,yp+height]).tolist(),layer='center')
        if j==0:
            a,b=end_height(q,0),end_height(q,L)
            put_dim(p,q,[[0,a[0]],[L,b[0]]],[L/2,-36*s],0,'true_length')
            for xx,dd,side in ((0,a,-1),(L,b,1)):
                put_dim(p,q,[[xx,dd[0]],[xx,dd[1]]],[xx+side*13*s,0],1,'end_diameter',True)
        else:
            for start,end in [(0,rule['span'][0]-rule['x0']),(rule['span'][1]-rule['x0']-rule['delta'],L)]:
                if end-start<max(.01,s*27):continue
                a=end_height(q,start);b=end_height(q,end)
                put_dim(p,q,[[start,a[0]],[end,b[0]]],[(start+end)/2,-36*s],0,'shoulder')
    proof=p.build(folder)
    draft=folder/'draft.dxf';doc=ezdxf.readfile(draft)
    dims=list(doc.modelspace().query('DIMENSION'))
    require(len(dims)==len(p.expected_dims),'SHAFT_DIM_COUNT')
    long=max(dims,key=lambda t:t.get_measurement())
    require(abs(long.get_measurement()*p.factor-rule['display'])<1e-5,'SHAFT_SPAN')
    # Exactly one cross-break dimension may carry a non-unit factor.
    factor=rule['length']/rule['display']
    style=long.override();style['dimlfac']=float(factor);style.commit();style.render()
    doc.saveas(draft)
    save(folder/'proof.json',proof);save(folder/'break.json',rule)
    return proof

def run(step,out,key,projection,title,dll):
    from shaft159check import audit
    step=Path(step).resolve();out=Path(out).resolve()
    require(not out.exists(),'OUTPUT_EXISTS')
    d=plan(step,key,projection)
    proof=draw(step,d,title,out)
    n=out/'native'
    backend(out/'draft.dxf',n,proof['native'],dll)
    subprocess.run(['pdftoppm','-png','-scale-to','2250','-singlefile',n/'sheet.pdf',n/'sheet'],capture_output=True,check=True)
    evidence=audit(step,out,key,projection)
    save(out/'audit.json',evidence)
    return evidence

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--profile',required=True,choices=PROFILES);p.add_argument('--projection',required=True,choices=['first','third'])
    p.add_argument('--title',default='SHAFT');p.add_argument('--dll',type=Path,required=True)
    a=p.parse_args()
    print(run(a.step,a.out,a.profile,a.projection,a.title,a.dll)['status'])
