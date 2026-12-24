"""Build a private offline reviewer. The source archive never includes third-party drawings or models."""
from pathlib import Path
from corpus170 import CASES
from corpus163 import read,save
from jobs170 import CHANGES
import shutil,sys,json,hashlib,subprocess
from pypdf import PdfReader,PdfWriter
from jobs170 import angle
h=Path(sys.argv[1]);dest=Path(sys.argv[2]);dest.mkdir(exist_ok=True,parents=True)
fixed={'YAT35','YAT64','YMJ41','YVU302'}
labels={'OFFSET SECTION':'总图与阶梯剖视','BODY REGISTER':'实体索引','FEATURE DIMENSIONS':'特征尺寸','SURFACE SAMPLES':'曲面抽样','VIEW DETAIL':'视图放大','STRIP DETAIL':'分段放大'}
names=['赤道仪电机座','滚轮支架','舵机圆盘','Z 轴锁定组件','后侧固定件','拖链上锚座','分体环','USB 面板连接器','Ultimaker 1943-N','PT100 接口板','赤纬轴电机座','DDA0008E 封装','顶角裙板','DRL0008A 封装']
cases={};book=PdfWriter();totals=dict(pages=0,solids=0,faces=0,detail=0,strips=0,unresolved=0,sketches=0,modelSamples=0,printSamples=0,memoryBad=0,memoryGood=0,memorySkip=0,FP=0,FN=0,originalMissing=0)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def cp(src,to):
    to.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,to)
    assert sha(src)==sha(to)
def sheet(loc,d,title):
    n=loc/'native';a=d/title
    for ext in ['dwg','pdf','png']:cp(n/('sheet.'+ext),a.with_suffix('.'+ext))
    doc=PdfReader(a.with_suffix('.pdf'));assert len(doc.pages)==1
    page=doc.pages[0];assert page.get_contents().get_data()
    page.transfer_rotation_to_content() if page.rotation else None
    assert abs(float(page.mediabox.width)/float(page.mediabox.height)-420/297)<.02
    book.add_page(page)
    totals['pages']+=1
    return dict(file=d.name+'/'+title,name=labels.get(read(loc/'proof.json')['mode'],'三视图与尺寸'),number=totals['pages'])
def plate(reg):
    g=h/'good'/reg;d=dest/reg;d.mkdir(exist_ok=True)
    audit=read(g/'audit.json');r=read(g/'recipe.json')
    assert audit['status']=='REVIEW' and audit['approved'] is False and sha(g/'plate.step')==audit['step_sha256']
    assert all(sha(g/'page/native'/f)==audit[n+'_sha256'] for f,n in [('sheet.dwg','dwg'),('sheet.pdf','pdf'),('readback.dxf','dxf')])
    fail=read(h/'defects'/reg/'result.json');tests=read(h/'checks'/(reg+'-cases.json'))
    assert [t['pattern'] for t in tests]==['FFP','FPF','PFF','PPP']
    assert [z['status'] for z in fail['rows']]==['PASS','FAIL','FAIL']
    sw=h/('sw2' if reg in ['US','JP'] else 'sw3')/reg
    diff=read(h/'swcheck'/reg/'comparison.json')
    for v in 'AB':
        prt=reg+'_'+v+'.SLDPRT'
        assert sha(sw/prt)==diff[v]['native'] and max(diff[v]['missing_mm3'],diff[v]['added_mm3'])<=.0001
        cp(sw/prt,d/prt)
    for f in ['plate.step','recipe.json','request.txt','audit.json']:cp(g/f,d/f)
    save(d/'verification.json',dict(sw=diff,defect=fail,scenarios=tests))
    for typ,src in [('wrong',h/'coherent'/reg/'page/native/sheet.pdf'),('defect',h/'defects'/reg/'native/sheet.pdf')]:
        subprocess.run(['pdftoppm','-singlefile','-scale-to','2200','-png',src,d/typ],check=True,capture_output=True)
    samples=audit['evidence']['model_drawing']['step_plot']['visible_samples']
    totals['sketches']+=diff['A']['sketches'];totals['modelSamples']+=samples
    return dict(id=reg,title='原文建模',pages=[sheet(g/'page',d,'01')],source=(g/'request.txt').read_text('utf8'),stock=r['stock_mm'],count=len(r['operations']),
        sketches=diff['A']['sketches'],test=CHANGES[reg],gap=fail['label'],samples=samples,depth=diff['B']['thickness'])
