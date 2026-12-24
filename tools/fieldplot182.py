from pathlib import Path
import sys,traceback,subprocess,hashlib
from native14 import read,write,digest,backend
from PIL import Image
import numpy as np
h=Path(sys.argv[1]);dll=h/'bin182/CadReview14.dll'
for f in sorted((h/'field').glob('W*/source.dwg')):
    p=f.parent
    if not (p/'source/plot.json').exists():p0=p/'read2'
    else:p0=p/'source'
    if not (p0/'plot.json').exists():continue
    try:
        plan=read(p0/'plot.json')
        if not (p/'bound/sheet.dwg').exists():
            backend(f,p/'bound',dict(plan,census180=True,probe181=True),dll,recheck=True)
            write(p/'plot.json',plan)
        stats=[]
        for fig,loc in [('before',p0/'native'),('after',p/'bound')]:
            subprocess.run(['pdftoppm','-singlefile','-scale-to','1150','-gray','-png',str(loc/'sheet.pdf'),str(p/fig)],timeout=35,check=True)
            with Image.open(p/(fig+'.png')) as image:
                a=np.asarray(image.convert("L"));y,x=np.nonzero(a<224);stats.append([int(v) for v in (len(x),x.min(),y.min(),x.max(),y.max())] if len(x) else [0])
        assert digest(f)==digest(p/'bound/sheet.dwg')
        print(p.name,stats,flush=True)
    except Exception:traceback.print_exc()
