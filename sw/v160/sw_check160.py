"""Cold verification from raw STEP roots. Dimensions and tolerances use paper mm."""
from pathlib import Path
import sys,itertools,math,hashlib,json,subprocess,io,copy,collections,xml.etree.ElementTree as ET
import numpy as np
import shapely as sh
import ezdxf
from PIL import Image,ImageFilter
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'sw/v159'))
from sw_geometry159 import project,compare,gaps,compound,minus,cylinder,read,sha,measure,match,bounds,interference,decompose,check
from sw_plan160 import source,normalize,canon,plan,describe,section_plan
from sw_verify159 import prior


def profile(raw,job):
    check(sha(raw)==job['hash'],'SOURCE_CHANGED')
    solids,frame=normalize(source(raw))
    check(len(solids)==job['count'] and np.allclose(frame,job['basis']),'FRAME_CHANGED')
    rows=list(map(describe,solids));base,pairs=plan(rows)
    check(base==job['base'],'ANCHOR_CHANGED')
    expect=[(p['parent'],p['child'],p['gap']) for p in pairs]
    check(expect==[(p['parent'],p['child'],p['gap']) for p in job['pairs']],'PAIR_CHANGED')
    check(not interference(solids),'INTERFERENCE')
    return solids


def relations(rows,spec):
    names={i:'Member%02d-1'%i for i in range(spec['count'])}
    check(len(rows)==len(names) and {q['member'] for q in rows}==set(names.values()),'MISSING_COMPONENT')
    check([r['member'] for r in rows if r['fixedPlacement']]==[names[spec['base']]],'FIXED_DEPENDENT')
    compare=collections.Counter()
    for p in spec['pairs']:
        owners=tuple(sorted((names[p['parent']],names[p['child']])))
        compare[1,owners]+=2;compare[5 if p['gap']>1.e-5 else 0,owners]+=2
    got=collections.Counter()
    for row in rows:
        check(row['status']==3,'CONSTRAINT_STATE')
        check(np.allclose(row['transform'],[1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0],atol=1.e-7,rtol=0),'TRANSFORM')
        for r in row['relations']:
            check(row['member'] in r['owners'],'MATE_TARGET')
            got[r['type'],tuple(sorted(r['owners']))]+=1
    check(got==compare,'MATE_SET')


def solids_ok(raw,cold):
    check(len(raw)==len(cold),'SOLD_COUNT')
    left=list(cold);errors=[]
    for b in raw:
        selected=[i for i,g in enumerate(left) if np.max(abs(bounds(b)-bounds(g)))<.001]
        check(len(selected)==1,'SOLID_LOCATION')
        errors.extend(match(b,left.pop(selected[0])))
    check(not interference(cold),'INTERFERENCE')
    return max(errors)


def hatch_rows(doc,view,unit):
    result=[]
    for item in doc.modelspace().query('HATCH'):
        check(item.pattern and len(item.pattern.lines)==1 and not item.dxf.solid_fill,'NO_HATCH_PATTERN')
        origin=np.array(view['transform'][9:11])*1000
        radii=[]
        for ring in item.paths:
            check(len(ring.edges)==1,'HATCH_SPLIT')
            a=ring.edges[0]
            check(type(a).__name__=='ArcEdge' and abs(abs(a.end_angle-a.start_angle)-360)<1.e-6,'HATCH_CIRCLE')
            check(np.linalg.norm(np.array(a.center)*unit-origin)<.002,'HATCH_MISPLACED')
            radii.append(a.radius*unit/view['scale'])
        check(len(radii)==2,'RING_COUNT')
        line=item.pattern.lines[0]
        theta=math.radians(line.angle)
        spacing=abs(np.dot(np.array(line.offset)*unit,[-math.sin(theta),math.cos(theta)]))
        result.append(dict(inner=min(radii),outer=max(radii),angle=line.angle%180,rotation=item.dxf.pattern_angle,spacing_mm=spacing))
    return sorted(result,key=lambda h:h['inner'])


def validate_pattern(hatches,expected):
    check(len(hatches)==len(expected),'MISSING_HATCH')
    for got,plan in zip(hatches,expected):
        check(abs(got['inner']-plan['inner'])<.0001 and abs(got['outer']-plan['outer'])<.0001,'MATERIAL_BOUNDARY')
        check(abs(got['angle']-plan['angle'])<.001,'HATCH_ANGLE')
        check(.7<got['spacing_mm']<10,'HATCH_SPACING')
    check(all(abs(a['angle']-b['angle'])>15 for a,b in zip(hatches,hatches[1:])),'ADJACENT_HATCHES')


