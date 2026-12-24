"""Fail closed on lost geometry, hidden layers, stale dimensions or changed tables."""
from pathlib import Path
import math,subprocess,tempfile
from collections import Counter,defaultdict
import ezdxf
import numpy as np
import shapely as sh
from draft_sources import require,compare
from intent_marks import dims
from native14 import read
from unlinked import physical

def registry(plan):
    rows=defaultdict(list)
    for v in plan['views']:
        for pts,layer in zip(v['paths'],v['layers'],strict=True):
            rows[layer].append(np.array(pts)+v['origin'])
        for pts in v.get('hidden',[]):
            rows[v['layer']+'-HID'].append(np.array(pts)+v['origin'])
    return rows

def visible(doc,e):
    l=doc.layers.get(e.dxf.layer)
    return not (e.dxf.invisible or l.is_off() or l.is_frozen() or l.dxf.plot==0 or e.dxf.layer.upper()=='DEFPOINTS')
def linepath(e,f):
    t=e.dxftype()
    if t=='LINE':
        p=np.array([e.dxf.start,e.dxf.end])
        require(np.max(abs(p[:,2]))<1.e-7,'OUT_OF_PLANE')
        return p[:,:2]*f
    require(t=='LWPOLYLINE' and not e.closed and not e.has_width and not e.has_arc and abs(e.dxf.elevation)<1.e-7,'PATH_CHANGED')
    return np.array(e.get_points('xy'))*f

def pair_paths(ref,found,name):
    """One-to-one matching. No rounding-sensitive bins or shared overlap counts."""
    require(len(ref)==len(found),f'COUNT {name} need {len(ref)} got {len(found)}')
    if not ref:return 0.
    locator=sh.STRtree([sh.Point(p.mean(0)) for p in found])
    used=set();errors=[]
    for i,p in enumerate(ref):
        opts=[]
        for j in locator.query(sh.Point(p.mean(0)),predicate='dwithin',distance=.00001):
            if j in used or len(found[j])!=len(p):continue
            q=found[j]
            delta=min(np.max(abs(p-q)),np.max(abs(p-q[::-1])))
            if delta<=.00001:opts.append((float(delta),j))
        require(opts,f'UNMATCHED {name} {i} at {str(p[0])}')
        d,j=min(opts);used.add(j);errors.append(d)
    return max(errors)

def extra_geometry(plan,doc):
    expected=defaultdict(list);observed=defaultdict(list)
    for e in plan['annotations']:
        k=e['type']
        if k=='line':a=[e['p'],e['q']]
        elif k=='polyline':a=e['points']+([e['points'][0]] if e['closed'] else [])
        elif k=='text':a=[[*e['p'],e['height']]]
        elif k=='circle':a=[[*e['center'],e['radius']]]
        expected[(e['layer'],k,e.get('value',''))].append(np.array(a))
    for e in doc.modelspace():
        d=e.dxf;kind=e.dxftype()
        if d.layer.startswith('V') or kind in ('HATCH','DIMENSION','ACAD_TABLE'):continue
        require(visible(doc,e),'HIDDEN_FRAME_OR_LABEL')
        if kind=='LINE':a=np.array([d.start,d.end])[:,:2]
        elif kind=='LWPOLYLINE':
            a=np.array(e.get_points('xy'))
            if e.closed:a=np.vstack([a,a[0]])
        elif kind=='TEXT':a=np.array([[d.insert.x,d.insert.y,d.height]])
        elif kind=='CIRCLE':a=np.array([[d.center.x,d.center.y,d.radius]])
        else:raise ValueError('UNPLANNED '+kind)
        observed[(d.layer,kind.lower().replace('lwpolyline','polyline'),d.text if kind=='TEXT' else '')].append(a)
    require(set(observed)==set(expected),'ANNOTATIONS_CHANGED')
    for k,v in expected.items():pair_paths(v,observed[k],k[0])

