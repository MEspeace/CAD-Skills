"""Local sheet and asset proofs, independent of model-to-view checks.
Checks plotted ink for samples along native visible strokes. No good/evil labels inside a review workspace."""
from pathlib import Path
import subprocess,tempfile,sys,json,itertools
from collections import Counter
import ezdxf,numpy as np
from PIL import Image
from audit156 import poly
from native14 import digest,read
import shapely as sh

def points(xy,pitch=.45):
    dx=np.diff(xy,axis=0)
    lens=np.linalg.norm(dx,axis=1)
    edge=np.r_[0,np.cumsum(lens)]
    ts=np.linspace(0,edge[-1],int(np.ceil(edge[-1]/pitch))+1)
    return np.column_stack([np.interp(ts,edge,a) for a in xy.T])
def proof(folder):
    n=folder/'native';job=read(folder/'contract.json')
    s=job['scale'];f=job['mm_per_unit'];K=s/f
    assert all(v==digest(n/k) for k,v in read(folder/'ready.json')['hashes'].items())
    doc=ezdxf.readfile(n/'readback.dxf');raw=read(n/'measured.json');m=doc.modelspace()
    census={e['id']:e for e in raw if e['kind']=='CENSUS'}
    assert len(census)==len(m)==sum(e['kind']=='CENSUS' for e in raw)
    assert {e.dxf.handle for e in m}==set(census)
    bylayer={k:v for v in job['views'] for k in (v['layer'],v['hidden_layer']) if k}
    box=[];clipped=[];lines=[];visible=[];tiny=[]
    w,h=job['paper']
    witness=[];by_dim={m['handle']:m for m in job['dimensions']}
    for rec in raw:
        if rec['kind']=='DIM':
            box.extend((rec['id'],sh.box(*(np.asarray(b)/K))) for b in rec['boxes'])
            model_dim=by_dim[rec['id']];a=model_dim['axis_deg']//90
            for bb in rec['boxes']:
                for anchor in [model_dim['p1_mm'],model_dim['p2_mm']]:
                    axis=anchor[a]/f
                    dist=max(bb[a]-axis,axis-bb[a+2])/K
                    witness.append(dict(handle=model_dim['handle'],value=rec['values'],signed_gap_mm=round(dist,4)))
        if rec['kind']=='TEXT':box.append((rec['id'],sh.box(*(np.asarray(rec['box'])/K))))
    for e in m:
        layer=e.dxf.layer
        if layer not in bylayer:continue
        pts=poly(e)/K
        l,b,r,t=bylayer[layer]['clip_mm']
        if np.min(pts-[l,b])<-.005 or np.max(pts-[r,t])>.005:clipped.append(e.dxf.handle)
        line=sh.LineString(pts);lines.append(line)
        if bylayer[layer]['hidden_layer']!=layer:
            if line.length<.15:tiny.append(e.dxf.handle)
            if e.dxf.handle not in clipped:visible.append(points(pts))
    overlaps=[(i,j) for (i,p),(j,q) in itertools.combinations(box,2) if p.intersection(q).area>.01]
    tree=sh.STRtree(lines)
    collisions=[(i,round(float(p.distance(lines[tree.nearest(p)])),3)) for i,p in box]
    close=[p for p in collisions if p[1]<.5]
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'page'
        subprocess.run(['pdftoppm','-singlefile','-scale-to','3600','-gray','-png',str(n/'sheet.pdf'),str(out)],capture_output=True,check=True)
        with Image.open(out.with_suffix('.png')) as im:img=np.asarray(im.convert('L'))
    samples=np.vstack(visible);H,W=img.shape
    cols=np.floor(samples[:,0]*W/w).astype(int);rows=np.floor((h-samples[:,1])*H/h).astype(int)
    assert np.all(cols>3) and np.all(cols<W-3) and np.all(rows>3) and np.all(rows<H-3)
    ink=np.zeros(len(samples),bool)
    for i,j in itertools.product(range(-2,3),repeat=2):ink|=img[rows+i,cols+j]<205
    misses=samples[~ink]
    return dict(witness=witness,min_witness_gap=min(a['signed_gap_mm'] for a in witness),native=len(m),solids=job['count'],views=len(job['views']),labels=len(box),dimensions=len(job['dimensions']),
        strokes=len(lines),outside=clipped,intersections=overlaps,min_gap=min(z[1] for z in collisions),label_near=close,
        tiny_strokes=len(tiny),visible_samples=len(samples),unprinted=len(misses),misses_mm=misses[:5].round(4).tolist(),
        review_only=True,approved=False)
def summarize(h):
    out=h/'proof-final';out.mkdir(exist_ok=True);rows=[]
    for p in sorted((h/'truth').glob('*.json')):
        source=read(p);k=source['k'];label=source['label'];root=h/'cases'/label;loc=out/p.name
        if not loc.exists():
            q=proof(root);loc.write_text(json.dumps(q,indent=1),'utf8')
        q=read(loc);base=h/'samples'/(k.removesuffix('R')+'.json');ref=read(base)
        assert digest(root/'model.step')==ref['sha256']
        rows.append(dict(**source,source=ref,profile=read(root/'contract.json')['profile'],proof=q))
        print(k,label,source['phase'],'n',q['native'],'ink',q['unprinted'],'clip',len(q['outside']),'gap',q['min_gap'],'intersections',len(q['intersections']),flush=True)
    (h/'proofs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),'utf8')
if __name__=='__main__':summarize(Path(sys.argv[1]))
