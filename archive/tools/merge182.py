"""Collect immutable final CAD variants without altering the development batches."""
import shutil,sys
from pathlib import Path
from review190.ledger import read,file_hash,require
h=Path(sys.argv[1]);dest=h/'checked';out=dest/'draw'
out.mkdir(parents=True,exist_ok=True)
shutil.copyfile(h/'draw/selection.json',out/'selection.json')
keys=read(out/'selection.json')['all_ids']
for d in ['spec','samples']:shutil.copytree(h/'dash/draw'/d,out/d,dirs_exist_ok=True)
for i,k in enumerate(keys):
    base=h/('dash' if i<15 else 'issue')
    for sub in ['cases','truth']:
        path=Path(sub)/(k if sub=='cases' else k+'.json')
        if (out/path).exists():continue
        if sub=='cases':
            require(file_hash(base/'draw'/path/'model.step')==file_hash(h/'draw'/path/'model.step'),'MODEL_CHANGED')
            shutil.copytree(base/'draw'/path,out/path)
        else:
            (out/sub).mkdir(exist_ok=True)
            shutil.copyfile(base/'draw'/path,out/path)
    if i%3==0:
        kind=read(out/'truth'/(k+'.json'))['k']
        shutil.copytree(base/'draw/base'/kind,out/'base'/kind,dirs_exist_ok=True)