def check_geometry(plan,doc):
    f=physical(doc)
    require(f==(25.4 if plan['unit']=='in' else 1.),'UNITS_CHANGED')
    require(abs(doc.header.get('$LTSCALE')-plan['native']['scale'])<1.e-7,'LINETYPE_SCALE')
    if 'annotations' in plan:extra_geometry(plan,doc)
    ref=registry(plan)
    actual=defaultdict(list);rings=[];patterns=[]
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer.startswith('V'):
            require(layer in ref and visible(doc,e),'HIDDEN_OR_UNPLANNED '+layer)
            require(e.dxf.color==256 and e.dxf.linetype.upper()=='BYLAYER','OBJECT_OVERRIDE')
            l=doc.layers.get(layer)
            require(l.dxf.linetype.upper()==('SHORT-HIDDEN' if layer.endswith('-HID') else 'CONTINUOUS'),'LINETYPE_CHANGED')
            require(not e.dxf.hasattr('extrusion') or e.dxf.extrusion.isclose((0,0,1)),'MIRRORED_PATH')
            actual[layer].append(linepath(e,f))
        if e.dxftype()=='HATCH':
            require(visible(doc,e) and layer=='CUT-FILL','HATCH_VISIBILITY')
            require(e.pattern is not None and len(e.pattern.lines)==1,'INVALID_PATTERN')
            t=e.pattern.lines[0]
            patterns.append((float(t.angle)%180,float(np.linalg.norm(np.array(t.offset)))*f/plan['scale']))
            for path in e.paths:
                p=np.array(path.vertices)[:,:2]*f
                if np.linalg.norm(p[0]-p[-1])>1.e-6:p=np.vstack([p,p[0]])
                rings.append(p)
    ringref=[np.array(g)+v['origin'] for v in plan['views'] for r in v['rings'] for g in [r['outer']]+r['holes']]
    pair_paths(ringref,rings,'SECTION_BOUNDARY')
    planned=[r.get('hatch',(45.,math.sqrt(2)*2.15)) for v in plan['views'] for r in v['rings']]
    require(len(planned)==len(patterns) and all(np.allclose(a,b,rtol=0,atol=1.e-5) for a,b in zip(planned,patterns)),'HATCH_PATTERN_CHANGED')
    result={}
    for name,row in ref.items():
        error=pair_paths(row,actual[name],name)
        result[name]=dict(count=len(row),max_error_mm=error,
                 length_mm=float(sum(np.linalg.norm(np.diff(p,axis=0),axis=1).sum() for p in row)))
    # Also ensure the index leader targets a vertex of the intended projected body.
    for item in plan['linked_items']:
        if 'target' not in item:continue
        require(np.min(np.linalg.norm(np.vstack(actual[item['layer']])-np.array(item['target'])*plan['scale'],axis=1))<1.e-5,'BALLOON_ANCHOR')
    return dict(layers=result,loops=len(rings),total=sum(x['count'] for x in result.values()))

def native_dimensions(plan,doc,measured=None):
    f=physical(doc);d=plan['dimensions']
    entities=list(doc.modelspace().query('DIMENSION'))
    require(all(visible(doc,e) and e.dxf.geometry in doc.blocks for e in entities),'HIDDEN_DIMENSION_OR_BLOCK')
    found=dims(doc,f,allow_diameter=any(t.get('diameter') for t in d))
    require(len(found)==len(d),'DIMENSION_COUNT')
    used=set()
    for a in d:
        x,y=np.array(sorted(a['points'],key=lambda p:p[a['axis']]))
        ids=[i for i,t in enumerate(found) if i not in used and t['axis']==a['axis'] and t['diameter']==bool(a.get('diameter')) and
            np.max(abs(t['a']-x))<1.e-5 and np.max(abs(t['b']-y))<1.e-5 and abs(t['amount']-a['mm'])<1.e-5]
        require(ids,'DIMENSION_DATUM_OR_VALUE');used.add(ids[0])
    texts=[e for e in doc.modelspace() if e.dxftype()=='TEXT']
    require(all(visible(doc,e) for e in texts) and Counter(e.dxf.text for e in texts)==Counter(plan['text']),'LABEL_LOST')
    if measured is None:return len(found)
    native={r['id']:r for r in measured if r['kind']=='DIM'}
    require(len(native)==len(found),'NATIVE_DIMENSION_COUNT')
    for t in found:
        item=native[t['handle']]
        import re
        def norm(s):return re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','Ø',s)
        require(abs(item['measure']*f-t['amount'])<1.e-5 and [norm(x) for x in item['values']]==[norm(t['shown'])],'DISPLAY_CHANGED')
    tables=[a for a in measured if a['kind']=='TABLE']
    expected=plan['native']['rows']
    require(len(tables)==int(bool(expected)),'TABLE_COUNT')
    if expected:
        actual=tables[0]['rows']
        require(len(actual)==len(expected) and all(a==b+['']*(len(a)-len(b)) for a,b in zip(actual,expected)),'TABLE_CONTENT')
        box=np.array(tables[0]['box'])/plan['native']['scale']
        anchor=np.array(plan['native']['table'])/plan['native']['scale']
        require(np.max(abs(box[[0,3]]-anchor))<.1 and box[0]>25 and box[1]>36 and box[2]<415 and box[3]<269,'TABLE_OUTSIDE')
    return len(found)

