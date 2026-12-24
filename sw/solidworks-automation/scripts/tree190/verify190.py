"""Compare native STEP exports to the frozen source. Match by geometry and placement, never string equality alone."""
from pathlib import Path
import sys, json, tempfile
import numpy as np
from plan190 import read,sha,check,load,canon,each,bounds,measure,TopAbs_FACE,TopoDS,brief161model
from solid190 import compare
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Vec

def single(file):
    solids=load(file)[1];check(len(solids)==1,'native body count')
    return solids[0]
def translate(s,pos):return canon(s,np.column_stack([np.eye(3),pos]))
def local(s,p):
    return canon(s,p['profile']['coordinates']) if p['kind']=='profile' else translate(s,-np.array(p['offset']))
def changed(s,p,amount):
    if p['kind']=='profile':
        faces=[TopoDS.Face(f) for f in each(s,TopAbs_FACE) if np.allclose(bounds(f)[:,2],0,atol=.000001)]
        check(len(faces)==1,'unique support')
        return BRepPrimAPI_MakePrism(faces[0],gp_Vec(0,0,p['stock_mm'][2]+amount)).Shape()
    # Source top face stays fixed. The stock extends below it, so entry depths stay unchanged.
    stock=p['stock_mm'][:];stock[2]+=amount
    with tempfile.TemporaryDirectory() as temp:
        replica=brief161model.model(dict(stock_mm=stock,features=p['operations']),Path(temp)/'changed.step')
    return translate(replica,[0,0,-stock[2]])
def evaluate(source,plan,w,include_assembly=True):
    check(plan['source']==sha(source),'stale source')
    bodies=load(source)[1];parts=plan['parts'];records=[]
    check(len(bodies)==len(parts) and sorted(p['body'] for p in parts)==list(range(1,len(parts)+1)),'occurrence coverage')
    for p in parts:
        name=p['id'];src=local(bodies[p['body']-1],p);target=w/(name+'.step')
        trial=compare(src,single(target))
        row=dict(id=name,body=p['body'],native=sha(w/(name+'.SLDPRT')),step=sha(target),match=trial['match'],checks=trial['metrics'])
        if p['kind'] in ('plate','profile'):
            edited=single(w/(name+'_edit.step'))
            variant=compare(changed(src,p,1.),edited)
            negative=compare(src,edited)
            row['edited']=dict(match=variant['match'],checks=variant['metrics'],against_original=negative)
        records.append(row)
    placements=[]
    if len(parts)>1 and include_assembly:
        actual=load(w/(plan['id']+'.step'))[1];check(len(bodies)==len(actual),'assembly body count')
        for i,s in enumerate(bodies):
            same=[j for j,b in enumerate(actual) if np.allclose(bounds(s),bounds(b),atol=.0001,rtol=0)]
            check(len(same)==1,'unresolved occurrence '+str(i+1))
            outcome=compare(s,actual[same[0]])
            placements.append(dict(source=i+1,target=same[0]+1,match=outcome['match'],checks=outcome['metrics']))
        check(len(set(t['target'] for t in placements))==len(bodies),'reused occurrence')
    match=all(r['match'] for r in records+placements) and all(r['edited']['match'] and not r['edited']['against_original']['match'] for r in records if 'edited' in r)
    return dict(status='REVIEW' if match else 'HOLD',approved=False,source=plan['source'],parts=records,placements=placements)

if __name__=='__main__':
    source,plan,root=map(Path,sys.argv[1:4]);outcome=evaluate(source,read(plan),root,'--parts' not in sys.argv)
    with (root/'geometry.json').open('x',encoding='utf8') as f:json.dump(outcome,f,allow_nan=False,indent=1)
    print('RESULT',outcome['status'],len(outcome['parts']),len(outcome['placements']))
    if outcome['status']=='HOLD':raise SystemExit(1)
