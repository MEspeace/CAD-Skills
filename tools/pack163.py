"""Offline viewer packer for verified 1.6.3 feature studies."""
import sys,json,shutil,hashlib,subprocess,tempfile
from pathlib import Path
from collections import Counter
from pypdf import PdfReader,PdfWriter

def read(p):return json.loads(p.read_text('utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=1),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
NAMES={'XVU263':'显示器安装支架','XVU473':'丝杠安装座','XAT58':'30° 角座','XVU86':'灯条卡座','XVU442':'显示屏装配体','XAT61':'左滚轮架组件','XVU40':'风道安装件','XAT60':'50° 角座','XVU447':'相机安装座','XAT14':'左滚轮架','XVU46':'双喷头安装座','XAT10':'水平仪支架','XVU469':'支承组件','NAT31':'跟踪架分体环','NUM82':'底板 1942-J'}
def package(h,out):
    pdf=PdfWriter();stats=Counter();entries=[];sources=[];original=[]
    prior={r['id']:r for r in read(out.parent/'Mechanical-162/sources.json')}
    for group in read(h/'replay.json'):
        k=group['id'];dest=out/k;dest.mkdir(parents=True,exist_ok=True)
        book=group['ledger']
        s='legacy' if k in ('NAT31','NUM82') else 'external' if k.startswith('X') else 'mixed'
        if s=='mixed':
            shutil.copyfile(h/'mixed'/(k+'.step'),dest/'model.step')
            shutil.copyfile(h/'mixed'/(k+'.json'),dest/'input.json')
        else:sources.append(read(h/'corpus/samples'/(k+'.json')) if s=='external' else prior[k])
        save(dest/'faces.json',book)
        record=dict(id=k,kind=s,name=NAMES.get(k,'斜孔与直孔'),bodies=book['bodies'],faces=book['total'],counts=book['counts'],pages=[])
        for p in group['pages']:
            case=h/p['folder'];r=p['request'];a=p['audit']
            assert a['status']=='REVIEW' and not a['approved'] and a['source']==book['sha256']
            for folder in ['1']+(['detail'] if 'enlargement' in a else []):
                loc=case/folder;n=loc/'native';ck=read(loc/'checks.json')
                base=str(len(record['pages'])+1).zfill(2);folderid=k+'/'+base
                for ext,file,proof in [('dwg','sheet.dwg','dwg_hash'),('dxf','readback.dxf','readback_hash'),
                           ('pdf','sheet.pdf','pdf_hash'),('png','sheet.png',None)]:
                    if proof:assert sha(n/file)==ck[proof]
                    shutil.copyfile(n/file,dest/(base+'.'+ext))
                pdf.append(str(n/'sheet.pdf'),outline_item=k+' / '+base+' / '+r['target']['id'])
                original.append(n/'sheet.pdf')
                summary=dict(id=folderid,num=len(original),feature=r['target'],profile=r['profile'],large=folder=='detail',
                             paths=a['paths'] if folder=='1' else a['enlargement']['paths'],
                             dimensions=a['dimensions'] if folder=='1' else 0,scale=read(loc/'proof.json')['scale'],
                             samples=ck['native']['plot']['visible_samples'])
                if folder=='1':
                    stats['voids']+=sum(t['usable'] for t in a['voids'])
                    stats['dark']+=sum(t['dark'] for t in a['voids'])
                stats.update(pages=1,dimensions=summary['dimensions'],printed=summary['samples'],paths=summary['paths'])
                save(dest/(base+'.json'),dict(request=r,audit=a,kind=folder))
                record['pages'].append(summary)
        entries.append(record)
    bundle=out/'Sections-A3.pdf'
    with bundle.open('wb') as f:pdf.write(f)
    pdf.close()
    combined=PdfReader(bundle);assert len(original)==len(combined.pages)
    with tempfile.TemporaryDirectory() as tmp:
        def bitmap(p,i):
            cmd=['pdftoppm','-f',str(i),'-l',str(i),'-gray','-scale-to','1440','-singlefile',str(p),str(Path(tmp)/'sample')]
            subprocess.run(cmd,check=True,capture_output=True)
            return sha(Path(tmp)/'sample.pgm')
        for i,p in enumerate(original,1):
            assert combined.pages[i-1].get_contents().get_data()==PdfReader(p).pages[0].get_contents().get_data()
            assert bitmap(p,1)==bitmap(bundle,i)
    faults=[read(h/'nested_controls'/p.parent.name/'test.json' if p.parent.name in ('NAT31_R0','XVU473_A0') else p)
            for p in sorted((h/'faults').glob('*/test.json'))]
    assert len(faults)==10 and all(x['control'] and x['detected'] for x in faults)
    save(out/'faults.json',faults);save(out/'sources.json',sources)
    save(out/'catalog.json',dict(cases=entries,stats=dict(stats)))
    shutil.copyfile(h/'census.json',out/'census.json')
    print(stats,flush=True)


def refresh(out):
    template=Path(__file__).with_name('reader163.html')
    if template.exists():
        data=json.dumps(read(out/'catalog.json'),ensure_ascii=False).replace('<','\\u003c')
        (out/'index.html').write_text(template.read_text('utf8').replace('/*DATA*/',data),'utf8')
    hashes=[sha(p)+'  '+p.relative_to(out).as_posix() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt']
    (out/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n','utf8')

if __name__=='__main__':
    h,out=map(Path,sys.argv[1:3])
    if '--refresh' not in sys.argv:package(h,out)
    refresh(out)
