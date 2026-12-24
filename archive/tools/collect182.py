"""Local-only review binder. Keep copies, automated findings and held samples visibly distinct."""
from pathlib import Path
import shutil,subprocess,sys,hashlib,zipfile,csv,concurrent.futures as cf,json
from review190.ledger import read,require,file_hash
h=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True);book=h/'checked/draw'
def copy(a,b):
    dst=out/b;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,dst)
    require(file_hash(a)==file_hash(dst),'COPY')
    return dst.relative_to(out).as_posix()
def packed(directory,target):
    dst=out/target
    with zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted((out/directory).rglob('*')):
            if p.is_file():z.write(p,p.relative_to(out).as_posix())
    with zipfile.ZipFile(dst) as z:require(z.testzip() is None,'BAD_ZIP')
    return target
def dump(file,value):
    p=out/file;p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=1),'utf8')
render=[]
def page(directory,dest,caption):
    entry=dict(caption=caption)
    for ext in ('dwg','pdf'):
        entry[ext]=copy(directory/('sheet.'+ext),dest+'/sheet.'+ext)
    if (directory/'readback.dxf').exists():entry['dxf']=copy(directory/'readback.dxf',dest+'/readback.dxf')
    render.append((entry['pdf'],dest+'/sheet'));entry['pic']=dest+'/sheet.png'
    return entry
def rasterize(t):
    a,b=t
    if (out/(b+'.png')).is_file():return
    subprocess.run(['pdftoppm','-singlefile','-scale-to','2300','-png',str(out/a),str(out/b)],check=True,capture_output=True)
