"""Independent negative tests on the authored Anchor fixture. Only reads native re-exports and source solids."""
from pathlib import Path
import sys,json
import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Common
from plan190 import load,check,measure,bounds,cyl
from verify190 import compare,translate,single

def probe(base,results):
    source=load(base)[1]
    check(len(source)==7,'wrong fixture')
    original=source[0];cut=original
    # Independent target: extend a 46 x 10 slot by 1 mm at each end.
    # Locate the original source by cylinder geometry, not by model-tree order.
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    for blade in [cyl(50,41,-1,10,15),cyl(88,41,-1,10,15),BRepPrimAPI_MakeBox(gp_Pnt(50,36,-1),38,10,15).Shape()]:
        op=BRepAlgoAPI_Cut(cut,blade);check(op.IsDone(),'independent cutter');cut=op.Shape()
    check(abs(measure(original)-measure(cut)-260)<.0001,'expected cut volume')
    outcomes={}
    for tag,expected in [('Drift',original),('SlotOK',cut),('SlotOff',cut)]:
        actual=translate(single(results/('AnchorP01_'+tag+'.step')),[0,0,13])
        test=compare(expected,actual)
        delta=measure(expected)-measure(actual)
        check(abs(delta)<.0001,'unexpected material change')
        check(test['match']==(tag=='SlotOK'),'unexpected verdict: '+tag)
        outcomes[tag]=dict(detected=not test['match'],volume_delta_mm3=delta,result=test)
    changed=load(results/'Shifted.step')[1]
    check(len(changed)==7,'assembly test count')
    moved=[];correct=[]
    for i,want in enumerate(source):
        found=[x for x in changed if np.allclose(bounds(x)[:,:2],bounds(want)[:,:2],rtol=0,atol=.0001)]
        check(len(found)==1,'ambiguous world placement')
        verdict=compare(want,found[0]);correct.append(found[0])
        if not verdict['match']:
            dz=(bounds(found[0])-bounds(want))[:,2]
            moved.append(dict(body=i+1,dz_mm=dz.tolist(),result=verdict))
    check(len(moved)==1 and moved[0]['body']==5 and np.allclose(moved[0]['dz_mm'],.05,atol=1.e-6),'pose not isolated')
    common=BRepAlgoAPI_Common(correct[4],correct[1]);check(common.IsDone(),'interference check')
    volume=measure(common.Shape());check(6.59<volume<6.61,'interference mismatch')
    outcomes['Shifted']=dict(detected=True,moved=moved,interference_mm3=volume)
    return dict(approved=False,status='REVIEW',negative=3,controls=1,results=outcomes)

if __name__=='__main__':
    p=Path(sys.argv[2]);report=probe(Path(sys.argv[1]),p)
    with (p/'negative.json').open('x',encoding='utf8') as f:json.dump(report,f,allow_nan=False,indent=1)
    for k,v in report['results'].items():print(k,v['detected'],v.get('interference_mm3',v.get('volume_delta_mm3')))
