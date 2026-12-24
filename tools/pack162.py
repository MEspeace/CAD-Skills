"""Package reviewed sheets, native links and offline index. Requires pypdf and Poppler."""
import sys,hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
from collections import Counter
from pypdf import PdfReader,PdfWriter
from cases162 import KEYS,paths,final

def read(p):return json.loads(p.read_text('utf8'))
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=1),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def copy_sheet(folder,where,num):
    p=folder/'native';ck=read(folder/'checks.json')
    for ext,file,proof in [('dwg','sheet.dwg','dwg_hash'),('dxf','readback.dxf','readback_hash'),
                           ('pdf','sheet.pdf','pdf_hash'),('png','sheet.png',None)]:
        if proof:assert sha(p/file)==ck[proof]
        target=where/(num+'.'+ext)
        if not (p/file).exists() and ext=='png':
            subprocess.run(['pdftoppm','-png','-singlefile','-scale-to','2400',str(p/'sheet.pdf'),str(where/num)],capture_output=True,check=True)
        else:shutil.copyfile(p/file,target)
    return read(folder/'proof.json')['scale']


def build(h,out):
    names={z['key']:z['title'] for z in read(out.parent/'Mechanical-161/catalog.json')['cases'] if z['group'] in ('revision','pilot')}
    names.update(TriCN='三向阶孔块 · 公制',TriUS='三向阶孔块 · 英制')
    sequence=['TriCN','TriUS','NVU320','NAT40','NVU431','NFC163','NAT31','NUM67','NUM82','NVC225']
    assert set(sequence)==set(KEYS)
    cases=[];stats=Counter();pdf=PdfWriter();originals=[];page_idx=0
    for k in sequence:
        step,master,reg,base=paths(h,k)
        folder=final(h,k);root=out/k;root.mkdir(exist_ok=True)
        a=read(folder/'audit.json');status=read(master/'status.json');s=a['summary']
        assert a['status']=='REVIEW' and not a['approved'] and sha(step)==a['source']
        save(root/'audit.json',a)
        a.update(key=k,name=names[k],angle=status['projection'],fault=read(h/'faults'/k/'result.json'))
        assert a['fault']['detected']
        if not base:
            shutil.copyfile(step,root/'witness.step')
            shutil.copyfile(step.parent/'spec.json',root/'input.json')
        a['overview']=copy_sheet((base or master)/'1',root,'B')
        a['baseOwners']={}
        if base:
            q=read(base/'1/proof.json');lay=read(base/'layout.json')
            keys=read(master/'route.json')['axes'];u,n=keys
            vertical=next(x for x in 'XYZ' if x not in keys)
            for i,chain in enumerate(lay['chains']):
                letter=vertical if i else u
                for w in chain['witnesses'][1:-1]:
                    point=[(v+o)/q['scale'] for v,o in zip(w,q['views'][0]['origin'])]
                    a['baseOwners'].setdefault(letter,[]).append(dict(point=point,coord=w[i]))
            for pg in a['pages']:
                for centre in pg['centres']:
                    for j,loc in enumerate(centre['locations']):
                        if loc['owner']!='B':continue
                        letter=loc['axis'];sign=1 if pg['right' if j==0 else 'up'].startswith('+') else -1
                        goal=(read(reg)['origin_mm']['XYZ'.index(letter)]+loc['offset'])*sign
                        z=[o for o in a['baseOwners'][letter] if abs(o['coord']-goal)<.00001]
                        assert len(z)==1;loc['point']=z[0]['point']
        for page in a['pages']:
            i=page['page'];loc=folder/str(int(i));page_idx+=1
            page.update(scale=copy_sheet(loc,root,i),number=page_idx)
            pdf.append(str(root/(i+'.pdf')),outline_item=k+' / '+i+' / '+page['axis'])
            originals.append(root/(i+'.pdf'))
        stats.update({n:j for n,j in s.items() if isinstance(j,int)})
        stats.update(printed=a['printed'],pages=len(a['pages']),resolved=len(s['previous']))
        cases.append(a)
    assert stats['resolved']==21 and stats['pages']==27
    book=out/'Hole-locations-A3.pdf'
    with book.open('wb') as f:pdf.write(f)
    pdf.close();combined=PdfReader(book)
    assert len(originals)==len(combined.pages)
    with tempfile.TemporaryDirectory() as tmp:
        def ink(path,i):
            command=['pdftoppm','-f',str(i),'-l',str(i),'-gray','-scale-to','1440','-singlefile',str(path),str(Path(tmp)/'ink')]
            subprocess.run(command,check=True,capture_output=True)
            return sha(Path(tmp)/'ink.pgm')
        for i,p in enumerate(originals,1):
            assert combined.pages[i-1].get_contents().get_data()==PdfReader(p).pages[0].get_contents().get_data()
            assert ink(p,1)==ink(book,i)
    save(out/'catalog.json',dict(cases=cases,stats=dict(stats)))
    save(out/'sweep.json',read(h/'sweep.json'))
    old=read(out.parent/'Mechanical-161/sources.json')
    save(out/'sources.json',[x for x in old if x['id'] in KEYS])
    print(stats)


def refresh(out):
    template=Path(__file__).with_name('holes162.html')
    if template.is_file():
        data=json.dumps(read(out/'catalog.json'),ensure_ascii=False).replace('<','\\u003c')
        (out/'index.html').write_text(template.read_text('utf8').replace('/*DATA*/',data),'utf8')
    hashes=[sha(p)+'  '+p.relative_to(out).as_posix() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt']
    (out/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n','utf8')


if __name__=='__main__':
    h,out=map(Path,sys.argv[1:3])
    if '--refresh' not in sys.argv:build(h,out)
    refresh(out)
