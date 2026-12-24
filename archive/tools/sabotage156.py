"""Produce quarantined, deliberately defective DWG/PDF pairs in isolated AutoCAD.

Pass one or more page directories (each with draft.dxf, proof.json, native/).
For the 1.5.6 matrix supply all eight page folders and --extra-case BridgeCN_B.
This applies three geometry faults to each, plus two extras on BridgeCN_B.
This only confirms the requested mutation survived DWG save/reopen. Production
acceptance must be performed independently using the original STEP and readback.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse, io, subprocess, sys
import numpy as np
import shapely as sh
import ezdxf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'cad/cad-draw-2d/scripts'))
from native14 import backend, digest, read, write

RUN = ROOT/'runs/1.5.6'
KINDS = ('rear', 'section', 'center', 'arrow', 'dimension')

def need(test, message):
    if not test:
        raise ValueError(message)

def points(e):
    if e.dxftype() == 'LINE':
        return np.array([e.dxf.start, e.dxf.end])[:, :2]
    need(e.dxftype() == 'LWPOLYLINE' and not e.has_arc, 'Expected a linear outline')
    return np.array(e.get_points('xy'))

def signature(e):
    tag = (e.dxf.layer, e.dxftype())
    flat = lambda arr: tuple(np.asarray(arr).round(7).ravel())
    if tag[1] in ('LINE', 'LWPOLYLINE'):
        return tag + (flat(points(e)),)
    if tag[1] == 'HATCH':
        return tag + tuple(flat(p.vertices) for p in e.paths)
    if tag[1] == 'DIMENSION':
        return tag + (round(e.get_measurement(), 7), e.dxf.text)
    if tag[1] == 'TEXT':
        return tag + (flat(e.dxf.insert), e.dxf.text)
    return tag

def counts(doc):
    return Counter(signature(e) for e in doc.modelspace())

def print_delta(page, folder):
    """Observe a visible mutation, not drawing correctness. Only compare matched hashes."""
    from PIL import Image
    def ink(pdf):
        data=subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',str(pdf)],
                            capture_output=True,check=True,timeout=90).stdout
        with Image.open(io.BytesIO(data)) as im:
            return np.asarray(im)<185
    row=read(folder/'mutation.json')
    for directory,key in ((page,'original'),(folder,'faulty')):
        for ext in ('pdf','dwg'):
            need(digest(directory/'native'/('sheet.'+ext))==row[key+'_'+ext],'Stale plotting evidence')
    need(digest(folder/'native/readback.dxf')==row['faulty_readback'],'Stale DXF')
    original=ink(page/'native/sheet.pdf')
    changed=ink(folder/'native/sheet.pdf')
    need(original.shape==changed.shape,'Paper size changed')
    mask=original!=changed
    y,x=np.nonzero(mask)
    need(x.size>0,'No visible change '+row['rel'])
    height=original.shape[0]
    box=[int(x.min())/10,(height-1-int(y.max()))/10,
         (int(x.max())+1)/10,(height-int(y.min()))/10]
    return dict(case=row['case'],kind=row['kind'],dpi=254,threshold=185,
                original_pdf=row['original_pdf'],faulty_pdf=row['faulty_pdf'],
                removed=int((original&mask).sum()),added=int((changed&mask).sum()),paper_mm=box)

def remove(space, plan, f, rear):
    bounds = np.array(plan['views'][0]['bounds'])/f
    candidates = []
    for e in space:
        if rear:
            if e.dxf.layer != 'V04-BACK': continue
        else:
            if e.dxf.layer not in ('center', 'short_axis') or e.dxftype() != 'LINE': continue
            # Look specifically for a member of an actual crosshair in the front view.
            p = points(e)
            mid = p.mean(0)
            if not ((bounds[0] < mid).all() and (mid < bounds[1]).all()): continue
            if abs(p[0, 1]-p[1, 1]) > 1.e-6: continue
            vertical = [x for x in space if x.dxf.layer in ('center','short_axis')
                        and x.dxftype() == 'LINE' and abs(x.dxf.start.x-x.dxf.end.x) < 1.e-6
                        and np.linalg.norm(points(x).mean(0)-mid)*f < .0001]
            if not vertical: continue
        line = sh.LineString(points(e)*f)
        candidates.append((line.length, e, line))
    need(candidates, 'No separable rear path' if rear else 'No front centre cross')
    if not rear:
        # Avoid removing an almost-coincident duplicate under a second centre mark.
        unique = [item for item in candidates if all(
            item[1] is other[1] or item[2].distance(other[2]) > .003 for other in candidates)]
        if unique: candidates = unique
        # Prefer off-axis mounting holes rather than the middle of the part.
        off_axis = [item for item in candidates if
                    np.linalg.norm(np.asarray(item[2].centroid.coords[0])-bounds.mean(0)*f) > .05]
        if off_axis: candidates = off_axis
    length, e, line = max(candidates, key=lambda row: row[0])
    record = dict(layer=e.dxf.layer, handle=e.dxf.handle, length_mm=length,
                  bounds_paper_mm=(np.array(line.bounds)/plan['scale']).tolist())
    space.delete_entity(e)
    return record

def move_edge(space, plan, f):
    """Displace both ends of one span, maintaining a closed, matching hatch."""
    loops = []
    for e in space.query('*[layer=="V04-CUT"]'):
        p = points(e)
        need(len(p) >= 4 and np.linalg.norm(p[0]-p[-1]) < 1.e-7, 'Cut loop not closed')
        for hatch in space.query('HATCH[layer=="CUT-FILL"]'):
            for boundary in hatch.paths:
                q = np.array(boundary.vertices)[:, :2]
                if p.shape == q.shape and np.allclose(p, q, rtol=0., atol=1.e-7):
                    for i, d in enumerate(np.diff(p, axis=0)):
                        loops.append((np.linalg.norm(d), i, p, e, hatch, boundary))
    paper = plan['scale']/f
    for length, i, p, e, hatch, boundary in sorted(loops, key=lambda x: -x[0]):
        if length < paper*.05: continue
        d = (p[i+1]-p[i])/length
        for amount in (.85, -.85, .4, -.4, .2, -.2):
            q = p[:-1].copy()
            shift = np.array([-d[1], d[0]])*paper*amount
            q[[i, (i+1)%len(q)]] += shift
            poly = sh.Polygon(q)
            if not poly.is_valid or poly.area < 1.e-8: continue
            if abs(poly.area - sh.Polygon(p).area) < .01*paper**2: continue
            q = np.vstack([q, q[0]])
            e.set_points(q, format='xy')
            boundary.vertices = [(float(x), float(y), 0.) for x, y in q]
            return dict(layer=e.dxf.layer, handle=e.dxf.handle, hatch=hatch.dxf.handle,
                        edge=i, original_span_mm=float(length*f),
                        displacement_paper_mm=(shift/paper).tolist(),
                        bounds_paper_mm=(np.array(sh.LineString(p[i:i+2]).bounds)/paper).tolist())
    raise ValueError('No suitable coupled cut/hatch edge')

def arrow(space, plan, f):
    """Reverse the left cutting arrow, keeping the cut height unchanged."""
    paper = plan['scale']/f
    left = plan['views'][0]['bounds'][0][0]/f
    heads = [e for e in space.query('LINE[layer=="fine"]')
             if e.dxf.start.x < left and abs((e.dxf.end.y-e.dxf.start.y)/paper-2.) < .001
             and abs(abs((e.dxf.end.x-e.dxf.start.x)/paper)-.8) < .001]
    need(len(heads)==2, 'Arrow head not found')
    x = heads[0].dxf.start.x
    y = heads[0].dxf.end.y
    shaft = [e for e in space.query('LINE[layer=="fine"]')
             if max(abs(e.dxf.start.x-x),abs(e.dxf.end.x-x)) < 1.e-6
             and min(e.dxf.start.y,e.dxf.end.y) < y < max(e.dxf.start.y,e.dxf.end.y)]
    need(len(shaft)==1, 'Arrow shaft not found')
    for e in heads+shaft:
        for field in ('start','end'):
            old = e.dxf.get(field)
            setattr(e.dxf,field,(old.x,2*y-old.y,0))
    return dict(layer='fine', handles=[e.dxf.handle for e in heads+shaft],
                left_arrow='up',right_arrow='down',cut_height_paper_mm=y/paper)

def dimension(space, plan, f):
    # Keep the physical extension points intact. Alter both displayed and
    # stored text to prevent regenerating the correct text during DWG save.
    e = max(space.query('DIMENSION'), key=lambda x:x.get_measurement())
    before = float(e.get_measurement())
    text = ('%.4f'%(before+(.125 if f>1 else 3.))).rstrip('0').rstrip('.')
    if plan['profile']=='DE-M': text = text.replace('.',',')
    labels = list(e.get_geometry_block().query('MTEXT'))
    need(len(labels)==1, 'Expected one text per dimension')
    e.dxf.text = text
    labels[0].text = text
    return dict(layer=e.dxf.layer,handle=e.dxf.handle,actual_mm=before*f,
                wrong_display=text,unit=plan['unit'])

def produce(page, kind, dest, dll):
    case = page.parent.name
    rel = case+'/'+kind
    folder = dest/rel
    source = page/'draft.dxf'
    plan = read(page/'proof.json')
    valid = page/'native'
    original = {name:digest(page/name) for name in (
        'proof.json','draft.dxf','native/sheet.dwg','native/sheet.pdf','native/readback.dxf')}
    doc = ezdxf.readfile(source)
    f = {1:25.4,4:1.}[doc.units]
    need(abs(plan['native']['scale']*f-plan['scale'])<1.e-7,'Unit conflict')
    m = doc.modelspace()
    before = counts(doc)
    if kind in ('rear','center'):
        change = remove(m,plan,f,kind=='rear')
    else:
        change = dict(section=move_edge, arrow=arrow, dimension=dimension)[kind](m,plan,f)
    after = counts(doc)
    expected_drop, expected_add = before-after, after-before
    need(sum(expected_drop.values())==dict(rear=1,center=1,section=2,arrow=3,dimension=1)[kind],
         'Unexpected change footprint')
    folder.mkdir(parents=True,exist_ok=False)
    doc.saveas(folder/'wrong.dxf')
    native = folder/'native'
    measured = backend(folder/'wrong.dxf',native,plan['native'],dll)
    baseline = counts(ezdxf.readfile(valid/'readback.dxf'))
    observed = counts(ezdxf.readfile(native/'readback.dxf'))
    need(baseline-observed==expected_drop and observed-baseline==expected_add,
         'Native readback mutation differs from request: '+rel)
    if kind=='dimension':
        rows=[r for r in measured if r['kind']=='DIM' and r['values']==[change['wrong_display']]]
        need(len(rows)==1 and abs(rows[0]['measure']*f-change['actual_mm'])<1.e-6,
             'Native override did not survive')
    need(all(digest(page/name)==value for name,value in original.items()),'Source changed')
    result = dict(case=case,profile=plan['profile'],kind=kind,rel=rel,source_sha256=plan['source'],
        original_dwg=original['native/sheet.dwg'],original_pdf=original['native/sheet.pdf'],
        original_dxf=original['draft.dxf'],faulty_dwg=digest(native/'sheet.dwg'),
        faulty_pdf=digest(native/'sheet.pdf'),faulty_readback=digest(native/'readback.dxf'),
        change=change,readback=dict(before=baseline.total(),after=observed.total(),
            removed=expected_drop.total(),added=expected_add.total(),confirmed=True))
    write(folder/'mutation.json',result)
    print('DWG',rel,flush=True)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pages',type=Path,nargs='+',help='Original page directories, one per unique case')
    p.add_argument('--dll',type=Path,default=RUN/'bin/CadReview14.dll')
    p.add_argument('--out',type=Path,required=True,help='Fresh fault-only directory')
    p.add_argument('--workers',type=int,choices=[1,2],default=2)
    p.add_argument('--ink',action='store_true',help='Compare each fault PDF with its exact reference')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--kinds',nargs='+',choices=KINDS,default=KINDS)
    group.add_argument('--extra-case',help='Only this case also gets arrow and display overrides')
    a=p.parse_args()
    names=[page.parent.name.lower() for page in a.pages]
    need(len(names)==len(set(names)) and len(a.kinds)==len(set(a.kinds)), 'Duplicate jobs')
    need(a.extra_case is None or a.extra_case.lower() in names, 'Unknown extra case')
    need(all((page/file).is_file() for page in a.pages for file in
             ('proof.json','draft.dxf','native/sheet.dwg','native/sheet.pdf','native/readback.dxf')),
         'Only provide complete native drawing outputs')
    need(all(a.out.resolve()!=x.resolve() and not a.out.resolve().is_relative_to(x.parent.resolve())
             for x in a.pages),'Do not mix fault copies with original cases')
    a.out.mkdir(exist_ok=False,parents=True)
    tasks=[(page,kind) for page in a.pages for kind in a.kinds
           if not a.extra_case or kind in KINDS[:3] or page.parent.name.lower()==a.extra_case.lower()]
    with ThreadPoolExecutor(a.workers) as pool:
        results=list(pool.map(lambda t:produce(*t,a.out,a.dll),tasks))
    write(a.out/'results.json',results)
    if a.ink:
        write(a.out/'print-deltas.json',[print_delta(t[0],a.out/r['rel'])
                                         for t,r in zip(tasks,results,strict=True)])

if __name__=='__main__':main()
