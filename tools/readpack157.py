"""Compile the local review viewer from verified CAD and SW 1.5.7 batches."""
from pathlib import Path
import json,shutil,hashlib,statistics,sys
from pypdf import PdfReader,PdfWriter

def read(f):
    return json.loads(f.read_text('utf-8-sig'))

def copy(src,dst,sha=None):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if sha and hashlib.sha256(src.read_bytes()).hexdigest()!=sha:raise ValueError(src)
    shutil.copyfile(src,dst)

def bind(entries,path,total):
    w=PdfWriter()
    for name,p in entries:
        w.append(str(p),outline_item=name,import_outline=False)
    with path.open('wb') as f:w.write(f)
    doc=PdfReader(path)
    if len(doc.pages)!=total or len(doc.outline)!=len(entries):raise ValueError(path)
    for p in doc.pages:
        if not p.get_contents().get_data():raise ValueError('Empty sheet')

def run(cad,sw,work,dest):
    records=read(work/'read.json')
    if len(records['rows'])!=81 or any(r[3]['flags'] for r in records['rows'] if r[0]=='detail'):
        raise ValueError('Incomplete CAD preflight')
    cv=[];sv=[];cm=[];sm=[];cg=[];sg=[];paths=0;dim_count=0
    for rec in read(cad/'samples.json'):
        k=rec['id'];base=cad/'cases'/k
        dw=work/'issue2'/k
        if not dw.exists():dw=work/'issue1'/k
        layout=read(dw/'layout.json');status=read(base/'status.json')
        if layout['status']!='REVIEW' or layout['approved']:raise ValueError(k)
        case=dict(name=k,profile=rec['profile'],projection=rec['projection'],kind=status['kind'],pages=[])
        folder=dest/'cad'/k
        copy(dw/'layout.json',folder/'layout.json')
        for mode,root,arr in [('detail',dw,layout['pages']),('master',base,status['pages'])]:
            for j,item in enumerate(arr,1):
                f=root/str(j);native=f/'native';out=folder/mode/str(j)
                ck=read(f/'checks.json')
                for suffix in ['dwg','pdf','png']:
                    file='sheet.'+suffix
                    copy(native/file,out/file,ck.get(suffix+'_hash'))
                if mode=='detail':
                    for v in item['views']:
                        cg.append(v['gain']);paths+=v['paths']
                    cm.append((rec['profile']+' / '+k+' D'+str(j)+'  '+', '.join(v['view'] for v in item['views']),out/'sheet.pdf'))
                tables=[v['rows'] for v in read(native/'measured.json') if v['kind']=='TABLE']
                case['pages'].append(dict(mode=mode,index=j,meta=item,tables=tables))
        cv.append(case)
    for sub in sorted((sw/'models').iterdir()):
        if not sub.is_dir():continue
        k=sub.name
        source=work/'swfinal' if k=='OAM189' else sw
        views=[]
        for rev in ['R00','R01','R02']:
            src=source/'models'/k/rev
            f=dest/'sw'/k/rev
            l=read(f/'layout.json');doc=read(src/'views.json')
            copy(src/'sheet.pdf',f/'original.pdf',l['source_sha256'])
            copy(source/'preview'/(k+'-'+rev+'.png'),f/'original.png')
            if k=='OAM189':
                for ext in ('.SLDPRT','.SLDDRW'):copy(src/(k+ext),f/(k+ext))
                copy(sw/'preview'/(k+'-'+rev+'.png'),f/'before.png')
                copy(sw/'models'/k/rev/'sheet.pdf',f/'before.pdf')
            dims=[(''.join(d['txt']).replace('<MOD-DIAM>','Ø').strip()) for v in doc['views'] for d in v['dimensions']]
            dim_count+=len(dims)
            views.append(dict(rev=rev,dimensions=dims))
            sg.extend(g['gain'] for row in l['views'] for g in row)
            sm.append((l['profile']+' / '+k+'   '+rev,f/'reading.pdf'))
        sv.append(dict(name=k,profile=l['profile'],unit=l['unit'],projection=doc['projection'],states=views))
    bind(cm,dest/'CAD-A3.pdf',30)
    bind(sm,dest/'SW-A3.pdf',48)
    def sizes(x):
        return [len(x),round(min(x),3),round(statistics.median(x),3),round(max(x),3)]
    stats=dict(cad=sizes(cg),sw=sizes(sg),cad_paths=paths,sw_dims=dim_count)
    print(stats)
    meta=json.dumps(dict(cad=cv,sw=sv,stats=stats),ensure_ascii=False).replace('<',r'\u003c')
    page=Path(__file__).with_name('reading157.html').read_text('utf8')
    (dest/'index.html').write_text(page.replace('__CATALOG__',meta),'utf8')
    copy(work/'read.json',dest/'readability.json')
    copy(work/'swfinal/validation.json',dest/'OAM189-audit.json')
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
