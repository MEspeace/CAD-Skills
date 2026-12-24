"""Source-versus-readback validation for 1.5.7. No view writer or generated paths in the semantic checks."""
from pathlib import Path
import sys,math,re,json,argparse
import numpy as np,shapely as sh,ezdxf
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from collections import defaultdict
import oracle156,oracle157,sizecheck157,surface157
from audit156 import check_header,read,digest,poly,extent,on
from intent_marks import dims

def need(x,msg):
    if not x:raise ValueError('READ157_'+msg)
def measured(loc,doc):
    tabs=[e['rows'] for e in read(loc/'measured.json') if e['kind']=='TABLE']
    need(len(tabs)==1,'RAW_TABLE')
    sizecheck157.verify_table(doc,tabs[0]);return tabs[0]
def route_read(loc,doc,text,f,s,front,lo,hi,basis):
    entities=list(doc.modelspace())
    p=[poly(e)*f for e in entities if e.dxftype()=='LWPOLYLINE' and e.dxf.layer=='center' and on(doc,e)]
    need(len(p)==1 and text.count('A')==2,'CUT_POLYLINE')
    path=p[0];q=path-front
    need(len(q)%2==0 and 4<=len(q)<=12 and np.isfinite(q).all(),'LEG_COUNT')
    need(max(abs(q[0,0]-lo[0]),abs(q[-1,0]-hi[0]))<.001,'CUT_WIDTH')
    for point,sign in [(path[0],-1),(path[-1],1)]:
        x,y=point;t=x+7*s*sign
        required=[('outline',[[t,y],[x,y]]),('outline',[[t,y-2.5*s],[t,y+3*s]])]
        for d in [-1,1]:required.append(('fine',[[t,y-2.5*s],[t+d*.85*s,y-.15*s]]))
        for layer,pts in required:
            need(sum(np.max(abs(poly(e)*f-pts))<.0002 for e in entities if e.dxftype()=='LINE' and e.dxf.layer==layer and on(doc,e))==1,'CUT_ARROW')
    bands=[]
    for j in range(0,len(q),2):
        (left,y),(right,v)=q[j:j+2]
        need(abs(y-v)<.00001 and right>left and lo[1]<y<hi[1],'LEG_ALIGNMENT')
        if j:need(abs(bands[-1][1]-left)<.00001 and abs(bands[-1][2]-y)>.00999,'TURN_ALIGNMENT')
        bands.append([left,right,y])
    need(len(bands)==len(basis['levels'])==len(basis['turns'])+1,'ROUTE_LENGTH')
    need(np.max(abs(np.array(bands)[:,2]-basis['levels']))<.00001 and np.max(abs(np.array(bands)[1:,0]-basis['turns']))<.00001,'ROUTE_CHANGED')
    tab=measured(loc,doc)
    need(tab[1]==['LEG','FROM','TO','LEVEL'] and len(tab)==2+len(bands),'CUT_TABLE')
    for i,(row,(a,b,y)) in enumerate(zip(tab[2:],bands),1):
        obs=np.array([float(w.replace(',','.')) for w in row[1:]])*f
        need(row[0]==str(i) and np.max(abs(obs-[a-lo[0],b-lo[0],y-lo[1]]))<=.00005001*f+.000002,'CUT_COORDINATE')
    bands[0][0]=lo[0]-1;bands[-1][1]=hi[0]+1
    return np.round(bands,7).tolist()

def checks_axes(doc,solids,u,v,n,f,s,origins,bands):
    spans=defaultdict(float)
    for body in solids:
        for item in oracle156._shapes(body,TopAbs_FACE):
            face=TopoDS.Face(item);a=BRepAdaptor_Surface(face)
            if a.GetType()!=GeomAbs_Cylinder:continue
            cy=a.Cylinder();loc=cy.Location().Coord()
            if abs(abs(n@cy.Axis().Direction().Coord())-1)>1.e-9:continue
            lo,hi=extent(face)@n
            if hi-lo<.0001:continue
            spans[tuple(np.round([u@loc,v@loc,2*cy.Radius(),lo,hi],5))]+=abs(a.LastUParameter()-a.FirstUParameter())
    strokes=[poly(e)*f for e in doc.modelspace().query('LINE') if e.dxf.layer in ['center','short_axis'] and on(doc,e)]
    positions=set();lines=0
    def covered(i,k,constant,low,high):
        zero=origins[i]
        return any(np.max(abs(w[:,k]-constant-zero[k]))<.001 and min(w[:,1-k])<=zero[1-k]+low+.001 and
                   max(w[:,1-k])>=zero[1-k]+high-.001 for w in strokes)
    for (a,b,d,l,r),theta in spans.items():
        if abs(theta-2*math.pi)>.0001:continue
        positions.add((a,b))
        for k in range(2):
            need(covered(0,k,[a,b][k],[b,a][k]-d*.5-1.9*s,[b,a][k]+d*.5+1.9*s),'CENTER_CROSS')
        for i,k,at in [(1,0,a),(2,1,b)]+([(3,0,a)] if any(t<a<z and abs(b-y)<.000019 for t,z,y in bands) else []):
            need(covered(i,k,at,-r,-l),'CENTER_SPAN');lines+=1
    return len(positions)

