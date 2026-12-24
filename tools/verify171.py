from pathlib import Path
from jobs171 import NAMES
import sys,traceback,json
from audit171 import sheet,review,check,read

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=1,allow_nan=False),'utf8')
def run(h,k):
    root=h/'candidate'/k;source=h/'requests'/(k+'.json')
    task=read(source);cfg=check(task,root)
    try:
        v=review(source,root,h/'reopen'/k);save(h/'checks'/(k+'.json'),v)
        print(k,'CONTROL',v['status'],flush=True)
    except Exception as e:
        print(k,'ERROR',repr(e),flush=True)
        save(h/'checks'/(k+'.json'),dict(status='HOLD',approved=False,trace=traceback.format_exc()))
    for role in ('part','assembly'):
        loc=h/'negative'/k/role
        if not (loc/'sealed.json').exists():continue
        try:
            sheet(task,cfg,root,role,loc)
            result=dict(status='MISS',approved=False)
        except ValueError as e:
            result=dict(status='HOLD',reason=str(e)[:240],approved=False)
        except Exception as e:
            result=dict(status='ERROR',reason=repr(e)[:240],approved=False)
        save(loc/'result.json',result);print(k,role,result,flush=True)

if __name__=='__main__':
    for k in sys.argv[2:] or NAMES:run(Path(sys.argv[1]),k)
