"""Independent point/ring evidence from the actual input, separate from draft paths."""
import numpy as np
from probe153 import gauge,outcome
from derive14 import load,g
from draft_sources import require
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
from collections import Counter

def state(test,point):
    test.Perform(gp_Pnt(*point),1.e-7)
    return test.State()

def circle_check(test,k,p,seg):
    radius=seg['diameter']/2;dist=min(.005,radius*.005)
    result=[]
    for fraction in (.5,.13,.87):
        h=seg['lo']+fraction*(seg['hi']-seg['lo'])
        count=0
        for a in np.arange(32)*np.pi/16+.019:
            vec=np.array([np.cos(a),np.sin(a)])
            if state(test,np.insert(p+(radius-dist)*vec,k,h))==TopAbs_OUT and state(test,np.insert(p+(radius+dist)*vec,k,h))==TopAbs_IN:count+=1
        result.append(dict(height_mm=h,hits=count))
        if count==32:break
    return dict(id=seg['id'],sections=result,full_at_sample=any(t['hits']==32 for t in result))

def axial(file,r):
    _,ss=load(file);part=ss[0]
    test=BRepClass3d_SolidClassifier(part)
    rows=[]
    for x,row in zip(r['gauges'],r['forms'],strict=True):
        if x['previous']!='CHECK':continue
        k='XYZ'.index(x['axis']);p=np.array(x['centre'])
        d=x['minimum_mm'];guard=min(.01,d*.005)
        repeat=gauge(part,k,p,d-2*guard,*x['sweep']['interval_mm'])
        rings=[circle_check(test,k,p,t) for t in row['segments'] if t['kind']=='cylinder']
        second=outcome(dict(sweep=repeat,zone_mm=x['zone_mm']))
        valid=second==x['passage'] and not x['unresolved_ray_mm']
        rows.append(dict(key=x['key'],sweep=repeat,guard_mm=guard,passage=second,stable=valid,
            full_at_sample=all(t['full_at_sample'] for t in rings),rings=rings))
    return dict(kind='probe',tests=rows)

def inscribed(test1,test2,box):
    # Nested deterministic points in component bounds. Require both material classifiers at
    # the same centre AND each of six offset points, not only a coincident boundary.
    b=np.asarray(box);base=b[0];span=b[1]-base
    for denom in [2,4,8,16]:
        vs=np.arange(1,denom,2)/denom
        for v in np.array(np.meshgrid(vs,vs,vs)).reshape(3,-1).T:
            p=base+span*v
            if not (state(test1,p)==TopAbs_IN and state(test2,p)==TopAbs_IN):continue
            for offset in (.01,.001,.0001,.00001):
                if all(state(test,p+unit*offset*sign)==TopAbs_IN for test in (test1,test2)
                    for unit in np.eye(3) for sign in (-1,1)):
                    return dict(point_mm=p,offset_mm=offset,inside_count=7)
    return None

def interior(file,r):
    _,ss=load(file);tests=[BRepClass3d_SolidClassifier(s) for s in ss];rows=[]
    for t in r['intrusions']:
        a,b=t['a'],t['b']
        evidence=[inscribed(tests[a-1],tests[b-1],c['box_mm']) for c in t['components']]
        rows.append(dict(a=a,b=b,verified=all(evidence),regions=evidence))
    return dict(kind='interior',tests=rows)

def secondary(file,r):
    if r['kind']=='part':return axial(file,r)
    if r['kind']=='assembly':return interior(file,r)
    return dict(kind='building',tests=[dict(tag=t['tag'],placement=t['stack']['placement'] if t['stack'] else 'plan only') for t in r['nodes']])
