"""Compare reopened native SOLIDWORKS exports against independent plate solids."""
from pathlib import Path
from copy import deepcopy
from corpus163 import read,save
from jobs170 import DATA
import sys
from OCP.gp import gp_Trsf,gp_Vec
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from derive14 import load
from native14 import digest
from brief161model import model


def residual(first,second):
    op=BRepAlgoAPI_Cut(first,second)
    if not op.IsDone():raise ValueError('BOOLEAN_FAILED')
    g=GProp_GProps();BRepGProp.VolumeProperties_s(op.Shape(),g)
    return abs(g.Mass())


def run(h,k,run):
    root=h/'good'/k;sw=h/run/k;out=h/'swcheck'/k;out.mkdir(parents=True,exist_ok=True)
    spec=deepcopy(read(root/'spec.json'));r={}
    for v in ('A','B'):
        ref=root/'plate.step'
        if v=='B':
            spec['stock_mm'][2]+=1
            for f in spec['features']:
                if f['kind'] not in ['blind','counterbore']:f['depth']+=1
            ref=out/'changed.step'
            if not ref.exists():model(spec,ref)
        t=spec['stock_mm'][2];record=read(sw/(v+'.json'))
        step=sw/(v+'.step');x=sw/(k+'_'+v+'.SLDPRT')
        assert record['source']==spec['request_sha256'] and abs(record['t']-t)<1e-7
        a,original=load(ref);b,actual=load(step);assert len(original)==len(actual)==1
        translation=gp_Trsf();translation.SetTranslation(gp_Vec(0,0,t))
        moved=BRepBuilderAPI_Transform(b,translation,True).Shape()
        missed=residual(a,moved);added=residual(moved,a)
        print(k,v,record['sketches'],missed,added,flush=True)
        if max(missed,added)>.0001:raise ValueError('MATERIAL')
        r[v]=dict(native=digest(x),step=digest(step),reference=digest(ref),thickness=t,
                  sketches=record['sketches'],missing_mm3=missed,added_mm3=added,approved=False)
    assert r['A']['sketches']==r['B']['sketches']
    save(out/'comparison.json',r)

if __name__=='__main__':
    h=Path(sys.argv[1]);name=sys.argv[2]
    for k in sys.argv[3:] or DATA:
        if (h/name/k/'B.json').is_file():run(h,k,name)
