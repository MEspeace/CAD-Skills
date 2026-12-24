"""A3 technical schedule for the supported bored-plate study. Uses native AutoCAD tables, dimensions and frames."""
from pathlib import Path
import sys,math,json,subprocess
from decimal import Decimal as D
import numpy as np
import shapely as sh
from shapely.ops import polygonize
from requirements161 import load,compile_file,hash_file,need
from requirements161geom import ledger,one
from native14 import backend
from draft154 import save
from draft_sheet import Page
from mc_intersection import section
from detail151 import table
from layout14 import encode


def number(q):
    s=format(D(str(q)),'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s

def band(pair):
    return ' TO '.join(number(v) for v in pair)

def compose(data):
    rules=data['clauses']
    f=rules['fit'];q=rules['parallel'];s=rules['surface'];e=rules['chamfer']
    t=rules['thread'];c=rules['chain'];m=rules['material'];op=rules['process']
    def r(field,mark,value):
        return [rules[field]['id'],mark,value]
    d=number
    return [
        r('fit','F1 BORE',band(f['bore_limits'])),
        r('fit','P1 PIN',band(f['pin_limits'])),
        r('fit','FIT TYPE',data['fit']),
        r('fit','GAP F1-P1',band(data['gap'])),
        r('parallel','FACE B','PARALLEL '+d(q['value'])+' TO '+q['datum']),
        r('surface','BORE F1',s['parameter']+' '+d(s['value'])+' UM MAX / FINAL'),
        r('chamfer','ENTRY E1',d(e['leg'])+' X '+d(e['angle_deg'])+' DEG / ONE EDGE'),
        r('thread','T1 PAIR','2X M'+d(t['major'])+' X '+d(t['pitch'])+' - '+t['class']+' '+t['hand']),
        r('thread','PILOT','D'+d(t['pilot'])+' / '+('THRU ' if t['through'] else 'BLIND ')+d(t['drill_depth'])),
        r('thread','THREAD','FULL '+d(t['effective'])+' / RUNOUT '+d(t['runout'])),
        *[r('chain',term['field'],band(term['limits'])) for term in c['terms']],
        r('chain','RIGHT REF',band(data['right'])),
        r('material','MATERIAL',m['grade']),
        r('process','FINAL',op['instruction'])]


def datum(p,x,y):
    p.line(x-2.3,y,x+2.3,y);p.line(x-2.3,y,x,y-3.8);p.line(x+2.3,y,x,y-3.8)
    p.line(x,y-3.8,x,y-14);p.box(x-4.5,y-23,x+4.5,y-14)
    p.text(x-1.4,y-20,'A',3.5)


def arrow(p,x,y,a,b):
    p.line(x,y,a,b,'fine')
    direction=np.array([a-x,b-y]);d=direction/np.linalg.norm(direction)
    for side in [-1,1]:p.line(x,y,x+d[0]*3+d[1]*.8*side,y+d[1]*3-d[0]*.8*side,'fine')


def dimension(p,q,a,b,base,axis,label,diameter=False):
    points=(np.array([a,b])+q['origin'])
    origin=np.array(base)+q['origin']
    p.add('linear',p=points[0].tolist(),q=points[1].tolist(),base=origin.tolist(),angle=axis*90,diameter_symbol=diameter)
    p.expected_dims.append(dict(axis=axis,mm=abs(a[axis]-b[axis]),view=q['layer'],role=label,
                                diameter=diameter,points=points,base=origin))


def fcf(key,g):
    x=D(str(g['value']))/(D('25.4') if key=='US-M' else D(1))
    need(x==x.quantize(D('.0001')),'FRAME_DISPLAY_PRECISION')
    t,_=encode(dict(kind='parallelism',value_mm=float(x),target='B',basis='declared',
                    datums=['A']),{'A'})
    return t.replace('.',',') if key=='DE-M' else t


def drawing(root,key,destination,approved):
    src=Path(root)
    meta=load(src/'release.json')
    body=one(src/'plate.step')
    desc=ledger(src/'plate.step',src/'pin.step',meta)
    d=compile_file(src/'card.json',desc,approved)
    m=d['geometry'];c=d['clauses']
    L,W,T=[m[k] for k in ('length','width','thickness')]
    need(115<=L<=145 and 65<=W<=79 and 17<=T<=25,'SPECIAL_LAYOUT_REQUIRED')
    name=d['part']+'   /   '+d['drawing']+'   /   '+d['rev']
    p=Page(key,name,1.,dict(sha256=meta['models']['plate']),'INTERFACE REVIEW',1)
    for row in p.entities:
        if row.get('value','').startswith('REV   '):row['value']='REV   1.6.1'
    p.notes=['REV   1.6.1' if t.startswith('REV   ') else t for t in p.notes]
    p.line(229,36,229,269,'outline')
    p.text(31,259,'01   PLAN   /   PILOT MODEL',3.3)
    p.text(235,259,'TRIAL ONLY' if d['synthetic'] else 'REVIEW',3.5)
    p.text(293,259,d['authority']+'   /   '+d['rev'],3.5)
    p.text(366,259,d['authority_sha256'][:10].upper(),3.1)
    p.text(31,45,'02   REMOVED SECTION A-A   /   MATERIAL ONLY',3.1)
    # The pilot model shows drill cylinders, not a manufactured thread profile.
    def circle(x,y,r):
        pts=np.linspace(0,math.tau,385)
        return np.column_stack([x+r*np.cos(pts),y+r*np.sin(pts)])
    center=L/2;cy=W/2;rad=m['bore']/2
    outline=np.array([[0.,0.],[L,0.],[L,W],[0.,W],[0.,0.]])
    top=[outline,circle(center,cy,rad),circle(center,cy,rad+m['chamfer'])]
    a,b=m['pilots']
    for h in (a,b):top.append(circle(h['x'],cy,h['diameter']/2))
    q=p.locate(dict(name='PLAN',paths=top,proof={}),[122,199])
    ox,oy=q['origin']
    p.dimension(q,0,10);p.dimension(q,1,-14)
    dimension(p,q,[0,0],[a['x'],cy],[a['x']/2,-10],0,'LEFT')
    dimension(p,q,[a['x'],cy],[b['x'],cy],[center,-10],0,'PITCH')
    for h in (a,b):
        x=ox+h['x'];r=h['diameter']/2
        p.line(x,199-r-2,x,199+r+2,'center')
        p.line(x-r-2,199,x+r+2,199,'center')
    p.line(122,199-rad-4,122,199+rad+4,'center')
    p.line(122-rad-4,199,122+rad+4,199,'center')
    for x,side in [(ox,-1),(ox+L,1)]:
        j=x+side*7;p.line(x,199,j,199,'outline');arrow(p,j,202,j,192);p.text(j-1.3,205,'A',3.5)
    x=ox+a['x'];r=a['diameter']/2
    arrow(p,x+r*.6,199+r*.8,x+15,219)
    p.line(x+15,219,x+20,219,'fine');p.text(x+21,217.8,'T1',3.1)
    outer=rad+m['chamfer']
    arrow(p,122+outer*.8,199+outer*.6,158,226)
    p.line(158,226,164,226,'fine');p.text(165,225,'E1',3.1)
    raw=section(body,[0,1,0],cy,[1,0,0],[0,0,1],sag=.0001)
    lines=[np.round(t,6) for t in raw]
    rings=[]
    for poly in polygonize([sh.LineString(row) for row in lines]):
        rings.append(dict(outer=np.array(poly.exterior.coords),holes=[]))
    need(len(rings)==(4 if a['through'] else 2),'SECTION_MATERIAL')
    sec=p.locate(dict(name='A-A',paths=lines,rings=rings,proof={}),[122,95])
    ox,oy=sec['origin'];p.dimension(sec,1,-13)
    dimension(p,sec,[center-rad,0],[center+rad,0],[center,-13],0,'BORE',True)
    p.line(122,oy-3,122,oy+T+3,'center')
    datum(p,ox+26,oy)
    # The symbol points to the top face, not the cylindrical feature.
    gdt=fcf(key,c['parallel'])
    p.native['frames']=[dict(at=(np.array([176.,130.])/p.factor).tolist(),right=False,text=gdt)]
    arrow(p,154,oy+T,163,130);p.line(163,130,176,130,'fine');p.text(151,115,'B',3.1)
    arrow(p,122-rad,95,95,120);p.line(95,120,84,120,'fine');p.text(76,119,'F1',3.2)
    p.text(236,56,'NEGATIVE GAP = INTERFERENCE   /   RIGHT IS DERIVED',2.8)
    p.text(236,44,'PILOT CYLINDERS ONLY   /   VERIFY FINAL THREAD',2.8)
    rows=compose(d)
    if key=='DE-M':
        import re
        rows=[[re.sub(r'(?<=\d)\.(?=\d)',',',v) for v in row] for row in rows]
    table(p,'LIMITS IN mm    /    TEXTURE IN um',
          ['REF','FEATURE','DESIGN REQUIREMENT'],rows,[20,40,113],left=235,top=249)
    result=p.build(destination)
    # Native FCF creation reads the named style, not the per-DIMENSION overrides.
    # Leave ordinary dimension blocks undisturbed and size the active frame style.
    if key!='CN-M':
        import ezdxf
        path=Path(destination)/'draft.dxf'
        doc=ezdxf.readfile(path)
        style=doc.dimstyles.get('EZDXF')
        style.dxf.dimtxt=3.5/p.factor
        doc.saveas(path)
    save(Path(destination)/'proof.json',result)
    save(Path(destination)/'linked.json',d)
    return result


def issue(src,key,dst,dll,approved):
    from requirements161check import audit
    folder=Path(dst)
    need(not folder.exists(),'OUTPUT_EXISTS')
    try:
        proof=drawing(src,key,folder,approved);dest=folder/'native'
        backend(folder/'draft.dxf',dest,proof['native'],dll)
        subprocess.run(['pdftoppm','-png','-singlefile','-scale-to','2480',dest/'sheet.pdf',dest/'sheet'],check=True,capture_output=True)
        report=audit(src,folder,key,approved)
        save(folder/'audit.json',report)
        return report
    except Exception as exc:
        # Keep the failed evidence alongside any partial native files.
        folder.mkdir(parents=True,exist_ok=True)
        save(folder/'hold.json',dict(status='HOLD',reason=str(exc)[:300],approved=False))
        raise

if __name__=='__main__':
    src,key,dst,dll,digest=sys.argv[1:6]
    print(json.dumps(issue(src,key,dst,dll,digest),indent=1))
