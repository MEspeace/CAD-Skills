"""Package only the local 1.6.0 CAD test matrix. Do not embed STEP or private source paths."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from pypdf import PdfReader, PdfWriter
from statistics import median
import json,hashlib,shutil,subprocess,sys,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
work,dest=map(Path,sys.argv[1:3])
names={'NFC163':'Futaba 3003 舵盘','NAT31':'天文跟踪架分体环','NAT40':'赤经电机安装座','NVU320':'Orange Pi 安装架','NUM82':'Ultimaker 1942-J','NVU431':'Spider 接线支架','NUM67':'Ultimaker 1776-B','NVU336':'线轴托架组件','NVU303':'C92X 摄像头安装组件','NVU14':'PanelDue 4.3 壳体组件','NFC321':'旋转编码器','NAF335':'磁吸连接器','NAT25':'跟踪架校准组件','NMJ53':'S6B 插座组件'}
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
allpdf=[];localpdf=[];machpdf=[];gains=[];heights=[];data=[];original=[];images=[];faults=[];registers={};stations=[];trace={};stationfaults=[];coordpdf=[]
dims=edges=sample=tiny=zones=0
damaged=read(work/'cases159.json')
for k,label in names.items():
    src=work/'master'/k
    detail=next(work/n/k for n in ('fixed','fix','joint') if (work/n/k/'audit.json').exists())
    large=work/'full'/k;sizes=work/'sizes'/k;tiles=work/'tiles'/k
    folder=dest/'cases'/k;folder.mkdir(parents=True,exist_ok=True)
    master=read(src/'status.json');c=read(detail/'audit.json');d=read(detail/'layout.json');a=read(large/'layout.json')
    record=read(work/'samples'/(k+'.json'));meta=read(src/'audit.json');info=read(work/'info'/(k+'.json'))
    assert master['status']=='NATIVE_REVIEW' and c['status']=='REVIEW' and c['source']==record['sha256']==meta['source_sha256']
    assert record['sha256']==sha(work/'samples'/(k+'.step'))
    assert len(a['pages'])==2 and len(c['pages'])==2
    pages=[];pre=read(src/'readability.json')
    tiny+=pre['summary']['small_views']
    fault=read(work/'faults'/k/'fault.json');assert fault['rejection'].startswith('B158_LENGTH_2_')
    faults.append(fault)
    audit=dict(master=meta,index=c,layout=d,full=a,reading=pre,physical=fault)
    parts=[(src,'master',len(master['pages'])),(detail,'B',2),(large,'D',2)]
    if info['solids']==1:
        audit['machining']=read(sizes/'audit.json')
        copy(sizes/'1/machining159.json',folder/'machining159.json')
        reg=read(folder/'machining159.json')
        assert reg['sha256']==c['source'] and len(reg['faces'])==info['faces']
        assert reg['shown']==len(reg['features'])==audit['machining']['printed']
        registers[k]=reg
        parts.append((sizes,'M',audit['machining']['pages']))
        face=work/'face'/k;coord=work/('retry' if k=='NFC163' else 'maps')/k
        audit['surfaces']=read(face/'audit.json')
        audit['stations']=read(coord/'final.json')
        proof=read(face/'1/face160.json')
        assert proof['original_ids']==reg['review_faces'] and proof['sha256']==reg['sha256']
        assert proof['original_pending']==audit['surfaces']['faces']
        assert audit['stations']['status']=='REVIEW'
        copy(face/'1/face160.json',folder/'face160.json')
        copy(coord/'final.json',folder/'stations.json')
        if k=='NAT31':copy(work/'dim/nat31-diagnostic.json',folder/'nat31-diagnostic.json')
        ss=work/'stationfault'/k
        stationfaults.append(dict(id=k,native=read(ss/'native.json'),memory=read(ss/'memory.json')))
        stations.append(audit['stations'])
        trace[k]=audit['surfaces']
        sites={v['face']:v for v in audit['surfaces']['rows']}
        for r in proof['faces']:
            summary={t:r.get(t) for t in ['face','kind','axis','axis_ref','angle_deg','sweep_deg','size_mm','end_stations_mm','end_radii_mm','basis','run_mm','perimeter_mm','reason']}
            summary['proof']=sites[r['face']]
            reg['faces'][r['face']-1]['support']=summary
        parts.extend([(face,'F',audit['surfaces']['pages']),(coord,'S',len(audit['stations']['pages']))])
    if a['status']=='NEEDS_DETAIL':
        cov=read(tiles/'coverage.json')
        assert set(cov['views'])=={v for p in large.glob('*/requires_detail.json') for v in read(p)['views']}
        audit['continuations']=cov
        parts.append((tiles,'T',len(cov['pages'])))
    else:assert a['status']=='REVIEW'
    for source,mode,count in parts:
        for j in range(1,count+1):
            page=source/str(j);e=read(page/'proof.json');checks=read(page/'checks.json');n=page/'native'
            rd=pre['pages'][j-1] if mode=='master' else read(page/'readability.json')
            assert not set(rd['flags'])-({'ENLARGE'} if mode in ('master','D') else set())
            heights.extend(t['min_mm'] for t in (rd['dimensions'],rd['labels'],rd['table']) if t['count'])
            assert not checks['native']['plot']['failures']
            sample+=checks['native']['plot']['visible_samples'];dims+=checks['native']['dimensions'];edges+=checks['native']['total']
            for suffix,tag in [('dwg','dwg_hash'),('pdf','pdf_hash'),('dxf','readback_hash')]:
                assert sha(n/('readback.dxf' if suffix=='dxf' else 'sheet.'+suffix))==checks[tag]
            number=len(pages)+1
            assert 'SHEET  '+str(number).zfill(2) in e['text'] and 'REV   1.6.0' in e['text'],(k,mode,j,number)
            dst=folder/str(number)
            for suffix in ['dwg','pdf','png']:copy(n/('sheet.'+suffix),dst/('sheet.'+suffix))
            rows=[v['rows'] for v in read(n/'measured.json') if v['kind']=='TABLE']
            index=['FRONT + A-A','TOP + RIGHT'][j-1] if mode=='D' else ('B'+str(j) if mode=='B' else e['mode'])
            if mode=='T':index='STRIP '+['FRONT','TOP','RIGHT','A-A'][e['notes'][0]['view']]
            p=dict(group=mode,id=number,view=index,dims=checks['native']['dimensions'],paths=checks['native']['total'],tables=rows)
            p['scale']=next(t for t in e['text'] if t.startswith('SOURCE   ')).split('/')[-1].strip()
            pages.append(p)
            title=c['profile']+'   '+k+'   '+label+'   '+str(number)+'   '+index
            allpdf.append((title,dst/'sheet.pdf'))
            if mode=='B':localpdf.append((title,dst/'sheet.pdf'))
            if mode=='S':coordpdf.append((title,dst/'sheet.pdf'))
            if mode in ('M','F','S') or p['view']=='FEATURE DIMENSIONS':machpdf.append((title,dst/'sheet.pdf'))
    gain=d['locator_scale']/d['scale'];gains.append(gain);zones+=len(d['zones'])
    row=dict(id=k,label=label,solids=info['solids'],faces=info['faces'],projection=master['projection'],profile=c['profile'],gain=gain,
             parent=d.get('parent',1),zones=[dict(letter=z['letter'],mode=z['mode'],slot=z['slot'],window=z['window'],leader=z['leader']) for z in d['zones']],
             leg=d['zones'][0].get('leg'),unit=meta['unit'],pages=pages)
    data.append(row);original.append(record)
    write(folder/'checks.json',audit)
stats=dict(samples=len(data),solids=sum(x['solids'] for x in data),assemblies=sum(x['solids']>1 for x in data),
    faces=sum(x['faces'] for x in data),pages=len(allpdf),native_dimensions=dims,paths=edges,print_samples=sample,
    sheet_details=len(localpdf),machining_pages=len(machpdf),windows=zones,breakouts=sum(x['zones'][0]['mode']=='LOCAL CUT' for x in data),
    thin_sheets=sum(q['group']=='T' for x in data for q in x['pages']),small_master=tiny,min_text_mm=min(heights),
    faults=len(faults),in_memory=sum(len(x['errors']) for x in damaged),detail_gain=[min(gains),median(gains),max(gains)],
    part_faces=sum(len(x['faces']) for x in registers.values()),pending_faces=sum(len(x['review_faces']) for x in registers.values()),
    features=sum(len(x['features']) for x in registers.values()),chains=sum(x['chains'] for x in registers.values()),
    slots=sum(x['slots'] for x in registers.values()),printed_rows=sum(x['shown'] for x in registers.values()))
stats.update(station_pages=len(coordpdf),station_rows=sum(q['stations'] for q in stations),
             centres=sum(q['centres'] for q in stations),
             analytic=sum(a['analytic'] for a in trace.values()),sampled=sum(a['sampled'] for a in trace.values()),
             trim_review=sum(a['trim_review'] for a in trace.values()),station_native=len(stationfaults),
             station_memory=sum(a['memory']['detected'] for a in stationfaults),
             row_controls=sum(a['memory']['equivalent'] for a in stationfaults))
print(stats,flush=True)
write(dest/'registers.json',registers)
for filename,entries in [('Station-maps.pdf',coordpdf),('Details-BCD.pdf',localpdf),('Machining.pdf',machpdf),('Mechanical-A3.pdf',allpdf)]:
    w=PdfWriter();target=dest/filename
    for j,(title,file) in enumerate(entries,1):
        w.append(str(file),outline_item=title,import_outline=False);images.append((file,target,j))
    w.write(str(target))
    doc=PdfReader(target)
    assert len(doc.pages)==len(doc.outline)==len(entries)
    assert all(p.get_contents().get_data() for p in doc.pages)
with ThreadPoolExecutor(4) as ex:list(ex.map(compare,images))
stats['compared_pdf_pages']=len(images)
write(dest/'sources.json',original);write(dest/'faults.json',dict(native=faults,memory=damaged,station=stationfaults))
write(dest/'summary.json',stats);write(dest/'catalog.json',data)
print('Verified',len(images),'renders')