def geometry(step,loc,key,angle,basis,doc=None):
    step=Path(step);loc=Path(loc);sha=digest(step)
    need(sha==basis.get('source'),'SOURCE_HASH')
    if doc is None:doc=ezdxf.readfile(loc/'readback.dxf')
    need(angle in ('first','third'),'ANGLE')
    scale,f,text=check_header(doc,key,angle)
    use_lines='REV   1.7.0' in text
    if use_lines:
        import hidden170
        hidden170.unique(doc)
    code=[re.fullmatch(r'U \+([XYZ]) +N \+([XYZ])',x) for x in text]
    code=[c for c in code if c]
    need(len(code)==1 and ''.join(code[0].groups())==basis['axes'],'VIEW_DIRECTIONS')
    u,n=[np.eye(3)['XYZ'.index(c)] for c in code[0].groups()];v=np.cross(n,u)
    frame=np.array([u,v,n]);need(np.linalg.det(frame)>.9999,'LEFT_FRAME')
    solids,boxes,pairs=oracle157._scene(str(step.resolve()),sha)
    raw=np.vstack([boxes[:,0].min(0),boxes[:,1].max(0)])
    lo,hi=np.sort(raw@frame.T,axis=0);a,b,c=(hi+lo)/2
    x,X=([99,237] if angle=='third' else [237,99]);y,Y=([97,210] if angle=='third' else [210,97])
    origins=np.array([[x,y],[x,Y],[X,y],[X,Y]])*scale-np.array([[a,b],[a,-c],[-c,b],[a,-c]])
    need('A-A   /   OFFSET' in text and 'SIGHT  -V     UP  -N' in text,'LABEL')
    bands=route_read(loc,doc,text,f,scale,origins[0],lo,hi,basis)
    allpaths=[[] for _ in range(4)];fill=[];patterns=[]
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer.startswith('V'):
            need(on(doc,e) and e.dxf.linetype.upper()=='BYLAYER' and e.dxf.color==256,'VISIBILITY_OVERRIDE')
            if layer.endswith('-HID'):continue
            need(layer in ['V01','V02','V03','V04-BACK','V04-CUT'],'UNKNOWN_VIEW')
            ix=int(layer[1:3])-1
            x=poly(e)*f-origins[ix]
            allpaths[ix].append(sh.LineString(x))
        if e.dxftype()=='HATCH':
            need(on(doc,e) and layer=='CUT-FILL' and e.pattern is not None and len(e.pattern.lines)==1,'HATCH_STYLE')
            paths=[np.array(p.vertices)[:,:2]*f-origins[3] for p in e.paths]
            need(paths and all(p.is_closed for p in e.paths),'OPEN_LOOP')
            fill.append(sh.Polygon(paths[0],paths[1:]))
            hatch=e.pattern.lines[0]
            patterns.append((hatch.angle%180,np.linalg.norm(hatch.offset)*f/scale))
    need(fill and all(allpaths),'MISSING_VIEW')
    for i,t in enumerate(fill):
        for j in range(i):
            if t.boundary.intersection(fill[j].boundary).length>.05:
                need(not np.allclose(patterns[i],patterns[j],atol=.001),'CONTACT_HATCH_STYLE')
    shown=[sh.union_all(parts) for parts in allpaths]
    sec=oracle157.check(step,frame,bands,fill,shown[3])
    need(all(row['area_mm2']>0 for row in sec['bands']),'VOID_LEG')
    need(len(solids)==1 or sec['cut_bodies']>=2,'EMPTY_ASSEMBLY_SECTION')
    marks=checks_axes(doc,solids,u,v,n,f,scale,origins,bands)
    measurements=dims(doc,f)
    need(len(measurements)==3 and all(on(doc,e) for e in doc.modelspace().query('DIMENSION')),'DIM_COUNT')
    for ky,base,i,sign in [(0,0,0,1),(1,0,1,1),(0,2,2,-1)]:
        x1,x2=np.sort([lo[i]*sign,hi[i]*sign])+origins[base,ky]
        need(sum(t['axis']==ky and abs(t['a'][ky]-x1)<.0001 and abs(t['b'][ky]-x2)<.0001 for t in measurements)==1,'EXTENT_DIMENSION')
    view_fn=oracle157.view
    if basis.get('gap160',False):
        from gap160check import view as view_fn
    reports=[view_fn(step,w,geo) for w,geo in zip([frame,np.array([u,-n,v]),np.array([-n,v,u])],shown[:3])]
    if use_lines:
        hidden=hidden170.check(step,doc,[frame,np.array([u,-n,v]),np.array([-n,v,u])],origins,f,shown)
        for item,evidence in zip(reports,hidden):item['hidden_lines']=evidence
    return dict(source_sha256=sha,unit='in' if f>1 else 'mm',angle=angle,profile=key,solids=len(solids),centres=marks,
                bands=bands,views=reports,section=sec,dimensions=3,actual_paths=[len(a) for a in allpaths])

