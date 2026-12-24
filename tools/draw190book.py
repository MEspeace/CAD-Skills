"""Bookmarked local native-print proof book and per-variant inventory. Source PDFs remain untouched."""
from pathlib import Path
import os,sys,io,logging,hashlib,json,csv
from collections import Counter
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
logging.getLogger('pypdf').setLevel(logging.ERROR)
pdfmetrics.registerFont(TTFont('cn',str(Path(os.environ['WINDIR'])/'Fonts/simhei.ttf')))
KEYS={'GFC2864':'型材直角接头','GFC670':'16 齿链轮','GKC5931':'斜置接线端子','GVU111':'双件限位片','GVU453R':'风道壳体','GAF21':'电机驱动板','GVU51R':'链条锚座','GVC210R':'电气面板','NEW01':'双耳支架','NEW02':'滚轮总成'}
TRIAL={'GUM177':'原始文件版次冲突','GVU453':'样条轮廓越界','GVU51':'尺寸 10.45 碰线','GVC210':'尺寸 4 碰线'}
FAULT={'number':'改图号','revision':'改变版次','remove':'删除轮廓','name':'改图名','duplicate':'重描','extra':'增线','override':'尺寸覆写为 999','gap':'留 0.183 mm 断口','shift':'横移 0.49、下移 0.29 mm','hidden':'删除隐线','reverse':'反向等价'}
COLORS=['#126A67','#B44225','#315D7F']
TITLE=['基准图','故障样本','等价对照']
def load(p):return json.loads(p.read_text('utf8'))
def text(c,x,y,txt,size=12,col='#19394B',right=False):
    c.setFillColor(HexColor(col));c.setFont('cn',size)
    (c.drawRightString if right else c.drawString)(x*mm,y*mm,txt)
def index(rows):
    b=io.BytesIO();c=Canvas(b,pagesize=(420*mm,297*mm))
    c.setFillColor(HexColor('#173A4B'));c.rect(0,250*mm,420*mm,47*mm,fill=1,stroke=0)
    text(c,18,275,'机械审图试验    /    原生图纸与故障对照',26,'#FFFFFF')
    text(c,18,259,'CAD SKILLS    1.8.1 LOCAL      /      7 个地区配置      /      10 个模型      /      30 张 AutoCAD 原生图纸',13,'#9BD8CE')
    text(c,18,233,'每组包含基准图、双错图和线段反向对照。可点击页码或书签。错项来自造错记录，不能据此认定审图已经检出。',14)
    for x,t in [(18,'地区'),(49,'名称'),(118,'实体数'),(151,'图号'),(193,'故意改动'),(336,'基准图'),(363,'故障图'),(390,'等价图')]:text(c,x,213,t,12,'#546C7B')
    for i,(k,t) in enumerate(KEYS.items()):
        a,bad,_=rows[k];y=196-14*i
        if i%2==0:c.setFillColor(HexColor('#EBF2F3'));c.rect(15*mm,(y-4.5)*mm,390*mm,14*mm,fill=1,stroke=0)
        for x,s in [(18,a['profile']),(49,t),(118,str(a['proof']['solids'])),(151,a['number']),(193,'、'.join(FAULT[z['kind']] for z in bad['changes']))]:text(c,x,y,s,13)
        for j in range(3):text(c,338+27*j,y,str(2+3*i+j),13,COLORS[j])
    text(c,18,42,'故障页和等价页只用于校核。图内尺寸仅为外廓观察值，材料、公差、工艺、签审均未指定。',13,'#9B3821')
    text(c,18,28,'两项独立任务共用局部图号 MD-108。图纸身份以各自项目、样本编号及文件哈希核对，禁止仅按图号合并。',12)
    text(c,402,10,'01 / 31',11,right=True);c.save();return PdfReader(io.BytesIO(b.getvalue())).pages[0]
def banner(page,n,row,t):
    i=row['phase'];b=io.BytesIO();w=float(page.mediabox.width);h=float(page.mediabox.height)
    c=Canvas(b,pagesize=(w,h));letter=TITLE[i]
    details='   /   '.join(FAULT[x['kind']]+' ['+x['handle']+']' for x in row['changes'])
    text(c,25,h/mm-5.5,letter+'   |   '+t+'   |   '+details,11,COLORS[i])
    text(c,w/mm-9,h/mm-5.5,f"仅供核对   {row['label']}   /   {n:02} - 31",11,COLORS[i],True)
    c.save();page.merge_page(PdfReader(io.BytesIO(b.getvalue())).pages[0])
def make(h):
    raw=load(h/'proofs.json');by={k:[] for k in [*KEYS,*TRIAL]}
    for q in raw:
        q['number']=load(h/'cases'/q['label']/'contract.json')['number']
        by[q['k']].append(q)
    for a in by.values():a.sort(key=lambda x:x['phase']);assert [x['phase'] for x in a]==[0,1,2]
    writer=PdfWriter();writer.add_page(index(by));writer.add_outline_item('目录',0)
    selected=[];stats=[];nums=Counter()
    for k,t in KEYS.items():
        parent=writer.add_outline_item(t,len(writer.pages))
        for q in by[k]:
            n=len(writer.pages)+1;d=h/'cases'/q['label'];pdf=PdfReader(d/'native/sheet.pdf');page=pdf.pages[0]
            assert len(pdf.pages)==1
            banner(page,n,q,t);writer.add_page(page);writer.add_outline_item(TITLE[q['phase']],n-1,parent=parent)
            a=q['proof'];assert not a['outside'] and not a['intersections'] and not a['unprinted']
            assert a['min_witness_gap']>.4
            nums.update({x:a[x] for x in ('native','dimensions','labels','visible_samples','strokes','tiny_strokes')})
            selected.append(q['label'])
    from pypdf.annotations import Link
    for i in range(len(KEYS)):
        for j in range(3):
            x,y=333+27*j,192-14*i
            writer.add_annotation(page_number=0,annotation=Link(rect=(x*mm,y*mm,(x+16)*mm,(y+10)*mm),target_page_index=1+i*3+j))
    p=h/'Drawing-1.8.1-review.pdf';writer.write(p);writer.close()
    assert len(PdfReader(p).pages)==31
    for k,rows in by.items():
        for q in rows:
            z=q['proof']
            stats.append([q['label'],q['k'],q['profile'],q['number'],TITLE[q['phase']],TRIAL.get(k,''),'/'.join(FAULT[c['kind']] for c in q['changes']),z['native'],z['min_witness_gap'],z['min_gap'],len(z['outside']),z['visible_samples'],z['unprinted'],q['source'].get('url','')])
    with (h/'variants.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f);out.writerow(['样本','来源','地区','图号','类型','异常组','注入','图元','界线间距mm','轮廓间距mm','越界数','采样数','未着墨数','原始来源']);out.writerows(stats)
    data=dict(selected=selected,stress={k:[q['label'] for q in by[k]] for k in TRIAL},counts=nums,
              min_text_gap=min(x['proof']['min_gap'] for x in raw if x['k'] in KEYS),
              min_witness_gap=min(x['proof']['min_witness_gap'] for x in raw if x['k'] in KEYS),
              approved=False)
    (h/'selection.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    print(data)
if __name__=='__main__':make(Path(sys.argv[1]))
