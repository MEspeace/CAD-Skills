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
PRIMARY={'PCN':'耳轴支架','PISO':'分度轮','PEN':'密封泵盖组件','PDE':'交叉油孔凸轮轴','PUK':'双盘联轴器','PUS':'测量底座','PJP':'双导柱滑台'}
EXTRA={'HKC5927':'相切线端子','HVU72':'控制按钮壳','HAF481':'电池盒总成','HFC401':'曲面外壳','HVU495':'接插件底座'}
KEYS={**PRIMARY,**EXTRA}
TRIAL={}
FAULT={'tangent':'删除可见相切线','curve':'删除曲线路径','number':'改图号','revision':'改变版次','remove':'删除轮廓','name':'改图名','duplicate':'重描','extra':'增线','override':'尺寸覆写为 999','gap':'留 0.183 mm 断口','shift':'横移 0.49、下移 0.29 mm','hidden':'删除隐线','reverse':'反向等价'}
COLORS=['#126A67','#B44225','#315D7F']
TITLE=['基准图','故障样本','等价对照']
def load(p):return json.loads(p.read_text('utf8'))
def text(c,x,y,txt,size=12,col='#19394B',right=False):
    c.setFillColor(HexColor(col));c.setFont('cn',size)
    (c.drawRightString if right else c.drawString)(x*mm,y*mm,txt)
def index(rows):
    b=io.BytesIO();c=Canvas(b,pagesize=(420*mm,297*mm))
    c.setFillColor(HexColor('#173A4B'));c.rect(0,250*mm,420*mm,47*mm,fill=1,stroke=0)
    text(c,18,275,'机械图复核    /    三维建模、原生图纸与故障样本',26,'#FFFFFF')
    text(c,18,259,'CAD SKILLS    1.8.2 LOCAL      /      7 套参数化模型      /      5 个外来模型      /      36 张 AutoCAD 原生图纸',13,'#9BD8CE')
    text(c,18,233,'每组由基准图、故障图和等价对照组成。点击页码即可跳转。下表是独立的造错记录，检出情况请另见试验报告。',14)
    for x,t in [(18,'地区'),(49,'名称'),(118,'实体数'),(151,'图号'),(193,'故意改动'),(336,'基准图'),(363,'故障图'),(390,'等价图')]:text(c,x,213,t,12,'#546C7B')
    for i,(k,t) in enumerate(KEYS.items()):
        a,bad,_=rows[k];y=196-12*i
        if i%2==0:c.setFillColor(HexColor('#EBF2F3'));c.rect(15*mm,(y-4)*mm,390*mm,12*mm,fill=1,stroke=0)
        for x,s in [(18,a['profile']),(49,t),(118,str(a['proof']['solids'])),(151,a['number']),(193,'、'.join(FAULT[z['kind']] for z in bad['changes']))]:text(c,x,y,s,13)
        for j in range(3):text(c,338+27*j,y,str(2+3*i+j),13,COLORS[j])
    text(c,18,40,'故障页和等价页只用于校核。图内尺寸仅为外廓观察值，材料、公差、工艺、签审均未指定。',13,'#9B3821')
    text(c,18,28,'前七组为本轮从参数清单建立的实体与装配体。后五组为外来 STEP 压力测试，原始设计意图和机械配合不在验证范围内。',12)
    text(c,402,10,'01 / 37',11,right=True);c.save();return PdfReader(io.BytesIO(b.getvalue())).pages[0]
def banner(page,n,row,t):
    i=row['phase'];b=io.BytesIO();w=float(page.mediabox.width);h=float(page.mediabox.height)
    c=Canvas(b,pagesize=(w,h));letter=TITLE[i]
    details='   /   '.join(FAULT[x['kind']]+' ['+x['handle']+']' for x in row['changes'])
    text(c,25,h/mm-5.5,letter+'   |   '+t+'   |   '+details,11,COLORS[i])
    text(c,w/mm-9,h/mm-5.5,f"仅供核对   {row['label']}   /   {n:02} - 37",11,COLORS[i],True)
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
            assert a['min_witness_gap']>.4 and a['title_gap_mm']>.5
            nums.update({x:a[x] for x in ('native','dimensions','labels','visible_samples','strokes','tiny_strokes')})
            selected.append(q['label'])
    from pypdf.annotations import Link
    for i in range(len(KEYS)):
        for j in range(3):
            x,y=333+27*j,192-12*i
            writer.add_annotation(page_number=0,annotation=Link(rect=(x*mm,y*mm,(x+16)*mm,(y+10)*mm),target_page_index=1+i*3+j))
    p=h/'Drawing-1.8.2-review.pdf';writer.write(p);writer.close()
    assert len(PdfReader(p).pages)==37
    for k,rows in by.items():
        for q in rows:
            z=q['proof']
            stats.append([q['label'],q['k'],q['profile'],q['number'],TITLE[q['phase']],'外来件' if k in EXTRA else '参数建模','/'.join(FAULT[c['kind']] for c in q['changes']),z['native'],z['min_witness_gap'],z['min_gap'],len(z['outside']),z['visible_samples'],z['unprinted'],q['source'].get('url','')])
    with (h/'variants.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f);out.writerow(['样本','来源','地区','图号','类型','范围','注入','图元','界线间距mm','轮廓间距mm','越界数','采样数','未着墨数','原始来源']);out.writerows(stats)
    data=dict(selected=selected[:21],all_ids=selected,stress={k:[q['label'] for q in by[k]] for k in EXTRA},counts=nums,
              min_title_gap=min(x['proof']['title_gap_mm'] for x in raw if x['k'] in KEYS),
              min_text_gap=min(x['proof']['min_gap'] for x in raw if x['k'] in KEYS),
              min_witness_gap=min(x['proof']['min_witness_gap'] for x in raw if x['k'] in KEYS),
              approved=False)
    (h/'selection.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    print(data)
if __name__=='__main__':make(Path(sys.argv[1]))
