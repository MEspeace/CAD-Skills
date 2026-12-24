"""Recompute assembly placements, geometry, print paths and hatch topology from the test specification."""
from sw_geometry159 import *
from sw_prepare159 import jobs
import subprocess,xml.etree.ElementTree as ET
from collections import Counter
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import copy,importlib.util
module=importlib.util.spec_from_file_location('ink156',ROOT/'sw/v156/verify.py')
prior=importlib.util.module_from_spec(module);module.loader.exec_module(prior)


def matrix(xyz,spin):
    a=spin*math.pi/2;c=math.cos(a);s=math.sin(a)
    return np.array([c,s,0,-s,c,0,0,0,1,*np.divide(xyz,1000),1,0,0,0])


def placements(plan,spec,actual,pitch):
    check(actual['profile']==spec['profile'] and actual['needs']==0,'STALE_ASSEMBLY')
    check(actual['unit']==('in' if spec['profile']=='US-M' else 'mm'),'WRONG_ASSEMBLY_UNITS')
    shift=pitch-90
    for key,val in dict(pitch=pitch,bore=40+shift/2,stem=22+shift/4,bush=39+shift/2).items():
        check(abs(actual[key]-val)<1.e-5,'UNLINKED_'+key)
    todo=[(key,matrix(xyz,spin)) for key,_,xyz,spin in plan]+[('Cartridge',matrix([0,0,0],1))]
    check(len(set(e['instance'] for e in actual['members']))==14,'OCCURRENCE_LIST')
    for a in actual['members']:
        check(a['fixedPlacement'] and a['cfg'] and a['rebuild']==0,'UNRESOLVED_OR_UNFIXED')
        check(bool(a['parent'])==(a['key'] in ('Stem','Bush')),'PARENT')
        if a['parent']:check(a['parent'].startswith('Cartridge-'),'SUBASSEMBLY')
        match=[i for i,(k,t) in enumerate(todo) if k==a['key'] and np.allclose(t,a['transform'],rtol=0,atol=1.e-8)]
        check(len(match)==1,'MISPLACED_'+a['key'])
        todo.pop(match[0])
    check(not todo,'MISSING_MEMBER')
    total=sum(measure(b) for _,b,_,_ in plan)
    check(abs(actual['volume']-total)<.002,'VOLUME')


def section159(row,spec):
    v=row['views']
    check(len(v)==3,'VIEW_COUNT')
    for i,item in enumerate(v):
        check(item['mode']==2 and abs(item['scale']-[1.5,1.,.82][i])<1e-7,'VIEW_SCALE')
        if i<2:check(np.allclose(item['transform'][:9],np.eye(3).ravel(),atol=1.e-7),'VIEW_DIRECTION')
        else:check(np.allclose(item['transform'][:9],[.70710678,-.40820406,.57738155,0,.81654081,.57728771,-.70710678,-.40820406,.57738155],atol=1e-6),'ISOMETRIC')
        check(len(item['depths'])==(1 if i==0 else 0),'BREAKOUT_MISSING')
        check(item['hatches']==(5 if i==0 else 0),'BREAKOUT_FACES')
    check(abs(v[0]['depths'][0]-spec['depth'])<1.e-6,'CUT_DEPTH')
    check((row['properties'][4]!=0)==(spec['projection']=='first'),'PROJECTION')
    check(row['properties'][0]==(2 if spec['profile']=='US-M' else 8),'SHEET')


