"""Read only the selected DXF geometry. Re-establish model scale from the original view."""
import ezdxf
from ezdxf.path import make_path
import numpy as np
from derive14 import segments,load,g,sh,section,lines as trace_paths

def drawing(file,view):
    doc=ezdxf.readfile(file)
    if doc.units!=4:raise ValueError('requires millimetre DXF')
    x,y,w,h=view['rect_mm'];s=view['view_scale'];p=np.array(view['origin_mm'])
    if not (x<w and y<h and s>0 and p.shape==(2,)):raise ValueError('invalid crop')
    out=[]
    for e in doc.modelspace():
        if e.dxftype() not in ('LINE','ARC','CIRCLE','LWPOLYLINE','SPLINE','ELLIPSE'):continue
        if 'weights' in view and e.dxf.lineweight not in view['weights']:continue
        a=np.array([list(q)[:2] for q in make_path(e).flattening(.001*s)])
        if len(a)<2 or np.ptp(a,0).max()<.00001:continue
        if (a.min(0)>=[x,y]).all() and (a.max(0)<=[w,h]).all():out.append((a-p)/s)
    if not out:raise ValueError('empty crop')
    return out

def sw_route(data):
    a=np.asarray(data,float).reshape(-1,2,3)*1000
    if np.max(abs(a[:,:,2]))>1e-6:raise ValueError('requires planar route')
    nodes={}
    for s,t in np.round(a[:,:,:2],7):
        for q,r in [(s,t),(t,s)]:nodes.setdefault(tuple(q),[]).append(tuple(r))
    ends=[k for k,v in nodes.items() if len(v)==1]
    if len(ends)!=2 or max(map(len,nodes.values()))>2:raise ValueError('branch or cycle')
    path=[min(ends)]
    while len(path)<=len(a):
        choices=[k for k in nodes[path[-1]] if k not in path]
        if len(choices)!=1:raise ValueError('disconnected')
        path.append(choices[0])
    list(segments(path,'offset'))
    return np.array(path)

def witness(solids,path,axes,ink,margin=.03):
    """One-way material-edge support. Background edges and exceptions can require review."""
    u,v,n=np.array(axes[:9]).reshape(3,3).T
    if abs(n[2])>1e-5:raise ValueError('unsupported view')
    lines=[];errors=[];hits=set()
    for j,(a,dx,L,d) in enumerate(segments(path,'offset')):
        org=np.r_[a,0];tangent=np.r_[dx,0]
        if abs(n@tangent)>1e-6:raise ValueError('inconsistent view')
        bounds=np.array([org,org+L*tangent])@np.array([u,v]).T
        lo=bounds.min(0);hi=bounds.max(0)
        i=np.argmax(hi-lo);lo[1-i]=-1e5;hi[1-i]=1e5
        rect=sh.box(*lo,*hi)
        for k,part in enumerate(solids):
            b=np.array(g.bbox(part)).reshape(2,3)
            if (np.any(np.maximum(b[0,:2],np.minimum(a,a+dx*L))>np.minimum(b[1,:2],np.maximum(a,a+dx*L))+.00001)):continue
            try:curves=section(part,n,org@n,u,v,sag=.001)
            except (ValueError,RuntimeError) as e:
                errors.append([j,k,str(e)]);continue
            for p in curves:
                line=sh.LineString(p).intersection(rect)
                if line.length>.001:lines.append(line);hits.add(k)
    ref=sh.union_all(lines,grid_size=.0001)
    if not ref.length:raise ValueError('no material witness')
    source=sh.union_all([sh.LineString(p) for p in ink],grid_size=.0001)
    missing=ref.difference(source.buffer(margin))
    return dict(legs=(len(path)//2),touched=len(hits),length_mm=ref.length,uncovered_mm=missing.length,
        supported_fraction=1-missing.length/ref.length,within_mm=margin,unresolved=errors,
        uncovered_paths_mm=[p.round(6).tolist() for p in trace_paths(missing)],
        limitation='one way, model section curves versus drawing crop; visibility, omissions and extra ink require review')