def printed_angles(pdf,view,rings):
    # Estimate line direction from a structure tensor. Exclude each outline and
    # measure pixels from the actual plot, independently of the DXF style.
    raw=subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',pdf],capture_output=True,check=True,timeout=60)
    with Image.open(io.BytesIO(raw.stdout)) as im:
        data=np.asarray(im.filter(ImageFilter.GaussianBlur(1.25)))[::-1,:]
    x,y=np.rint(np.array(view['transform'][9:11])*10000).astype(int);scale=view['scale']*10
    delta=math.ceil(scale*rings[-1]['outer'])+1
    sub=data[y-delta:y+delta,x-delta:x+delta].astype('float32')
    gy,gx=np.gradient(sub)
    a,b=np.ogrid[:sub.shape[0],:sub.shape[1]]
    r=np.hypot(a-delta,b-delta)
    angles=[]
    for rec in rings:
        mask=(r>rec['inner']*scale+14)&(r<rec['outer']*scale-14)
        x,y=gx[mask],gy[mask]
        check(np.sum(x*x+y*y)>1e5,'BLANK_REGION')
        angle=(.5*math.degrees(math.atan2(2*float(np.sum(x*y)),float(np.sum(x*x-y*y))))+90)%180
        check(abs(angle-rec['angle'])<2.5,'PLOT_HATCH_ANGLE')
        angles.append(round(angle,2))
    return angles


def curves(raw,job,v,doc):
    top=max(bounds(b)[1,2] for b in raw)
    tool=cylinder(0,0,top-job['depth'],2*job['window'],job['depth']+1)
    cut=compound([minus(b,tool) for b in raw]);uncut=compound(raw)
    expected=[project(b,k) for b,k in zip([cut,uncut,uncut],v,strict=True)]
    # Explicitly remove only the already-validated section patterns from the
    # in-memory contour comparison. SW exports them on the geometry layer.
    for hatch in list(doc.modelspace().query('HATCH')):doc.modelspace().unlink_entity(hatch)
    observed=decompose(doc,v)
    return expected,observed


def compare_paths(expected,actual):
    for i,(ref,obs) in enumerate(zip(expected,actual,strict=True)):
        threshold=.05 if i==2 else .01
        for key,a,b in [('MISSING',ref[0],obs[0]),('EXTRA',obs[0],ref[0])]:
            loss=gaps(a,b,tol=threshold)
            check(not loss[1],key+'_'+str(i)+' '+str(loss))
        check(not obs[1],'UNEXPECTED_HIDDEN')


def verify_profile(folder,spec,p,export=True,exchange_file=None):
    raw=profile(p,spec)
    check(section_plan(list(map(describe,raw)))['rings']==spec['rings'],'CHANGED_SECTION')
    rows=read(folder/'assembly.json');relations(rows,spec)
    v=read(folder/'views.json');views=v['views'];us=spec['profile']=='US-M';factor=25.4 if us else 1.
    check(len(views)==3 and [a['scale'] for a in views]==[18,10,8],'SCALE')
    check(abs(views[0]['depth']-spec['depth'])<1.e-5 and not any(r['depth'] for r in views[1:]),'BREAKOUT')
    check((v['properties'][4]!=0)==(spec['projection']=='first') and v['properties'][0]==(2 if us else 8),'EDITION')
    d=ezdxf.readfile(exchange_file or folder/'sheet.dxf')
    check(d.units==(1 if us else 4),'UNITS')
    check(all(not e.dxf.invisible and not d.layers.get(e.dxf.layer).is_off() and not d.layers.get(e.dxf.layer).is_frozen() and d.layers.get(e.dxf.layer).dxf.plot for e in d.modelspace()),'HIDDEN_LAYER')
    records=hatch_rows(d,views[0],factor);validate_pattern(records,spec['rings'])
    angles=printed_angles(folder/'sheet.pdf',views[0],spec['rings'])
    ref,actual=curves(raw,spec,views,d);compare_paths(ref,actual)
    hits=prior.ink(folder/'sheet.pdf',v['properties'],actual)
    independent_hits=prior.ink(folder/'sheet.pdf',v['properties'],ref)
    solids=solids_ok(raw,source(folder/'assembly.step')) if export else None
    return dict(id=spec['name'],profile=spec['profile'],members=len(rows),mates=len(spec['pairs'])*2,sections=records,angles_pdf=angles,edges=[len(o[0]) for o in actual],printed=hits,source_samples=independent_hits,body_delta=solids)


if __name__=='__main__':
    p=Path(sys.argv[1])
    for job in read(p/'formal/jobs.json'):
        folder=p/sys.argv[2]/'run'/job['name']
        if not (folder/'assembly.json').exists():continue
        try:print(job['name'],str(verify_profile(folder,job,p/'candidates/FC467.step',sys.argv[2]=='cold'))[:501],flush=True)
        except Exception as e:print(job['name'],repr(e)[:182],flush=True)