def collision_report(measured,plan):
    scale=plan['native']['scale']
    problems=[];boxes=[]
    # Paper millimetres. Native text boxes include the installed font metrics.
    for r in measured:
        tag=r.get('text',r.get('values',r['kind']))
        for row in (r['boxes'] if 'boxes' in r else [r['box']]):
            p=np.array(row)/scale
            if p[0]<25 or p[1]<5 or p[2]>415 or p[3]>292:problems.append([tag,'OUTSIDE'])
            for label,b in boxes:
                if np.min(np.minimum(p[2:],b[2:])-np.maximum(p[:2],b[:2]))>-.2:problems.append([tag,label])
            boxes.append((tag,p))
    frame=registry(plan)
    material=[sh.LineString(x/plan['scale']) for layer,group in frame.items()
              if not layer.endswith('-HID') for x in group]
    tree=sh.STRtree(material)
    for label,p in boxes:
        rect=sh.box(*p)
        if len(tree.query(rect,predicate='intersects')):problems.append([label,'VISIBLE_EDGE'])
    return dict(boxes=len(boxes),intersections=problems)

def plotted(pdf,plan,ppi=254):
    from PIL import Image,ImageFilter
    with tempfile.TemporaryDirectory() as td:
        out=Path(td)/'page'
        subprocess.run(['pdftoppm','-singlefile','-gray','-r',str(ppi),str(pdf),str(out)],
                       capture_output=True,check=True,timeout=120)
        from io import BytesIO
        with Image.open(BytesIO(out.with_suffix('.pgm').read_bytes())) as im:
            w,h=im.size
            require(abs(w-420*ppi/25.4)<=2 and abs(h-297*ppi/25.4)<=2,'NOT_LANDSCAPE_A3')
            # 0.1 mm local search to account for antialiasing, lineweight and pixel alignment.
            ink=np.asarray(im.filter(ImageFilter.MinFilter(3)))<187
    count=0;blanks=[];dashes=[]
    for layer,rows in registry(plan).items():
        for i,row in enumerate(rows):
            pts=row/plan['scale']
            length=np.linalg.norm(np.diff(pts,axis=0),axis=1)
            cumul=np.r_[0,np.cumsum(length)]
            z=np.linspace(0,cumul[-1],max(3,int(math.ceil(cumul[-1]/.08))+1))
            x,y=[np.interp(z,cumul,pts[:,j]) for j in [0,1]]
            col=np.floor(x*ppi/25.4).astype(int)
            line=np.floor((297-y)*ppi/25.4).astype(int)
            require((col>=0).all() and (col<w).all() and (line>=0).all() and (line<h).all(),'OFF_PAPER')
            ok=ink[line,col]
            if layer.endswith('-HID'):
                runs=np.diff(np.r_[-1,np.flatnonzero(ok),len(ok)])-1
                gap=float(max(runs)*(z[1]-z[0]))
                dashes.append(gap)
                if gap>1.6:blanks.append([layer,i,'dash',gap])
            else:
                count+=len(ok)
                if not np.all(ok):
                    j=int(np.flatnonzero(~ok)[0])
                    blanks.append([layer,i,int((~ok).sum()),round(x[j],3),round(y[j],3)])
    return dict(dpi=ppi,search_px=1,visible_samples=count,max_hidden_blank_mm=max(dashes or [0]),
                failures=len(blanks),examples=blanks[:10])

def check_page(folder,plan,native=True):
    doc=ezdxf.readfile(Path(folder)/('readback.dxf' if native else 'draft.dxf'))
    evidence=check_geometry(plan,doc)
    measured=read(Path(folder)/'measured.json') if native else None
    evidence.update(dimensions=native_dimensions(plan,doc,measured))
    if native:
        evidence['boxes']=collision_report(measured,plan)
        evidence['plot']=plotted(Path(folder)/'sheet.pdf',plan)
        require(not evidence['boxes']['intersections'],'TEXT_COLLISION '+str(evidence['boxes']['intersections'][:4]))
        require(not evidence['plot']['failures'],'PLOT_GAP '+str(evidence['plot']['examples'][:3]))
        if any(len(e.paths)>1 for e in doc.modelspace().query('HATCH')):
            from print163 import voids
            evidence['void_checks']=voids(doc,Path(folder)/'sheet.pdf')
    return evidence
