"""Collect verified physical review sheets, separating failure images from production artifacts."""
from pathlib import Path
from jobs171 import NAMES
from pypdf import PdfReader,PdfWriter
import logging,hashlib,sys,json,shutil
logging.getLogger('pypdf').setLevel(logging.ERROR)
h=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cp(a,b):
    b.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(a,b)
    assert sha(a)==sha(b)
labels={'CN':['零件名称被替换','对调引线尖端，导致序号指错零件'],
        'ISO':['删除一个完整孔轮廓','销的数量从 2 改为 3'],
        'EN':['图号尾号改为 80','序号与射线命中的实体不符'],
        'DE':['可见轮廓从 0.50 改为 0.18 mm','未经授权填写批准栏'],
        'UK':['将总尺寸移入分段尺寸内侧','图框整体向右平移'],
        'US':['将英寸图的原生单位改为毫米','用 A3 介质打印 A1 总装图'],
        'JP':['使用缺少日文字形的字体','把零件名称填入装配图名栏']}
groups={};book=PdfWriter()
stats=dict(pages=0,step=0,dimensions=0,fields=0,occurrences=0,pdf_ink=0,faults=0,modified=0,controls=0,short=0,refined=0)
for key in NAMES:
    base=h/'candidate'/key;dest=out/key;task=read(h/'requests'/(key+'.json'))
    cfg=read(base/'startup.lock.json');proof=read(h/'checks'/(key+'.json'))
    assert proof['status']=='REVIEW' and proof['source']==cfg['task_hash']
    cp(base/'startup.lock.json',dest/'startup.lock.json');cp(base/'task.json',dest/'task.json')
    cp(h/'checks'/(key+'.json'),dest/'audit.json')
    cases=[]
    for i,role in enumerate(('part','assembly')):
        s=cfg['sheets'][role];sheet=proof['sheets'][role]
        a=h/'reopen'/key/role/'native';n=h/'negative'/key/role
        fault=read(n/'result.json');memory=read(h/'memory'/key/(role+'.json'))
        assert fault['status']=='HOLD' and fault['reason'] and len(memory['failures'])==9+i
        assert sha(a/'sheet.dwg')==sheet['artifacts']['sheet.dwg']==sha(base/role/'native/sheet.dwg')
        assert sha(a/'sheet.pdf')==sheet['artifacts']['sheet.pdf']
        assert sha(base/(role+'.step'))==proof['model'][role]==sheet['geometry']['step_sha256']
        for ext in ('dwg','pdf','png'):cp(a/('sheet.'+ext),dest/(role+'.'+ext))
        cp(base/(role+'.step'),dest/(role+'.step'))
        # Only an explicitly marked negative preview is distributed.
        cp(n/'native/sheet.png',dest/(role+'-fault-preview.png'))
        save(dest/(role+'-faults.json'),dict(description=labels[key][i],native=fault,replays=memory,approved=False))
        doc=PdfReader(a/'sheet.pdf');assert len(doc.pages)==1;page=doc.pages[0]
        assert all(abs(v*25.4/72-goal)<.4 for v,goal in zip([float(page.mediabox.width),float(page.mediabox.height)],s['paper_mm']))
        book.add_page(page)
        stats['pages']+=1;stats['step']+=1;stats['fields']+=sheet['title']['fields']
        stats['dimensions']+=sheet['pdf']['text']['dimensions'];stats['occurrences']+=sheet['table'].get('occurrences',0)
        stats['pdf_ink']+=sheet['pdf']['ink']['points'];stats['faults']+=1
        stats['modified']+=len(memory['failures']);stats['controls']+=len(memory['controls'])
        stats['short']+=sheet['pdf']['ink']['short_dashes'];stats['refined']+=len(sheet['pdf']['ink']['refined'])
        cases.append(dict(role=role,number=stats['pages'],title=s['title'],startup=dict(font=cfg['regional']['font'],
            numeric=cfg['regional']['caption'],profile=cfg['regional']['basis'],paper=s['paper_mm'],margin=s['margin'],preset=s['preset']),
            fault=labels[key][i],why=fault['reason'],table=sheet['table'],dimensions=sheet['dimension'],axes=sheet['axes'],
            ink=sheet['pdf']['ink']['points'],short=sheet['pdf']['ink']['short_dashes'],replays=len(memory['failures']),
            bom=task['assembly']['bom'] if i else [],brief=task['brief']))
    groups[key]=cases
book.add_metadata({'/Title':'Mechanical Studio 1.7.1 | Model-first drawing review','/Author':'Mechanical Studio (local review)'})
book.write(out/'Mechanical-171.pdf');book.close()
assert len(PdfReader(out/'Mechanical-171.pdf').pages)==14
index=dict(groups=groups,stats=stats,approved=False);save(out/'index.json',index)
print(stats)
template=Path(__file__).with_name('review171.html').read_text('utf8')
(out/'index.html').write_text(template.replace('/*INDEX*/',json.dumps(index,ensure_ascii=False).replace('</','<\\/')),'utf8')
