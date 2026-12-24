"""Collect selected local artifacts. No private prompts, executable code from examples, or upstream repositories."""
import sys,subprocess,shutil,json,hashlib
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from PIL import Image
import logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
h,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(src,p):
    p.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,p);assert sha(src)==sha(p)
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=1),'utf8')
def plot(pdf,p):
    subprocess.run(['pdftoppm','-singlefile','-scale-to','2220','-png',str(pdf),str(p)],check=True,capture_output=True)
    with Image.open(p.with_suffix('.png')) as im:
        a,b=im.convert('L').getextrema();assert a<100 and b>230
def page(src,dest,prefix,book=None):
    for ext in ['dwg','pdf']:copy(src/('sheet.'+ext),dest/(prefix+'.'+ext))
    plot(src/'sheet.pdf',dest/prefix)
    if book:
        pdf=PdfReader(src/'sheet.pdf');assert len(pdf.pages)==1
        book.add_page(pdf.pages[0])
info=read(h/'summary.json')
sheets=info['sheets'];totals=info['totals'];book=PdfWriter()
positions={'CN':'中国','ISO':'国际','EN':'欧洲','DE':'德国','UK':'英国','US':'美国','JP':'日本'}
labels={'FFC394':'微型后轮辋','FFC695':'八齿驱动链轮','FKC1634':'八位接线端子','FFC302':'跳线帽','FAF23':'环形灯板','FVH237':'存储器封装','FVU300':'磁吸框角','FVU209':'迷你门把手'}
problems={'rev':'错版次','title':'错图名','units':'错标英寸','body':'错报实体数','angle':'投影法冲突','fill':'删除剖面填充','semantic':'擅加铰孔指令','drop':'删除主视图轮廓','shift':'轮廓平移 0.35 mm','cut':'删除剖切边','duplicate':'重画一条边','gap':'缩短俯视边 0.147 mm','replace':'删一条边并复制另一条','dash':'删除隐线','override':'尺寸强改为 999','reverse':'反向等价线'}
pairs=[];items=[]
for key,n in positions.items():
    w=h/'legacy'/(key+'-r2')/'output';dest=out/key
    result=read(w/'decision.json');assert result['status']=='REVIEW'
    copy(w/'task.json',dest/'task.json');copy(w/'decision.json',dest/'review.json')
    copy(w/'startup.lock.json',dest/'startup.lock.json')
    assert result['sheets']['part']['paper']['feature_clearance_mm']['F5']>=1.99
    for tag in ('part','assembly'):
        page(w/tag/'native',dest,tag,book)
        copy(w/(tag+'.step'),dest/(tag+'.step'))
        obs=read(w/tag/'reopen-observation.json')
        assert obs['delta']['removed_or_edited']==0
        for kind in ['sheet','model']:copy(w/'et'/(tag+'-'+kind+'.json'),dest/(tag+'-'+kind+'.json'))
    pairs.append(dict(region=key,title=n,task=read(w/'task.json'),gap=result['sheets']['part']['paper']['feature_clearance_mm']))
book.write(out/'A3-A1.pdf');book.close()
book=PdfWriter()
for k in ['FFC695','FAF23','FKC1634','FFC394','FVU300','FVH237','FFC302','FVU209']:
    group=sorted([(label,x) for label,x in sheets.items() if x['source']['id']==k],key=lambda z:z[1]['phase'])
    assert len(group)==3
    dest=out/k;tags=[]
    for (label,x),prefix in zip(group,['source','fault','control']):
        folder=h/'verified'/label
        page(folder,dest,prefix,book if prefix=='source' else None)
        copy(folder/'et.json',dest/(prefix+'-ET.json'))
        save(dest/(prefix+'-review.json'),x['receipt'])
        tags.append(dict(file=prefix,errors=[problems[c] for c in x['changes']],flags=x['receipt']['flags'],view=x['receipt']['view'],visual=x['receipt']['visual'],usage=x['receipt']['usage']))
    (code,bad)=group[1]
    copy(h/'samples'/(k+'.step'),dest/'model.step');copy(h/'contracts'/(k+'.json'),dest/'contract.json')
    if 'second' in bad:
        proof=bad['proof'];post=bad['second'];diff=bad['printDifference']
        folder=h/'repaired'/code
        if k=='FFC695':
            proof=read(h/'endpoint.json');post=read(h/'last-review/report.json')
            folder=h/'review'/('Z'+code)/'.history180/data'
            folder=next(folder.iterdir());diff=proof['pixels']
        assert proof['receipt']['evidence']['dwg']==sha(folder/'sheet.dwg') and post['status']=='REVIEW' and not diff['pixels']
        page(folder,dest,'fixed')
        save(dest/'fixed-review.json',post);save(dest/'transaction.json',proof);copy(folder/'et.json',dest/'fixed-ET.json')
        tags.append(dict(file='fixed',errors=[],flags=post['flags'],view=post['view'],visual=post['visual'],usage=post['usage']))
    items.append(dict(id=k,name=labels[k],job=bad['job'],source=bad['source'],tags=tags,counts=group[0][1]['counts']))
book.write(out/'A3-STEP.pdf');book.close()
for n in ['plan','part','curves']:
    d=h/'portable'/n/'output'
    for name in ['drawing.dwg','drawing.dxf','audit.json']:copy(d/name,out/'portable'/n/name)
data=dict(pairs=pairs,items=items,totals=totals,paired=info['paired'],endpoint=read(h/'endpoint.json')['pixels'])
save(out/'index.json',data)
for n in ['summary.json','intrusion.json','endpoint.json']:copy(h/n,out/n)
template=Path(__file__).with_name('review180.html')
if template.is_file():(out/'index.html').write_text(template.read_text('utf8').replace('/*DATA*/',json.dumps(data,ensure_ascii=False).replace('</','<\\/')),'utf8')
print('14 paired + 24 captures + 7 reviewed repairs + 3 portable',len(list(out.rglob('*.dwg'))))
