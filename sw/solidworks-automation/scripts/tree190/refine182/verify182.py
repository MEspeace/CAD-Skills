"""Check candidate trees, placement and unilateral edits against source materials, not a saved recipe alone."""
from pathlib import Path
from collections import Counter
import sys,json,re,math
import numpy as np
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from plan190 import read,sha,load,check,TopoDS,each,TopAbs_FACE,TopAbs_WIRE,bounds,wire,measure,cyl,BRepAlgoAPI_Common
from verify190 import single,compare,local,translate
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

def same(old,new):
    q=compare(old,new);check(q['match'],'solid mismatch '+str(q['metrics'].get('reasons',[])))
    return q['metrics']['checks']
def constrain(o):
    drivers={}
    for row in o['rows']:
        check(row['status']==3 and not row['error'] and not row['warn'],'sketch not fully constrained')
        check(not {17,70,71,72,74}.intersection(row['relations']),'fixed sketch relation')
        own=row['drivers'];check(own and not (drivers.keys()&own.keys()),'missing or duplicated driver')
        for name,value in own.items():
            check(math.isfinite(value) and name.split('@')[1]==row['sketch'],'misplaced driver')
        drivers.update(own)
    check(o['rows'] and drivers,'empty tree')
    return drivers
def geometry(s):
    faces=[TopoDS.Face(f) for f in each(s,TopAbs_FACE) if np.allclose(bounds(f)[:,2],0,atol=1.e-6)]
    check(len(faces)==1,'support face')
    out={}
    for w in each(faces[0],TopAbs_WIRE):
        loop=wire(TopoDS.Wire(w),faces[0],np.eye(4)[:3])
        for t in loop:
            ext=signature(t)
            check(ext not in out,'ambiguous edge')
            out[ext]=t
    return out

def signature(item):
    point=lambda a:tuple(round(float(v),5) for v in a)
    if item['kind']=='circle':return ('circle',point(item['center']))
    return (item['kind'],*sorted([point(item['start']),point(item['end'])]))
def arc_delta(src,actual,profile):
    base=geometry(src);edited=geometry(actual)
    planned=[signature(next(c for c in loop if c['kind']=='arc')) for loop in [profile['outline']]+profile['openings']]
    check(base.keys()==edited.keys(),'projected endpoints changed')
    rows=[]
    for key,s in base.items():
        if s['kind']=='line':continue
        t=edited[key];dr=(t['diameter']-s['diameter'])/2
        if key in planned:
            check(abs(dr-.1)<1.e-6,'radius mismatch')
            check(np.dot(np.subtract(s['mid'],s['start']),np.subtract(t['mid'],t['start']))>0 and t['sweep']<math.pi,'arc branch')
            rows.append(dict(start=s['start'],end=s['end'],old_radius=s['diameter']/2,new_radius=t['diameter']/2))
        else:
            check(abs(dr)<1.e-6 and np.allclose(s['center'],t['center'],atol=1.e-6,rtol=0),'unauthorized arc change')
    check(len(rows)==len(planned),'missing edited arc')
    wrong=compare(src,actual)
    check(not wrong['match'] and not wrong['metrics']['checks']['residual_mm3']['ok'],'unchanged geometry')
    return dict(changed=rows,edge_inventory=len(base),unchanged=len(base)-len(planned),volume_delta_mm3=measure(actual)-measure(src),
        nominal_rejected=True,difference_mm3=wrong['metrics']['checks']['residual_mm3']['value'])

def validate_panels(source,plan,final,probe):
    check(sha(source)==plan['source'],'source mismatch')
    p,=plan['parts'];key=p['id'];s=local(single(source),p)
    q=single(final/(key+'.step'))
    trial=single(probe/(key+'.step'))
    nominal=constrain(read(final/(key+'-constraints.json')))
    after=constrain(read(probe/(key+'-constraints.json')))
    check(nominal.keys()==after.keys(),'driver count drift')
    changes=[]
    for name,mm in nominal.items():
        diff=(after[name]-mm)*1000
        if abs(diff)>1.e-6:
            check(name.startswith('CornerR01@') and abs(diff-.1)<1.e-6,'other driver changed')
            changes.append(name)
    check(len(changes)==1+len(p['profile']['openings']),'failed to change one radius per sketch')
    return dict(nominal=same(s,q),edited=arc_delta(q,trial,p['profile']),edited_drivers=changes,sketch_drivers=len(nominal),status='REVIEW',approved=False)