def assembly(step,key,folders):
    solids,boxes,pairs=oracle157._scene(str(Path(step).resolve()),digest(step))
    low=boxes[:,0].min(0);idx=0
    for f in folders:
        loc=f/'native';d=ezdxf.readfile(loc/'readback.dxf');_,factor,_=check_header(d,key,'first',False)
        tab=measured(loc,d)
        need(tab[1]==['REF','X MIN','Y MIN','Z MIN','X SIZE','Y SIZE','Z SIZE','VOLUME'],'REGISTER_HEADER')
        for row in tab[2:]:
            need(idx<len(solids) and row[0]==f'B{idx+1:02d}','BODY_IDENTITY')
            coords=np.array([float(w.replace(',','.')) for w in row[1:7]])*factor
            need(np.max(abs(coords-np.r_[boxes[idx,0]-low,boxes[idx,1]-boxes[idx,0]]))<.0000051*factor+.000003,'BODY_PLACEMENT')
            prop=GProp_GProps();BRepGProp.VolumeProperties_s(solids[idx],prop,1.e-8,True,False)
            need(abs(float(row[7])*factor**3-abs(prop.Mass()))<.00000051*factor**3+.00001,'BODY_VOLUME')
            idx+=1
    need(idx==len(solids),'REGISTER_COVERAGE')
    return dict(bodies=idx,exact_overlap_pairs=pairs,approved=False)

def review(step,out,key,angle,basis,revision='1.5.7'):
    need(revision in ('1.5.7','1.5.8','1.5.9','1.6.0','1.7.0'),'REVISION')
    root=Path(out);step=Path(step);sha=digest(step)
    evidence=geometry(step,root/'1/native',key,angle,basis)
    folders=sorted([p for p in root.iterdir() if p.is_dir() and p.name.isdecimal()],key=lambda z:int(z.name))
    groups=defaultdict(list);ids=[]
    for i,p in enumerate(folders,1):
        loc=p/'native'
        need(i==int(p.name),'SEQUENCE')
        doc=ezdxf.readfile(loc/'readback.dxf')
        text=set(e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e))
        modes=text.intersection(['FEATURE DIMENSIONS','BODY REGISTER','SURFACE SAMPLES','OFFSET SECTION'])
        need(len(modes)==1 and ('OFFSET SECTION' in modes)==(i==1),'MODE')
        need(('REV   '+revision) in text and any(t.startswith('SOURCE   '+sha[:12].upper()) for t in text),'DOCUMENT_IDENTITY')
        name=modes.pop();groups[name].append(p);ids.append(name)
    if evidence['solids']==1:
        need(not groups['BODY REGISTER'],'EXTRA_REGISTER')
        evidence['sizes']=sizecheck157.check(step,key,groups['FEATURE DIMENSIONS'])
    else:
        need(not groups['FEATURE DIMENSIONS'],'EXTRA_SIZE')
        evidence['assembly']=assembly(step,key,groups['BODY REGISTER'])
    evidence['surface']=surface157.check(step,key,groups['SURFACE SAMPLES'])
    # Transport and ink checks come after semantic verification, never in place of it.
    from draft_check import check_page
    total=0;dimensions=0
    for p in folders:
        loc=p/'native';expected=read(p/'checks.json')
        for filename,field in [('sheet.dwg','dwg_hash'),('sheet.pdf','pdf_hash'),('readback.dxf','readback_hash')]:
            need(digest(loc/filename)==expected[field],'CHANGED_ARTIFACT '+filename)
        manifest=read(p/'proof.json');need(manifest['source']==sha and manifest['profile']==key,'SOURCE_LINK')
        actual=check_page(loc,manifest,True)
        total+=actual['plot']['visible_samples'];dimensions+=actual['dimensions']
    need(digest(step)==sha,'STEP_CHANGED')
    evidence.update(print_samples=total,native_dimensions=dimensions,pages=ids,approved=False)
    return evidence
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step',type=Path);cli.add_argument('folder',type=Path);cli.add_argument('--profile',required=True)
    cli.add_argument('--projection',required=True,choices=['first','third']);cli.add_argument('--route',type=Path,required=True)
    args=cli.parse_args();print(json.dumps(review(args.step,args.folder,args.profile,args.projection,read(args.route)),indent=1,allow_nan=False))
