"""Package only the local 1.5.8 CAD test matrix. Do not embed STEP or private source paths."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from pypdf import PdfReader, PdfWriter
from statistics import median
import json,hashlib,shutil,subprocess,sys,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
work,dest=map(Path,sys.argv[1:3])
names={'LUT46':'GT2 同步带轮总成','LFC146':'37D 减速电机总成','LVO16':'Dragonfly 热端安装座','LFC224':'USB-B 插座','LUM150':'电路板组件 2118-G','LAM194':'移动机器人外罩','LUM110':'Ultimaker 1991-U','LAF40':'Micro USB 转接组件','LUM180':'Ultimaker 2867-B','LKC3722':'RJ45 接口组件','LFC663':'9 齿单排链轮','LAF70':'DRV2605L 驱动板','LKC1358':'带法兰接线端子','LAF250':'5V 升压板','LVO26':'Formbot 热端安装座','LAF397':'NeoPixel 模组'}
def read(f):return json.loads(f.read_text('utf-8-sig'))
def write(f,o):f.write_text(json.dumps(o,indent=1,ensure_ascii=False,allow_nan=False),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(f,g):
    g.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,g)
    assert sha(f)==sha(g)
def render(pdf,i):
    p=subprocess.run(['pdftoppm','-gray','-scale-to','1400','-singlefile','-f',str(i),pdf],capture_output=True,check=True)
    assert len(p.stdout)>600000
    return hashlib.sha256(p.stdout).digest()
def compare(row):
    a,b,n=row
    if render(a,1)!=render(b,n):raise ValueError(str(a))
entries=[];allpdf=[];localpdf=[];lanes=[];gains=[];heights=[];data=[];original=[];images=[];faults=[];dims=edges=sample=probes=points=tiny=0
damaged=read(work/'tamper.json')
for k,label in names.items():
    src=work/('recheck' if k=='LVO16' else 'master')/k;detail=work/'plates'/k;large=work/'full'/k
    folder=dest/'cases'/k;folder.mkdir(parents=True,exist_ok=True)
    master=read(src/'status.json');c=read(detail/'audit.json');d=read(detail/'focus.json');a=read(large/'layout.json')
    record=read(work/'samples'/(k+'.json'));meta=read(src/'audit.json');info=read(work/'info'/(k+'.json'))
    assert master['status']=='NATIVE_REVIEW' and a['status']==c['status']=='REVIEW' and c['source']==record['sha256']==meta['source_sha256']
    assert record['sha256']==sha(work/'samples'/(k+'.step'))
    assert len(a['pages'])==2 and len(c['pages'])==2
    pages=[];pre=read(src/'readability.json')
    tiny+=pre['summary']['small_views']
    fault=read(work/'faults'/k/'result.json');assert fault['detected']=='B158_LENGTH_2_CUT'
    faults.append(fault)
    for source,mode,count in [(src,'master',len(master['pages'])),(detail,'B',2),(large,'D',2)]:
        for j in range(1,count+1):
            page=source/str(j);e=read(page/'proof.json');checks=read(page/'checks.json');n=page/'native'
            rd=pre['pages'][j-1] if mode=='master' else read(page/'readability.json')
            assert not set(rd['flags'])-({'ENLARGE'} if mode=='master' else set())
            heights.extend(t['min_mm'] for t in (rd['dimensions'],rd['labels'],rd['table']) if t['count'])
            assert not checks['native']['plot']['failures']
            sample+=checks['native']['plot']['visible_samples'];dims+=checks['native']['dimensions'];edges+=checks['native']['total']
            for item in e['notes']:
                if isinstance(item,dict) and 'dimensions' in item:lanes.append(item['dimensions'])
            for item in e['linked_items']:
                if 'dimension_lanes' in item:lanes.append(item['dimension_lanes'])
            for suffix,tag in [('dwg','dwg_hash'),('pdf','pdf_hash'),('dxf','readback_hash')]:
                assert sha(n/('readback.dxf' if suffix=='dxf' else 'sheet.'+suffix))==checks[tag]
            number=len(pages)+1
            dst=folder/str(number)
            for suffix in ['dwg','pdf','png']:copy(n/('sheet.'+suffix),dst/('sheet.'+suffix))
            rows=[v['rows'] for v in read(n/'measured.json') if v['kind']=='TABLE']
            index=['FRONT + A-A','RIGHT'][j-1] if mode=='D' else ('B'+str(j) if mode=='B' else e['mode'])
            p=dict(group=mode,id=number,view=index,dims=checks['native']['dimensions'],paths=checks['native']['total'],tables=rows)
            p['scale']=next(t for t in e['text'] if t.startswith('SOURCE   ')).split('/')[-1].strip()
            pages.append(p)
            title=c['profile']+'   '+k+'   '+label+'   '+str(number)+'   '+index
            allpdf.append((title,dst/'sheet.pdf'))
            if mode=='B' and j==2:localpdf.append((title,dst/'sheet.pdf'))
    extra=c['pages'][1];probes+=extra['probes'];points+=extra['material_points']
    gain=c['pages'][0]['paper_scale']/extra['paper_scale'];gains.append(gain)
    row=dict(id=k,label=label,solids=info['solids'],faces=info['faces'],projection=master['projection'],profile=c['profile'],gain=gain,
             mode=d['mode'],leg=d['leg'],depth=d['level'],unit=meta['unit'],pages=pages)
    data.append(row);original.append(record)
    write(folder/'checks.json',dict(master=meta,index=c,region=d,full=a,reading=pre,physical=fault,counterexamples=damaged[k]))
stats=dict(samples=len(data),solids=sum(x['solids'] for x in data),assemblies=sum(x['solids']>1 for x in data),
           bodies=[x['solids'] for x in data],faces=sum(x['faces'] for x in data),pages=len(allpdf),native_dimensions=dims,
           paths=edges,print_samples=sample,breakouts=sum(x['mode']=='LOCAL CUT' for x in data),probes=probes,
           material=points,small_master=tiny,min_text_mm=min(heights),faults=len(faults),in_memory=sum(map(len,damaged.values())),
           detail_gain=[min(gains),median(gains),max(gains)],lanes={k:sum(t.get(k,0) for t in lanes) for k in ('candidates','considered','interferences','placed')})
print(stats,flush=True)
for filename,entries in [('Details-B.pdf',localpdf),('Mechanical-A3.pdf',allpdf)]:
    w=PdfWriter();target=dest/filename
    for j,(title,file) in enumerate(entries,1):
        w.append(str(file),outline_item=title,import_outline=False);images.append((file,target,j))
    w.write(str(target))
    doc=PdfReader(target)
    assert len(doc.pages)==len(doc.outline)==len(entries)
    assert all(p.get_contents().get_data() for p in doc.pages)
with ThreadPoolExecutor(4) as ex:list(ex.map(compare,images))
stats['compared_pdf_pages']=len(images)
write(dest/'sources.json',original);write(dest/'faults.json',dict(native=faults,memory=damaged))
write(dest/'summary.json',stats);write(dest/'catalog.json',data)
print('Verified',len(images),'renders')
