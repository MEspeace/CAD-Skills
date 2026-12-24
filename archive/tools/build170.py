"""Run seven fresh mixed-feature text briefs and controlled coherent errors in clean folders."""
from pathlib import Path
from jobs170 import angle,DATA
import sys,traceback
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from native14 import read,digest
from draft154 import save
import brief161parse,brief161model,projection170,intent170

from jobs170 import CHANGES

def run(h,k,group='good'):
    text=(h/'requests'/(k+'.txt')).read_text('utf8').strip()
    bad=group=='coherent'
    if bad:
        old,new=CHANGES[k];assert text.count(old)==1;text=text.replace(old,new)
    d=h/group/k;d.mkdir(parents=True,exist_ok=False)
    s=d/'plate.step';key=k+'-M';side=angle(k)
    (d/'request.txt').write_text(text,'utf8')
    req=brief161parse.parse(text,key,side);save(d/'spec.json',req)
    brief161model.model(req,s)
    record=intent170.model(text,s,key,side)
    save(d/'before.json',record)
    assert record['status']=='REVIEW'
    projection170.export(req,s,d/'page','PLATE  '+k,h.parent/'1.5.7/bin/CadReview14.dll')
    assert digest(s)==record['step_sha256']
    print(k,group,'SAVED',flush=True)

if __name__=='__main__':
    h=Path(sys.argv[1])
    for g in ('good','coherent'):
        for k in DATA:
            if (h/g/k).exists():continue
            try:run(h,k,g)
            except Exception:print(k,g,'ERROR',flush=True);traceback.print_exc()