def verify_hatches(doc,view,pitch,unit):
    origin=np.array(view['transform'][9:11])*1000
    s=view['scale'];delta=pitch-90
    expected=[[30.,20.+delta/4],[19.5+delta/4,12.25],[11.+delta/8]]
    fields=[]
    for item in doc.modelspace().query('HATCH'):
        check(item.pattern and item.pattern.lines and not item.dxf.solid_fill,'NO_HATCH_PATTERN')
        rings=[]
        for ring in item.paths:
            check(len(ring.edges)==1,'HATCH_SPLIT')
            a=ring.edges[0]
            check(type(a).__name__=='ArcEdge' and abs(abs(a.end_angle-a.start_angle)-360)<1.e-6,'HATCH_RING')
            check(np.linalg.norm(np.array(a.center)*unit-origin)<.002,'OFF_CENTER_HATCH')
            rings.append(a.radius*unit/s)
        fields.append(sorted(rings,reverse=True))
    check(len(fields)==3,'MISSING_HATCH')
    for item,goal in zip(sorted(fields,reverse=True),expected):
        check(len(item)==len(goal) and np.allclose(item,goal,atol=.001,rtol=0),'STALE_HATCH')


def annotations(doc,spec,pitch,unit,row,pdf=None):
    fmt=lambda x:('%.4f'%(x/25.4)) if unit>1 else ('%.2f'%x)
    texts=[' '.join(t.plain_text().split()) for t in doc.modelspace().query('MTEXT')]
    shift=pitch-90
    required=['PIN PITCH X '+fmt(pitch)+' / BLOCK BORE '+fmt(40+shift/2)+' / STEM OD '+fmt(22+shift/4),
              '01 LOCAL CUT 3:2 / DEPTH '+fmt(spec['depth']),
              spec['profile']+' / '+('in' if unit>1 else 'mm')+' / '+spec['projection'].upper()+' ANGLE',
              'SPINDLE CASSETTE / '+spec['name']]
    check(all(x in texts for x in required) and any(spec['hash'][:10] in x for x in texts),'STALE_TEXT')
    check(len(texts)==9,'TEXT_COUNT')
    check(all(e.dxf.char_height*unit>=2.49 for e in doc.modelspace().query('MTEXT')),'TEXT_HEIGHT')
    if pdf is None:return []
    # SW exports plain MTEXT with zero wrap width. Read the actual plotted words.
    svg=subprocess.run(['pdftotext','-bbox',pdf,'-'],capture_output=True,check=True,timeout=40)
    page=ET.fromstring(svg.stdout).find('.//{*}page')
    factor=25.4/72.
    width,height=[float(page.attrib[key])*factor for key in ['width','height']]
    boxes=[];printed=[]
    for word in page.findall('{*}word'):
        x,y,w,h=[float(word.attrib[key])*factor for key in ['xMin','yMin','xMax','yMax']]
        printed.append(word.text.strip())
        check(min(x,y,width-w,height-h)>3,'CLIPPED_NOTE')
        b=sh.box(x,height-h,w,height-y)
        check(all(b.intersection(a).area<.01 for a in boxes),'TEXT_COLLISION')
        boxes.append(b)
    check(Counter(printed)==Counter(' '.join(texts).split()),'PRINTED_TEXT')
    return boxes


def compare_views(expected,rows):
    for i,(ref,found) in enumerate(zip(expected,rows,strict=True)):
        # The native ISO export is a faceted polyline. The tighter limit remains
        # in effect for both orthographic views and all analytical hatch circles.
        limit=.05 if i==2 else .01
        for name,a,b in [('MISSING',ref[0],found[0]),('EXTRA',found[0],ref[0])]:
            miss=gaps(a,b,tol=limit)
            check(not miss[1],name+'_'+str(i)+' '+str(miss))
        check(not found[1],'HIDDEN_STROKE')
        seen=set()
        for edge in found[0]:
            key=sh.normalize(sh.set_precision(edge,.0001)).wkb
            check(key not in seen,'OVERPRINT_'+str(i))
            seen.add(key)


