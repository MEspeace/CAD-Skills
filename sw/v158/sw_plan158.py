from pathlib import Path
import sys
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'v157'))
from recover import *
import re,shutil
def prepare(p,profile):
 d=recover(p)
 d.update(id=p.stem,profile=profile,projection='third' if profile in ('US-M','JP-M','UK-M') else 'first')
 check(len(d['holes'])>=2,'requires at least two bores for detail planning')
 d['editDia']=round(d['holes'][0]['diameter']+.10,5)
 x,y,z=d['extent']
 d['scale']=next(w for w in [2.,1.5,1.,.8,.5,.4,1/3,.25,.2,.15,.125,.1,.08,.05,.02] if max(x*w/100,y*w/69,z*w/47)<=1.)
 from sw_layout158 import choose
 d['level'],d['detail'],d['leaders']=choose(d)
 return d
if __name__=='__main__':
 folder=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=False,parents=True)
 args=[x.split('=') for x in sys.argv[3:]]
 check(args and len({k.lower() for k,_ in args})==len(args),'deduplicate case names')
 jobs=[]
 for k,profile in args:
    check(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,19}',k) and not re.fullmatch(r'CON|PRN|NUL|AUX|COM[0-9]|LPT[0-9]',k,re.I),'unsafe identifier')
    check(profile in ['CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M'],'unknown profile')
    src=folder/(k+'.step')
    job=prepare(src,profile)
    shutil.copyfile(src,out/src.name)
    check(sha(out/src.name)==job['sha256'],'source changed')
    jobs.append(job)
 save(out/'jobs.json',jobs)
