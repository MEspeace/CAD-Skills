"""Build a geometry-only library from independent STEP/IFC models and chosen views.
No drawing, answer key, paper origin or title block is used for identification.
"""
from pathlib import Path
import argparse,sys
import numpy as np
import shapely as sh
from shapely.affinity import translate
from model_reference import witness,LAYERS
from registered import cut_data,pieces
from native14 import read,write,digest
from repair_views import uncovered

def build(model,view):
    proof,method,tol=witness(model,view)
    g,_,_=cut_data(model,view)
    origin=np.asarray(view['origin_mm'])
    centre=origin[0]+(np.array(g[0].bounds).reshape(2,2).mean(0))
    paths=[];lengths=[]
    for name,obj,pos in zip(LAYERS,g,origin):
        image=translate(obj,*pos)
        if uncovered(image,proof[name],tol) or uncovered(proof[name],image,tol):
            raise ValueError('two 3D methods disagree, check cut before indexing')
        lengths.append(image.length)
        paths.extend([np.round(p+pos-centre,7).tolist() for p in pieces(obj)])
    if digest(model)!=view['source_sha256']:raise ValueError('model changed')
    return dict(id=digest(model)[:16],source_sha256=digest(model),kind=view['kind'],tol=tol,paths=paths,
                evidence=dict(method=method['method'],validated_lengths_mm=lengths))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('model',type=Path);ap.add_argument('view',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args()
    entry=build(args.model,read(args.view));write(args.out,entry)
    print(entry['id'],len(entry['paths']))
if __name__=='__main__':main()
