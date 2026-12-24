"""Re-plot unchanged model inputs on a single standard 3/1 mm dash pattern. Record each tested candidate."""
from draw182native import CASES,create,make,read,Path
import sys,shutil,traceback,concurrent.futures
root=Path(sys.argv[1]);h=root/'issue/draw'
def native(x):
    i,p=x
    try:make(h,i,p)
    except Exception:traceback.print_exc()
if __name__=='__main__':
    h.mkdir(parents=True,exist_ok=True)
    for d in ['spec','samples','bin']:
        src=root/'dash/draw'/d
        if not (h/d).exists():shutil.copytree(src,h/d)
    for k in ['selection.json']:
        shutil.copyfile(root/'draw'/k,h/k)
    (h.parent/'bin').mkdir(exist_ok=True)
    shutil.copyfile(root/'dash/bin/CadReview14.dll',h.parent/'bin/CadReview14.dll')
    idx=[6,5,7,8,9,11,12]
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        for i in idx:
            create(h,i,[1189,841] if i==6 else None)
            ex.submit(native,(i,0))
        for p in (1,2):
            for i in idx:ex.submit(native,(i,p))
