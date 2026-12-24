"""Build the offline reading room from the rechecked 1.6.1 local corpus. Requires pypdf."""
from pathlib import Path
import sys,json,shutil,hashlib,subprocess,tempfile
from pypdf import PdfReader,PdfWriter
from collections import Counter

def get(p):return json.loads(p.read_text('utf8'))
def put(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=1),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def refresh(out):
    (out/'index.html').write_text(Path(__file__).with_name('room161.html').read_text('utf8').replace('/*CATALOG*/',json.dumps(get(out/'catalog.json'),ensure_ascii=False).replace('<','\\u003c')),'utf8')
    (out/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'),'utf8')


def pack(h,out):
    old=out.parent/'Mechanical-160';t=h.parent/'1.6.0'
    prior={z['id']:z['label'] for z in get(old/'catalog.json')}
    prior.update(NVC225='电子舱分体底板')
    codes={'datum':'共用基准','pitch':'连续节距','span':'指定孔距'}
    allcases=[];counts=Counter();pdf=PdfWriter();originals=[]
    entries=get(h/'final.json')
    order=['NVU320','NAT40','NFC163','NAT31','NVU431','NUM67','NUM82','NVC225','NVU336','NVU303','NFC321','NAT25','NVU14','NMJ53','NAF335']
    def score(q):
        if q['group']=='planes':return 19 if q['id']=='NAT40' else 20
        if q['group']=='contrast':return 16+list(codes).index(q['id'])
        return order.index(q['id'])
    for x in sorted(entries,key=score):
        k=x['id'];group=x['group'];a=x['audit'];extra=group=='planes'
        r=h/group/k;key='NVU320' if k in codes else k
        base=key if group in ('revision','pilot') else k+'-'+group
        sub=out/'cases'/base;sub.mkdir(parents=True,exist_ok=True)
        if not extra:l=get(r/'layout.json')
        else:l=get(r/'face.json')
        st=get(((t/'master') if group!='pilot' else h/'chain/pilot')/key/'status.json')
        title=prior[key]
        if group=='contrast':title='标法对比 · '+codes[k]
        elif extra:title=('斜面真形' if k=='NAT40' else '局部面形')+' · F'+str(a['face'])
        z=dict(key=key,id=base,title=title,profile=st['profile'],projection=st['projection'],bodies=st['solids'],
               faces=st['faces'],group=group,pages=[],source=st['source_sha256'])
        if extra:
            a=get(r/'audit.json');z.update(why=a['kind'],error=a['max_error_mm'],span=a['spans_mm'])
        else:
            z.update(why=l['reason'],load=l['visibility'],zones=[d['mode'] for d in l['zones']],
                     parent=l['parent'],reading=a['reading'],mode=[v['proposal']['mode'] for v in l['chains']],
                     deferred=sum(len(v['deferred_stations']) for v in l['chains']))
        if group=='revision':
            z['fault']=get(h/'faults'/k/'test.json')
            assert z['fault']['control'] and z['fault']['blocked']
            counts['faults']+=1
        put(sub/'audit.json',a);put(sub/'decision.json',l)
        places=[r/'1']
        if not extra:
            if z['zones']:places.append(r/'2')
            places.extend(r/'reading'/str(i+1) for i in range(len(a['reading'])))
        for i,p in enumerate(places):
            q=get(p/'proof.json');n=p/'native';ck=get(p/'checks.json');page=ck['native']
            basename=str(i+1)
            if i==0:label='面边界' if extra else '主图'
            elif p.parent.name=='reading':
                row=z['reading'][int(p.name)-1]
                label=['正视','俯视','右视'][row['view']]+('放大' if row['strips']==1 else str(row['strips'])+' 段')
            else:label='局部 '+('B · C' if len(z['zones'])>1 else 'B')
            for e,file,field in [('pdf','sheet.pdf','pdf_hash'),('dwg','sheet.dwg','dwg_hash'),('dxf','readback.dxf','readback_hash'),('png','sheet.png',None)]:
                if field:assert sha(n/file)==ck[field]
                shutil.copyfile(n/file,sub/(basename+'.'+e))
            pdf.append(str(n/'sheet.pdf'),outline_item=base+' / '+basename)
            originals.append(n/'sheet.pdf')
            checks=page['plot'];assert not checks['failures'] and not page['boxes']['intersections']
            counts['pages']+=1;counts['dimensions']+=page['dimensions'];counts['printed']+=checks['visible_samples']
            count=sum(row['count'] for row in page['geometry']['layers'].values()) if 'geometry' in page else sum(len(v['paths'])+len(v['hidden']) for v in q['views'])
            counts['paths']+=count
            scale=q['scale']
            def xy(v):return [round(v[0]/scale,4),round(297-v[1]/scale,4)]
            dims=[]
            for d in q['dimensions']:
                first,second=map(xy,d['points']);b=xy(d['base']);axis=d['axis'];mid=b.copy()
                mid[axis]=(first[axis]+second[axis])/2
                ends=[first.copy(),second.copy()]
                for e in ends:e[1-axis]=b[1-axis]
                dims.append(dict(role=d.get('role'),axis=axis,mm=d['mm'],p=[first,*ends,second],mid=mid,view=d['view']))
            z['pages'].append(dict(link='cases/'+base+'/'+basename,label=label,number=len(originals),unit=q['unit'],
                              scale=scale,dims=dims,paths=count,printed=checks['visible_samples']))
        allcases.append(z)
    bundle=out/'Mechanical-A3.pdf'
    with bundle.open('wb') as stream:pdf.write(stream)
    pdf.close()
    saved=PdfReader(bundle)
    assert len(originals)==len(saved.pages)
    for p,source_pdf in zip(saved.pages,originals):
        b=PdfReader(source_pdf).pages[0]
        assert list(p.mediabox)==list(b.mediabox) and p.get_contents().get_data()==b.get_contents().get_data()
    # Cross-check actual rendered assembly after merging, including fonts and XObjects.
    with tempfile.TemporaryDirectory() as tmp:
        def ink(p,index):
            target=str(Path(tmp)/'proof')
            subprocess.run(['pdftoppm','-gray','-f',str(index),'-l',str(index),'-scale-to','1440','-singlefile',str(p),target],capture_output=True,check=True)
            return sha(Path(target+'.pgm'))
        for i,original in enumerate(originals,1):assert ink(original,1)==ink(bundle,i)
    put(out/'catalog.json',dict(cases=allcases,counts=dict(counts)))
    put(out/'sources.json',get(old/'sources.json')+[get(t/'samples/NVC225.json')])
    print(counts,flush=True)


if __name__=='__main__':
    h,out=map(Path,sys.argv[1:3])
    if '--refresh' not in sys.argv:pack(h,out)
    if Path(__file__).with_name('room161.html').exists():refresh(out)