def pages():
    stats=read(h/'final-results.json');cad=[];sw=[];field=[]
    names=['耳轴支架','分度轮','密封泵盖组件','交叉油孔凸轮轴','双盘联轴器','测量底座','双导柱滑台','斜置接线端子','控制按钮壳','电池盒总成','曲面外壳','接插件底座']
    descriptions=['主视轮廓缺失 · 图号改写','外周曲线缺失 · 版次改写','俯视隐线缺失 · 尺寸覆写','右视轮廓位移 · 图名改写','主视轮廓重复 · 版次改写','俯视线缩短 0.183 mm · 尺寸覆写','主视隐线缺失 · 图号改写','可见相切线缺失 · 版次改写','曲线路径缺失 · 图名改写','主视隐线缺失 · 尺寸覆写','曲线缺失 · 图号改写','曲线缺失 · 图号改写']
    for i,x in enumerate(stats['cases']):
        a,b,c=x['ids'];phase=h/('dash' if i<5 else 'issue');folder='CAD/'+x['kind'];root=book/'cases'
        record=dict(name=names[i],profile=x['profile'],desc=descriptions[i],ref=x['number'],proof=copy(h/'checked/full'/a/'report.json',folder+'/review.json'),
            step=copy(root/a/'model.step',folder+'/model.step'),repair=x['repair'],size=x['format'],unit=x['unit'],
            alerts=sum(len(t['unresolved']) for t in x['dash']),pages=[])
        copy(root/a/'contract.json',folder+'/contract.json')
        copy(h/'checked/full'/a/'evidence.et.json',folder+'/evidence.et.json')
        copy(h/'checked/full'/a/'visual.json',folder+'/visual.json')
        copy(book/'base'/x['kind']/'projection-log.json',folder+'/projection-log.json')
        copy(phase/'live-sheets'/a/'result.json',folder+'/visual-check.json')
        for key,title,slot in [(a,'基准图','original'),(b,'故意改错','fault'),(c,'反向对照','reverse')]:
            record['pages'].append(page(root/key/'native',folder+'/'+slot,title))
            copy(h/'checked/full'/key/'report.json',folder+'/'+slot+'/review.json')
        if x['repair']:record['pages'].append(page(phase/'repair'/b/'verified',folder+'/restored','已修复'))
        else:
            details=h/'detail-last'/a/'detail-1'
            record['pages'].append(page(details/'native',folder+'/magnified','局部放大'))
            copy(details/'review.json',folder+'/magnified/review.json')
        dump(folder+'/evidence.json',x)
        cad.append(record)
    for unit in ['GVC210','GVC307','PairFinal','AnchorFinal']:
        src=h/'sw'/unit
        for f in src.iterdir():
            if f.is_file() and f.suffix.lower() in ('.sldprt','.sldasm','.slddrw','.step','.pdf','.dxf','.json') and not f.name.startswith('~'):
                copy(f,'SolidWorks/'+unit+'/'+f.name)
        for f in sorted(src.glob('*.SLDDRW')):
            k=f.stem;base='SolidWorks/'+unit+'/';folder='Projection/'+k
            rec=dict(name=k,unit=unit,drawing=base+f.name,step=base+k+'.step',proof=copy(h/'final551'/k/'cases.json',folder+'/cases.json'))
            source=src/(k+'.pdf')
            render.append((base+k+'.pdf',folder+'/source'))
            pdf=copy(source,folder+'/native.pdf')
            legacy=h.parent/'1.9.0/sw'/dict(PairFinal='PairA',AnchorFinal='AnchorA',GVC210='Public210Placed',GVC307='Public307Placed')[unit]
            files=read(h/'final551'/k/'report.json')['files']
            for ext in ('pdf','dxf','step'):require(file_hash(legacy/(k+'.'+ext))==files[ext],'WRONG_LEGACY_EXPORT')
            orig=copy(legacy/(k+'.pdf'),folder+'/original.pdf')
            render.append((orig,folder+'/original'))
            pages=[dict(caption='1.8.1 原图',pdf=orig,pic=folder+'/original.png',dxf=copy(legacy/(k+'.dxf'),folder+'/original.dxf'))]
            copy(legacy/(k+'.step'),folder+'/original.step')
            copy(h/'sw-check'/unit/k/'curve-review.json',base+k+'-curve-review.json')
            copy(h/'sw-check'/unit/k/'normalized.dxf',base+k+'-normalized.dxf')
            copy(h/'final551'/k/'curve-review.json',folder+'/curve-review.json')
            copy(h/'final551'/k/'normalized.dxf',folder+'/normalized.dxf')
            copy(h/'acad-final'/k/'comparison.json',folder+'/comparison.json')
            copy(h/'sw/final-views'/(k+'.json'),'SolidWorks/views/'+k+'.json')
            rec['model']=base+k+('.SLDPRT' if (src/(k+'.SLDPRT')).exists() else '.SLDASM')
            rec['cases']=len(read(h/'final551'/k/'cases.json'))
            rec['warnings']=sum(not q['accepted'] for q in read(h/'final551'/k/'cases.json').values())
            rec['changed']=len(read(h/'final551'/k/'curve-review.json')['changes'])
            pages.append(page(h/'acad-final'/k,folder+'/corrected','椭圆修正副本'))
            pages.append(dict(caption='1.8.2 原生重建',pdf=pdf,pic=folder+'/source.png',dxf=base+k+'.dxf'))
            rec.update(pages=pages);sw.append(rec)
    for f in (h/'sw/et').glob('*.et.json'):copy(f,'SolidWorks/et/'+f.name)
    for q in read(h/'audit-field.json'):
        if q['control']:continue
        k=q['id'];folder='Internal/'+k;original=q['original'];src=read(h/'field'/original/'source.json')
        v=dict(name=src['file'].split('/')[-1],ref=k,repo=src['repo'],repair=q['restored'],n=len(q['removed']),source=original,
               proof=copy(h/'recovered2'/k/'review.json',folder+'/review.json'),pages=[])
        v['pages'].append(page(h/'damaged'/k,folder+'/damaged','仅凭残图'))
        if q['restored']:v['pages'].append(page(h/'recovered2'/k/'recovered',folder+'/restored','恢复副本'))
        v['pages'].append(page(h/'field'/original/'bound',folder+'/reference','留出原图'))
        field.append(v)
    dump('index.json',dict(cad=cad,sw=sw,field=field))
    for file in ['Drawing-1.8.2-review.pdf','variants.csv','proofs.json']:copy(book/file,file)
    for file in ['final-results.json','audit-model-exact.json','metrics.json','audit-field.json','audit-curves.json','previous_print.json']:copy(h/file,'Evidence/'+file)
    dump('Evidence/field-sources.json',{t.parent.name:read(t) for t in (h/'field').glob('W*/source.json')})
    with cf.ThreadPoolExecutor(3) as pool:list(pool.map(rasterize,render))
    print('images',len(render))
    for d in ['CAD','SolidWorks','Projection','Internal']:print(packed(d,d+'-1.8.2-local.zip'))
if __name__=='__main__':pages()
