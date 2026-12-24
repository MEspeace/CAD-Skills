import sys,pathlib,traceback
from prepare180 import index,read,checkpoint180
h=pathlib.Path(sys.argv[1])
for path in sorted((h/'raw').glob('*/ready.json'))[int(sys.argv[2])::2]:
    case=path.parent.name;k=read(path)['k'];base=h/'verified'/case;ws=h/'review'/case
    if (ws/'.history180/HEAD').exists():continue
    try:
        print(case,k,index(h/'samples'/(k+'.step'),h/'contracts'/(k+'.json'),path.parent/'native',base),checkpoint180.init(ws,base)['status'],flush=True)
    except Exception:traceback.print_exc()