def ext(reg,k,name,isasm):
    base=h/('unique' if k in fixed else 'fresh');m=base/'master'/k;d=dest/k
    info=read(base/'samples'/(k+'.json'));a=read(m/'status.json');b=read(m/'audit.json')
    assert a['status']=='NATIVE_REVIEW' and a['source_sha256']==info['sha256'] and a['profile']==reg+'-M'
    assert (a['solids']>1)==bool(isasm)
    evidence=read(base/'recheck/master'/(k+'.json'))
    assert evidence['status']=='PASS' and len(evidence['evidence']['views'])==3
    assert all('hidden_lines' in v for v in evidence['evidence']['views'])
    proof=read(base/'paper'/(k+'.json'))
    assert proof['model']['solids']==a['solids']
    pages=[];raw=read(base/'replays'/(k+'.json'))
    for t in raw:
        if t.get('skip'):totals['memorySkip']+=1;continue
        totals['memoryBad' if t['expected'] else 'memoryGood']+=1
        if bool(t['issue'])!=t['expected']:totals['FN' if t['expected'] else 'FP']+=1
    for loc,num in [(m,len(a['pages'])),(base/'details'/k,proof['detail']['full']),(base/'strip'/k,proof['detail']['strip'])]:
        for i in range(1,num+1):
            p=loc/str(i);ch=read(p/'checks.json')
            for f,fld in [('sheet.dwg','dwg_hash'),('sheet.pdf','pdf_hash'),('readback.dxf','readback_hash')]:
                assert ch[fld]==sha(p/'native'/f),(p,f)
            pages.append(sheet(p,d,str(len(pages)+1).zfill(2)))
    totals['solids']+=a['solids'];totals['faces']+=a['faces']
    totals['detail']+=proof['detail']['full'];totals['strips']+=proof['detail']['strip']
    pending=b.get('sizes',{}).get('review_faces',0);totals['unresolved']+=pending
    totals['printSamples']+=b['print_samples']
    fault=None
    if isasm:
        x=read(base/'faults'/k/'result.json');y=read(base/'recheck/fault'/(k+'.json'))
        assert x['transport'] and y['status']=='FAIL'
        earlier=read(h/'fresh/faults'/k/'result.json')['step']
        totals['originalMissing']+=int(not earlier)
        fault=dict(kind=x['kind'],result=y['reason'],first=earlier,transport=x['transport'])
    cp(base/'samples'/(k+'.step'),d/'model.step')
    save(d/'audit.json',dict(status='PARTIAL',source=info,scope=read(base/'scope'/(k+'.json')),original=b,
        lineReview=evidence,coverage=proof,replays=raw,fault=fault,approved=False))
    return dict(id=k,title=name,pages=pages,source=info,solids=a['solids'],faces=a['faces'],fault=fault,unresolved=pending,
                samples=b['print_samples'],dims=b['native_dimensions'],tiny=len(proof['detail']['covered_views']))
for i,(reg,ids) in enumerate(CASES.items()):
    cases[reg]=[plate(reg)]+[ext(reg,k,names[i*2+j],j) for j,k in enumerate(ids)]
    print(reg,totals['pages'],flush=True)
book.write(dest/'Mechanical-170.pdf');book.close()
assert len(PdfReader(dest/'Mechanical-170.pdf').pages)==totals['pages']
index=dict(cases=cases,totals=totals,approved=False)
save(dest/'index.json',index)
template=Path(__file__).with_name('review170.html').read_text('utf8')
(dest/'index.html').write_text(template.replace('/*INDEX*/',json.dumps(index,ensure_ascii=False).replace('</','<\\/')),'utf8')
print(totals)
