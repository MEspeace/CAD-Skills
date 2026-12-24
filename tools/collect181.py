"""Local artifacts only. No user libraries, executable dependencies or client transcripts."""
from pathlib import Path
import hashlib,json,subprocess,shutil,sys,zipfile,concurrent.futures
from review190.ledger import read,write,file_hash
h=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def cp(a,b):
    b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
    assert file_hash(a)==file_hash(b)
def archive(folder,file):
    with zipfile.ZipFile(file,'w',zipfile.ZIP_DEFLATED) as z:
        for f in folder.rglob('*'):
            if f.is_file():z.write(f,f.relative_to(folder))
    with zipfile.ZipFile(file) as z:assert z.testzip() is None
def render(pdf):
    subprocess.run(['pdftoppm','-singlefile','-scale-to','1860','-png',str(pdf),str(pdf.with_suffix(''))],check=True,timeout=45,capture_output=True)
renders=[];data=read(h/'metrics.json');cases=data['cases']
for n in ['Drawing-1.8.1-review.pdf','EN-comparison.pdf','EN-tangency.pdf','variants.csv','proofs.json','selection.json']:
    cp(h/'draw'/n,out/n)
cp(h/'geometry/batch4-score.json',out/'registration.json');cp(h/'metrics.json',out/'metrics.json')
items=[]
names=['型材直角接头','十六齿链轮','弯角接线端子','钣金挡块','涡轮风道','电机控制板','链条锚座','电控箱盖板','双耳支架','滚轮总成']
for i in range(0,len(cases),3):
    trio=cases[i:i+3];key=trio[0]['kind'];bad=trio[1];k=bad['id']
    dst=out/'cad'/key
    src=h/'draw/cases'/trio[0]['id']
    cp(src/'model.step',dst/'model.step');cp(src/'contract.json',dst/'contract.json')
    for tag,row in zip(['original','changed','reversed','repaired'],trio+[bad]):
        ident=row['id'];fixed=tag=='repaired'
        n=h/row['repair']['run']/ident/'verified' if fixed else h/'draw/cases'/ident/'native'
        for ext in ['dwg','pdf']:cp(n/('sheet.'+ext),dst/(tag+'.'+ext))
        renders.append(dst/(tag+'.pdf'))
        p=h/'post'/ident if fixed else h/row['set']/ident
        for name in ['evidence.et.json','report.json']:cp(p/name,dst/(tag+'-'+name))
        cp(h/('live-post' if fixed else 'live-sheets')/ident/'result.json',dst/(tag+'-visual.json'))
        if fixed:cp(n.parent/'ticket.json',dst/'rollback.json')
    r=bad['blind'];folder=h/r['run']/k
    cp(folder/'ticket.json',dst/'inferred.json')
    if r['verified']:cp(folder/'verified/sheet.dwg',dst/'only-geometry.dwg')
    items.append(dict(title=names[i//3],rows=trio,regions=read(dst/'changed-report.json')['info']['papers']))
switems=[]
for d,names in [('PairA',['PairP01','Pair']),('AnchorA',['AnchorP01','Anchor']),('Public210Placed',['GVC210P01']),('Public307Placed',['GVC307P01'])]:
    src=h/'sw'/d;dst=out/'solidworks'/d
    for f in src.iterdir():
        if f.suffix.lower() in ('.sldprt','.sldasm','.slddrw','.step','.dxf','.pdf','.json') and not f.name.startswith('~'):cp(f,dst/f.name)
    for m in names:
        path=h/('sw210b' if m=='GVC210P01' else 'sw307b' if m=='GVC307P01' else 'sw-journal')/m
        for f in ['report.json','evidence.et.json']:cp(path/f,dst/(m+'-'+f))
        cp(h/('live-'+path.parent.name)/m/'result.json',dst/(m+'-visual.json'))
        renders.append(dst/(m+'.pdf'))
        ext='.SLDPRT' if (dst/(m+'.SLDPRT')).exists() else '.SLDASM'
        switems.append(dict(group=d,name=m,ext=ext,alerts=len(read(path/'report.json')['flags']),checks=read(path/'report.json')['counts']))
for n in ['et','et307']:
    for f in (h/'sw'/n).glob('*.et.json'):cp(f,out/'solidworks/ET'/f.name)
for t in ['negative.json','et-negative.json']:cp(h/'sw/probe'/t,out/'solidworks'/t)
d=out/'external'
for label in ['R00','R02','R04','R010','R22912']:
    p=h/'foreign'/label
    cp(p/'clean/sheet.pdf',d/(label+'-diagnostic.pdf'))
    if (p/'source.dwg').exists():cp(p/'source.dwg',d/(label+'-source.dwg'))
    for mode,run in [('duplicate','foreignagain' if label=='R02' else 'foreignfix'),('removed','foreignprior')]:
        if not (p/mode/'sheet.dwg').is_file():continue
        cp(p/mode/'sheet.dwg',d/(label+'-'+mode+'.dwg'))
        f=h/run/label
        cp(f/'ticket.json',d/(label+'-'+mode+'.json'))
        if (f/'verified/sheet.dwg').exists():cp(f/'verified/sheet.dwg',d/(label+'-'+mode+'-patched.dwg'))
for tag,src in [('wind-early','7227103D3'),('jp-early','8A2CD8361'),('panel-early','2C46BB7FA')]:
    cp(h/'draw/cases'/src/'native/sheet.pdf',out/'stress'/(tag+'.pdf'))
for n in ['210','307']:cp(h/'sw'/('Public210' if n=='210' else 'Public307fine')/('GVC'+n+'P01.pdf'),out/'stress'/('sw-'+n+'-early.pdf'))
write(out/'index.json',dict(cases=items,sw=switems,stats=data['stats'],usage=data['usage']))
with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(render,renders))
archive(out/'solidworks',out.parent/'SolidWorks-1.8.1-local-models.zip')
archive(out/'cad',out.parent/'CAD-1.8.1-local-drawings.zip')
print(len(items),len(switems),len(renders),len(list(out.rglob('*.dwg'))))
