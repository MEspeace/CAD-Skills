"""Single-sheet inference. No template, baseline, fault list or external model is read.

Only analytic 2D strokes on eligible layers can be proposed. Never infer a
design requirement, remove an unowned entity, or reconnect an associative chain.
"""
from collections import defaultdict
from pathlib import Path
from itertools import combinations
import math,re
import numpy as np
import shapely as sh
from .ledger import read,require,file_hash,digest,plain
from .drawing import base_doc,FAC,style
from .delta import approved_layer
def xy(p):return np.asarray(tuple(p)[:2],float)
def norm(v):return float(np.linalg.norm(v))
def polar(v):return math.atan2(v[1],v[0])%math.tau
def arc_xy(c,r,a,b):
    t=np.linspace(a,a+((b-a)%math.tau),129)
    return c+np.stack((np.cos(t),np.sin(t)),axis=1)*r

class Sheet:
    def __init__(self,dxf,measure):
        self.doc,self.entities=base_doc(dxf)
        self.factor=FAC.get(self.doc.units)
        require(self.factor,'UNKNOWN_UNIT')
        self.tol=.0004/self.factor
        self.dim={x['id']:x for x in read(measure) if x['kind']=='DIM'}
        self.lines=[];self.circles=[];self.arcs=[];self.forbidden=[];self.paths=[]
        self.found={};self.observations=[]
        from ezdxf import bbox
        from geom190 import drawing_points
        for h,e in self.entities.items():
            t=e.dxftype()
            if t in ('DIMENSION','HATCH','POINT'):continue
            if t not in ('CIRCLE','ARC','LINE','LWPOLYLINE','POLYLINE','ELLIPSE','SPLINE'):
                try:
                    ext=bbox.extents([e])
                    if ext.has_data:self.forbidden.append((h,sh.box(*xy(ext.extmin),*xy(ext.extmax))))
                    elif t in ('INSERT','XREF','ACAD_PROXY_ENTITY'):raise ValueError('UNKNOWN_REFERENCE_EXTENTS')
                except Exception:
                    if t in ('INSERT','XREF','ACAD_PROXY_ENTITY'):raise ValueError('UNKNOWN_REFERENCE_EXTENTS')
                continue
            try:curve=sh.LineString(drawing_points(e,self.factor)/self.factor)
            except Exception as err:
                if (t!='LWPOLYLINE' or not e.has_width or abs(e.dxf.elevation)>1e-8 or
                    not e.dxf.extrusion.isclose((0,0,1)) or str(err) not in ('WIDTH','POLYLINE_WIDTH_OR_PLANE')):raise ValueError('NON_PLANAR_OR_UNSUPPORTED_PATH') from err
                # A wide band cannot support an inferred centreline. Reserve its full
                # box and an extra stroke width to cover caps, vertices and joins.
                ext=bbox.extents([e]);width=max([abs(e.dxf.const_width)]+[abs(x) for pair in e.get_points('se') for x in pair])
                require(ext.has_data and math.isfinite(width) and width>0,'UNBOUNDED_WIDTH')
                self.forbidden.append((h,sh.box(*xy(ext.extmin),*xy(ext.extmax)).buffer(width+self.tol)))
                self.observations.append(dict(handle=h,role='PROTECTED_WIDTH'))
                continue
            if curve.length<=self.tol:continue
            self.paths.append((h,curve))
            if not self.enabled(e):
                self.forbidden.append((h,curve));continue
            if t=='LINE':self.lines.append((h,xy(e.dxf.start),xy(e.dxf.end)))
            if t in ('CIRCLE','ARC') and np.allclose(list(e.dxf.extrusion),(0,0,1)):
                c,r=xy(e.dxf.center),e.dxf.radius
                if t=='CIRCLE':self.circles.append((h,c,r))
                else:self.arcs.append((h,c,r,xy(e.start_point),xy(e.end_point)))
        require(len(self.paths)<=18000 and len(self.circles)<=1500,'COMPLEXITY_LIMIT')
        self.index=sh.STRtree([g for _,g in self.paths])
    def enabled(self,e):
        try:return not e.dxf.get('invisible',0) and approved_layer(self.doc,e.dxf.layer)
        except Exception:return False
    def owner(self,h):
        e=self.entities[h];s=style(e)
        return s[0] if self.enabled(e) and s[1:]==[256,'BYLAYER',-1,0] and not e.dxf.hasattr('true_color') and self.doc.layers.get(s[0]).dxf.linetype.upper() in ('CONTINUOUS','BYLAYER') else None
    def covered(self,curve):
        eps=self.tol
        return [(self.paths[int(i)][0],self.paths[int(i)][1]) for i in self.index.query(curve.buffer(eps))]
    def submit(self,action,layer,points,curve,rule,witness):
        if not layer or curve.length<20*self.tol or not curve.is_simple:return
        if any(g.intersects(curve.buffer(self.tol)) for h,g in self.forbidden):return
        # No competing collinear ink, even if a layer is hidden or the
        # incumbent path consists of multiple entities.
        for h,g in self.covered(curve):
            if curve.intersection(g.buffer(self.tol)).length>max(12*self.tol,curve.length*.06):return
        pt=plain(points)
        key=digest([action,layer,np.round(pt,8).tolist() if action!='add' else sorted(np.round(pt,8).tolist())])
        x=self.found.setdefault(key,dict(operation=dict(action=action,layer=layer,points=pt),proof=[]))
        x['proof'].append(dict(rule=rule,handles=sorted(set(witness))))
    def hatches(self):
        """Unlinked material boundary, two supported ends and a unique missing edge."""
        for h,e in self.entities.items():
            if e.dxftype()!='HATCH' or e.dxf.associative or e.dxf.solid_fill or not self.enabled(e):continue
            if not np.allclose(list(e.dxf.extrusion),(0,0,1)) or abs(e.dxf.elevation.z)>self.tol:continue
            for p in e.paths:
                if not getattr(p,'is_closed',False) or not hasattr(p,'vertices') or not 4<=len(p.vertices)<=2500:continue
                if any(v[2] for v in p.vertices):continue
                arr=np.array(p.vertices)[:,:2];face=sh.Polygon(arr)
                if not (face.is_valid and face.area>self.tol*face.length):continue
                failures=[];support=[]
                for a,b in zip(arr,np.roll(arr,-1,axis=0)):
                    line=sh.LineString([a,b])
                    if line.length<=self.tol:continue
                    anchor=[]
                    for src,g in self.covered(line):
                        if self.owner(src) and line.difference(g.buffer(self.tol)).length<=self.tol:
                            anchor.append(src)
                    if len(anchor)==1:support+=anchor
                    else:failures.append((a,b))
                if len(failures)!=1 or len(set(support))<3:continue
                a,b=failures[0];layers={self.owner(k) for k in support}
                if len(layers)!=1:continue
                # The two termini must be supported by different strokes,
                # neither a crossing nor a mere continuation of the same path.
                ends=[]
                for x in [a,b]:
                    ends.append([k for k,q,s in self.lines if k in support and min(norm(q-x),norm(s-x))<=self.tol])
                if all(ends) and not set(ends[0])&set(ends[1]):
                    self.submit('add',layers.pop(),[a,b],sh.LineString([a,b]),'HATCH_LOOP_AND_TWO_TERMINI',[h]+support)
                    continue
                # A projected bore across two through walls may end at T-junctions.
                for axis in (0,1):
                    other=1-axis
                    if abs(a[other]-b[other])>self.tol:continue
                    for circle,c,radius in self.circles:
                        if abs(abs(a[other]-c[other])-radius)>self.tol:continue
                        mirror=a[other]+2*(c[other]-a[other])
                        pairs=[];walls=[]
                        for key,u,v in self.lines:
                            if self.owner(key) not in layers:continue
                            if abs(u[other]-mirror)<self.tol and abs(v[other]-mirror)<self.tol and np.allclose(sorted([u[axis],v[axis]]),sorted([a[axis],b[axis]]),rtol=0,atol=self.tol):
                                pairs.append(key)
                            if abs(u[axis]-v[axis])<self.tol and key in support and min(norm(a-u),norm(a-v),norm(b-u),norm(b-v))>self.tol and min(sh.Point(a).distance(sh.LineString([u,v])),sh.Point(b).distance(sh.LineString([u,v])))<self.tol:walls.append(key)
                        if len(pairs)==1 and len(walls)==2:
                            self.submit('add',next(iter(layers)),[a,b],sh.LineString([a,b]),'HATCH_BORE_AND_OPPOSITE_WALL',[h,circle]+support+pairs)
    def diameters(self):
        """Two diameter definition points, native reading and a matching pair in the section."""
        eps=self.tol
        for h,e in self.entities.items():
            if e.dxftype()!='DIMENSION' or e.dxf.dimtype&7!=3 or not self.enabled(e):continue
            if e.dxf.text not in ('','<>',None) or h not in self.dim:continue
            a=xy(e.dxf.defpoint);b=xy(e.dxf.defpoint4);c=(a+b)/2;r=norm(a-b)/2
            n=self.dim[h];labels=n['values']
            if abs(r*2-n['measure'])>eps or r<20*eps or len(labels)!=1 or n['linearFactor']!=1:continue
            label=labels[0].lstrip('Ø⌀∅Φ ').replace(',','.')
            if not re.fullmatch(r'\d+(\.\d+)?',label) or abs(float(label)-2*r)>.500001*10**(-n['precision']):continue
            same=[(k,rad) for k,pt,rad in self.circles if norm(pt-c)<=eps]
            if not same or any(abs(rad-r)<=eps for _,rad in same):continue
            layers={self.owner(k) for k,_ in same}
            if None in layers or len(layers)!=1:continue
            layer=layers.pop()
            # Independent centerline and identically located section ends.
            pairs=[]
            for axis in (0,1):
                cross=1-axis;levels=defaultdict(list)
                for k,u,v in self.lines:
                    if abs(u[cross]-v[cross])>eps:continue
                    lo,hi=sorted([u[axis],v[axis]])
                    for i in (-1,0,1):
                        if abs(u[cross]-c[cross]-i*r)<=eps:levels[i].append((k,lo,hi))
                for k,lo,hi in levels[-1]:
                    for m,s,t in levels[1]:
                        if max(abs(lo-s),abs(hi-t))>eps or min(abs(lo-c[axis]),abs(hi-c[axis]))<=r:continue
                        for j,lmt,rmt in levels[0]:
                            g=self.entities[j]
                            typ=(g.dxf.layer+' '+g.dxf.linetype+' '+self.doc.layers.get(g.dxf.layer).dxf.linetype).upper()
                            if 'CENT' not in typ and 'AXIS' not in typ:continue
                            if lmt<=lo+eps and rmt>=hi-eps:pairs.append([k,m,j])
            if len(pairs)!=1:continue
            self.submit('bore182',layer,[c,[r,0]],sh.Point(c).buffer(r,quad_segs=192).boundary,
                        'DIAMETER_CENTER_AND_SECTION',[h]+pairs[0]+[k for k,_ in same])
    def mirror(self):
        """Use a unique axis through two distinct concentric families plus exact analytic tangency."""
        eps=self.tol;centers=[]
        for h,c,r in self.circles:
            g=[j for j,x,R in self.circles if norm(x-c)<=eps and abs(r-R)>eps]
            if g and all(norm(x[0]-c)>eps for x in centers):centers.append((c,g+[h]))
        if len(centers)!=2:return
        (c,s1),(b,s2)=centers
        u=(b-c)/norm(b-c);M=2*np.outer(u,u)-np.eye(2)
        reflect=lambda p:c+M@(p-c)
        def tangent(x,t):
            dest=[]
            for k,o,r,start,end in self.arcs:
                if min(norm(x-start),norm(x-end))<=eps and abs(np.dot(t,x-o))<eps:dest.append(k)
            return dest
        # If both sides are gone, require a unique pair of separated external
        # common tangents, anchored at all four original fillet endpoints.
        # Each opposite endpoint must meet an existing concentric outer circle.
        if 4<=len(self.arcs)<=128:
            terminals=[]
            for k,o,r,p,q in self.arcs:
                layer=self.owner(k)
                if not layer:continue
                for x,y in ((p,q),(q,p)):
                    anchors=[j for j,m,R in self.circles if j in s1+s2 and self.owner(j)==layer and
                             abs(norm(y-m)-R)<eps and abs(norm(o-m)-R-r)<eps]
                    if len(anchors)!=1 or len(tangent(x,(x-o)[::-1]*[1,-1]/r))!=1:continue
                    if any(j!=k and g.distance(sh.Point(x))<eps for j,g in self.covered(sh.Point(x))):continue
                    terminals.append((k,o,r,x,y,anchors[0],layer))
            pairs=[]
            for A,B in combinations(terminals,2):
                i,o,r,p,_,j,l=A;k,m,R,q,_,g,n=B
                if l!=n or (j in s1)==(g in s1) or norm(p-q)<=eps:continue
                v=(p-q)/norm(p-q)
                if max(abs(np.dot(v,p-o)),abs(np.dot(v,q-m)))>eps or np.dot(p-o,q-m)<=0:continue
                gap=sh.LineString([p,q])
                if any(w not in (i,k) and path.distance(gap)<eps for w,path in self.covered(gap)):continue
                pairs.append(sorted([A,B],key=lambda t:t[5]))
            if len(pairs)==2:
                a,b=pairs
                ids=[e[0] for e in a+b];layer=a[0][-1]
                if (len(set(ids))==4 and b[0][-1]==layer and
                    all(i[5]==j[5] and abs(i[2]-j[2])<eps and all(norm(reflect(i[t])-j[t])<eps for t in (1,3,4))
                        for i,j in zip(a,b)) and
                    sh.LineString([e[3] for e in a]).distance(sh.LineString([e[3] for e in b]))>eps*20):
                    old=dict(self.found)
                    for pair in pairs:
                        points=[e[3] for e in pair]
                        self.submit('add',layer,points,sh.LineString(points),'PAIRED_OUTER_TANGENTS',s1+s2+ids)
                    if len(self.found)!=len(old)+2:self.found=old
        for h,p,q in self.lines:
            if not self.owner(h):continue
            a,b=reflect(p),reflect(q);t=(a-b)/norm(a-b)
            evidence=[tangent(x,d) for x,d in [(a,t),(b,t),(p,M@t),(q,M@t)]]
            if all(len(s)==1 for s in evidence) and len({s[0] for s in evidence})==4:
                self.submit('add',self.owner(h),[a,b],sh.LineString([a,b]),'MIRROR_FOUR_TANGENCIES',s1+s2+[h]+[s[0] for s in evidence])
        for h,o,r,p,q in self.arcs:
            if not self.owner(h):continue
            center,a,b=reflect(o),reflect(q),reflect(p)
            if any(abs(R-r)<eps and norm(center-x)<eps for _,x,R,_,_ in self.arcs):continue
            def anchors(x):
                lines=[k for k,u,v in self.lines if min(norm(u-x),norm(v-x))<eps and abs(np.dot((u-v)/norm(u-v),x-center))<eps]
                circles=[k for k,m,R in self.circles if abs(norm(x-m)-R)<eps and abs(abs(np.dot((x-m)/R,(x-center)/r))-1)<1.e-8]
                return lines,circles
            la,ca=anchors(a);lb,cb=anchors(b)
            if not ((len(la)==len(cb)==1) or (len(lb)==len(ca)==1)):continue
            start,end=polar(a-center),polar(b-center)
            if (end-start)%math.tau>math.pi:continue
            self.submit('arc182',self.owner(h),[center,[r,start],[end,0]],sh.LineString(arc_xy(center,r,start,end)),
                        'MIRROR_ANALYTIC_TANGENCY',s1+s2+[h]+la+lb+ca+cb)
    def run(self):
        self.hatches();self.diameters();self.mirror()
        return list(self.found.values())

def independent(candidates,tol):
    if len(candidates)==1:return True
    if len(candidates)!=2 or any(x['operation']['action']!='add' for x in candidates):return False
    a,b=candidates
    if sh.LineString(a['operation']['points']).distance(sh.LineString(b['operation']['points']))<=20*tol:return False
    def witnesses(x):return {h for z in x['proof'] for h in z['handles']}
    return (not witnesses(a).intersection(witnesses(b)) or
            (a['proof']==b['proof'] and len(a['proof'])==1 and a['proof'][0]['rule']=='PAIRED_OUTER_TANGENTS'))

def infer(dxf,measure):
    before=[file_hash(dxf),file_hash(measure)]
    sheet=Sheet(dxf,measure);candidates=sheet.run()
    require(before==[file_hash(dxf),file_hash(measure)],'CHANGED')
    return dict(status='PROPOSED' if independent(candidates,sheet.tol) else 'HOLD',approved=False,candidates=candidates,
        scope='INTRA_DRAWING_GEOMETRY_ONLY',input=before,unit_code=sheet.doc.units)