def assembly_pose(rows,plan,step=0.0):
    members={p['id']:p for p in plan['parts']}
    check(len(rows)==len(members) and {x['id'] for x in rows}==members.keys(),'assembly occurrences')
    base,=[p for p in plan['parts'] if p['kind']=='plate']
    sleeves=[p for p in plan['parts'] if p['kind']=='sleeve']
    pins=[p for p in plan['parts'] if p['kind']=='pin']
    check(len(pins)==len(sleeves) and len(pins)>0,'unpaired stack')
    expected=Counter()
    def edge(t,a,b):return t,*sorted([a['id'],b['id']])
    for bush in sleeves:
        pin,=[q for q in pins if q['anchor']==bush['anchor']]
        expected.update({edge(0,bush,base):2,edge(0,bush,pin):2,edge(1,base,pin):2,edge(1,pin,bush):2})
    pairs=Counter()
    for item in rows:
        member=members[item['id']];plate=member==base
        check(item['fixedPlacement']==plate and item['constrained']==(3 if plate else 2),'unexpected fixation or angular lock')
        pose=item['transform']
        check(len(pose)==16 and abs(pose[8]-1)<1.e-7 and abs(pose[12]-1)<1.e-7,'flipped rotation or scale')
        target=member['offset'][:]
        if member.get('anchor')==sleeves[0]['anchor']:target[2]+=step
        check(np.allclose(np.array(pose[9:12])*1000,target,rtol=0,atol=1.e-5),'wrong station '+item['id'])
        for p in item['pairs']:
            check(item['id'] in p['owners'] and len(p['owners'])==2,'invalid owner')
            pairs[(p['kind'],*sorted(p['owners']))]+=1
    check(pairs==expected,'mate identity')
    return dict(occurrences=len(rows),fixed=1,free_spin=len(rows)-1,planes=len(sleeves)*2,axes=len(pins)*2)
def nominal_or_shifted(source,plan,folder,delta):
    bodies=load(source)[1];target=load(folder/(plan['id']+'.step'))[1]
    check(len(bodies)==len(target)==len(plan['parts']),'assembled solid count')
    sleeve=next(p for p in plan['parts'] if p['kind']=='sleeve')
    rows=[];used=set()
    for p in plan['parts']:
        i=p['body']-1;s=bodies[i]
        if delta and sleeve['anchor']==p.get('anchor'):
            if p['kind']=='pin':s=translate(s,[0,0,delta])
            else:
                x,y,z=p['offset'];h=p['height']
                cut=BRepAlgoAPI_Cut(cyl(x,y,z-h,p['d'],h+delta),cyl(x,y,z-h-1,p['other'],h+delta+2))
                check(cut.IsDone(),'edited support');s=cut.Shape()
        matches=[j for j,b in enumerate(target) if np.allclose(bounds(b),bounds(s),rtol=0,atol=.0001)]
        check(len(matches)==1 and matches[0] not in used,'ambiguous instance')
        used.add(matches[0]);report=same(s,target[matches[0]])
        rows.append(dict(part=p['id'],checks=report))
    return rows
def validate_assembly(source,plan,final,probe):
    check(sha(source)==plan['source'],'source identity')
    placement=assembly_pose(read(final/(plan['id']+'-mates.json'))['instances'],plan)
    changed=assembly_pose(read(probe/(plan['id']+'-mates.json'))['instances'],plan,1)
    drivers=0
    for part in plan['parts']:
        drivers+=len(constrain(read(final/(part['id']+'-constraints.json'))))
    return dict(nominal=nominal_or_shifted(source,plan,final,0),edited=nominal_or_shifted(source,plan,probe,1),placement=placement,
        edited_placement=changed,sketch_drivers=drivers,status='REVIEW',approved=False)
def swap_test(source,plan,probe):
    wrong=read(probe/'Pair-fault.json')
    check(len(wrong['rows'])==len(plan['parts']),'wrong negative fixture')
    mismatch=[]
    for member in plan['parts']:
        row,=[x for x in wrong['rows'] if x['id']==member['id']]
        if not np.allclose(np.array(row['transform'][9:12])*1000,member['offset'],rtol=0,atol=1.e-5):
            mismatch.append(member['id'])
    check(len(mismatch)==4,'station swap not detected')
    same_geometry=nominal_or_shifted(source,plan,probe,0)
    return dict(approved=False,status='HOLD',mismatch=mismatch,identical_unlabelled_bodies=len(same_geometry))
if __name__=='__main__':
    root,old=map(Path,sys.argv[1:3]);draw=old.parent/'draw/samples'
    def persist(folder,o):
        with (folder/'proof182.json').open('x',encoding='utf8') as f:json.dump(o,f,indent=1,allow_nan=False)
        print(folder.name,o['status'])
    for k in sys.argv[3:] or ['210','307','Pair','Anchor','swap']:
        if k in ('210','307'):
            p=read(old/('GVC210.json' if k=='210' else 'GVC307fine.json'))
            f=root/('GVC'+k);persist(f,validate_panels(draw/('GVC'+k+'.step'),p,f,root/('arc'+k)))
        else:
            source=old/'fixture/fixture.step' if k=='Anchor' else old.parents[1]/'1.8.0/legacy/CN-r2/output/assembly.step'
            if k=='swap':persist(root/'SwapPair',swap_test(source,read(old/'Pair.json'),root/'SwapPair'));continue
            f=root/(k+'Final');persist(f,validate_assembly(source,read(old/(k+'.json')),f,root/('stack'+k)))