def mutations(spec,pitch,assembly,plan,row,doc,paths,expected,unit):
    output=[]
    def reject(fn,label):
        try:fn()
        except ValueError as ex:
            check(str(ex).startswith(label),'UNRELATED_CONTROL '+str(ex));output.append(label);return
        raise ValueError('MISSED '+label)
    drift=copy.deepcopy(assembly)
    next(m for m in drift['members'] if m['key']=='Pin')['transform'][9]+=.003
    reject(lambda:placements(plan,spec,drift,pitch),'MISPLACED_Pin')
    stale=copy.deepcopy(assembly);stale['bore']+=1
    reject(lambda:placements(plan,spec,stale,pitch),'UNLINKED_bore')
    for key,value,reason in [('depths',[],'BREAKOUT_MISSING'),('depths',[9.],'CUT_DEPTH'),('hatches',4,'BREAKOUT_FACES')]:
        q=copy.deepcopy(row);q['views'][0][key]=value
        reject(lambda:section159(q,spec),reason)
    reject(lambda:verify_hatches(doc,row['views'][0],pitch+4,unit),'STALE_HATCH')
    reject(lambda:annotations(doc,spec,pitch+4,unit,row),'STALE_TEXT')
    center=np.array(row['views'][0]['transform'][9:11])*1000
    central=[l for l in paths[0][0] if np.linalg.norm(np.array(l.centroid.coords[0])-center)<.1]
    check(len(central)>=5,'CONTROL_RING')
    edge=max(central,key=lambda item:item.length)
    paths[0][0].remove(edge)
    reject(lambda:compare_views(expected,paths),'MISSING_0')
    paths[0][0].extend([edge,edge])
    reject(lambda:compare_views(expected,paths),'OVERPRINT_0')
    paths[0][0].pop()
    paths[0][0].append(sh.LineString([center-4,center+4]))
    reject(lambda:compare_views(expected,paths),'EXTRA_0')
    paths[0][0].pop()
    return output


def audit(path,spec,pitch,cold=False,controls=False):
    row=read(path/'views.json');asm=read(path/'assembly.json')
    doc=ezdxf.readfile(path/'sheet.dxf')
    check(all(not e.dxf.invisible and not doc.layers.get(e.dxf.layer).is_off() and not doc.layers.get(e.dxf.layer).is_frozen() and doc.layers.get(e.dxf.layer).dxf.plot for e in doc.modelspace()),'OFF_LAYER')
    us=spec['profile']=='US-M';unit=25.4 if us else 1.
    check(doc.units==(1 if us else 4),'UNITS')
    section159(row,spec)
    plan=reference(spec,pitch)
    placements(plan,spec,asm,pitch)
    verify_hatches(doc,row['views'][0],pitch,unit)
    labels=annotations(doc,spec,pitch,unit,row,path/'sheet.pdf')
    paths=decompose(doc,row['views'])
    expected=shape_views(plan,spec,row['views'])
    compare_views(expected,paths)
    check(all(b.distance(e)>.2 for b in labels for pair in paths for e in pair[0]),'TEXT_ON_CONTOUR')
    hits=prior.ink(path/'sheet.pdf',row['properties'],paths)
    result=dict(pitch=pitch,diameter=asm['stem'],volume=asm['volume'],hatches=3,cutDepth=spec['depth'],
                printed=hits,edges=[len(p[0]) for p in paths],approved=False)
    if cold:
        actual=read_step(path/'assembly.step')
        result['max_delta_mm3']=verify_solids(plan,actual)[1]
    if controls:result['controls']=mutations(spec,pitch,asm,plan,row,doc,paths,expected,unit)
    return result


if __name__=='__main__':
    for spec in jobs():
        root=Path(sys.argv[1])/spec['name']
        for n,pitch in enumerate(spec['design']['x_pitch_mm']):
            folder=root/('R%02d'%n)
            if not (folder/'sheet.pdf').is_file():continue
            try:print(spec['name'],n,audit(folder,spec,pitch,(folder/'assembly.step').exists(),False),flush=True)
            except Exception as exc:print(spec['name'],n,'HOLD',repr(exc)[:230],flush=True);break
