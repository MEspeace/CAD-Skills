from pathlib import Path
import sys
from jobs170 import DATA,angle
from corpus163 import read,save
from triangle170 import inspect,recipe,review
from build170 import CHANGES

def run(h,k):
    s=h/'requests'/(k+'.txt');text=s.read_text('utf8').strip()
    good=h/'good'/k; bad=h/'coherent'/k
    if not (good/'recipe.json').exists():save(good/'recipe.json',recipe(read(good/'spec.json')))
    a=review(s,good,k+'-M',angle(k))
    print(k,'clean',a['status'],a['reason'],[x.get('reason') for x in a['evidence'].values()],flush=True)
    save(h/'checks'/(k+'.json'),a)
    if a['status']=='REVIEW' and not (good/'audit.json').exists():
        save(good/'audit.json',a);save(good/'status.json',dict(version='1.7.0-local',status=a['status'],approved=False))
    cases=[]
    for name,model,dwg,request,truth in [
        ('wrong_both',bad,bad,text,'FFP'),('wrong_step',bad,good,text,'FPF'),
        ('wrong_dwg',good,bad,text,'PFF'),('updated_control',bad,bad,text.replace(*CHANGES[k]),'PPP')]:
        result=inspect(request,model/'plate.step',dwg/'page',k+'-M',angle(k))
        pattern=''.join(z['status'][0] for z in result['rows'])
        print(k,name,pattern,truth,[x.get('reason','')[:90] for x in result['evidence'].values()],flush=True)
        cases.append(dict(name=name,pattern=pattern,truth=truth,result=result))
    save(h/'checks'/(k+'-cases.json'),cases)
if __name__=='__main__':
    for k in sys.argv[2:] or DATA:run(Path(sys.argv[1]),k)
