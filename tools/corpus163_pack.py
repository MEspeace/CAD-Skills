"""Build an offline mechanical drawing comparison gallery from native, verified corpus runs."""
from pathlib import Path
import json,hashlib,shutil,argparse,os
from corpus163 import read,save,PROJECT,CASES,NAMES
LABELS={
'XVC358':'后部线束导向架','XAT61':'20° 左滚轮架','XAT12':'2020 型材转接块','XFC237':'四位接线端子',
'XVU31':'双灯安装座','XVU160':'三排接线座支架','XAT43':'分体环','XAF149':'Arcade Bonnet 模块',
'XVU473':'丝杠安装座','XUM113':'Ultimaker 1997-F','XVU157':'双位接线座支架','XMJ28':'三针插接件',
'XAT10':'水平仪支架','XVU29':'导轨接线座支架'}
MODES={'OFFSET SECTION':'三视图与阶梯剖视','BODY REGISTER':'实体清单','FEATURE DIMENSIONS':'特征尺寸',
       'SURFACE SAMPLES':'曲面与斜面采样','VIEW DETAIL':'放大'}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def put(src,dst,expected=None):
    # Deliver only the final, checked files. Rejected candidates remain in the local run folder.
    sig=digest(src)
    if expected is not None and sig!=expected:raise ValueError('Source changed '+str(src))
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists() or digest(dst)!=sig:shutil.copyfile(src,dst)
    if digest(dst)!=sig:raise ValueError('Bad copy '+str(dst))
def page(out,loc,k,stem,name,detail=False,fault=None):
    ck=read(loc/'checks.json') if not fault else {'dwg_hash':fault['hash']}
    if fault:
        if digest(loc/'native/sheet.dwg')!=ck['dwg_hash']:raise ValueError('Changed fault '+k)
        testpath=Path(os.path.relpath(loc/'native',out)).as_posix()
        return dict(name=name,prefix=testpath+'/sheet',dxf=testpath+'/readback.dxf',detail=False,fault=True)
    prefix=k+'/'+stem
    for ext,key in (('dwg','dwg_hash'),('pdf','pdf_hash'),('dxf','readback_hash'),('png',None)):
        put(loc/'native'/('readback.dxf' if ext=='dxf' else 'sheet.'+ext),out/(prefix+'.'+ext),ck.get(key))
    return dict(name=name,prefix=prefix,detail=detail,fault=bool(fault))
def prior(h,k):
    m=h/'master'/k/'1'
    proof=read(m/'proof.json')
    holes=sum(len(z['holes']) for v in proof['views'] for z in v['rings'])
    doc=dict(label=k,page=1,kind='master',holes=holes)
    ck=read(m/'checks.json')
    if digest(m/'native/sheet.pdf')!=ck['pdf_hash'] or digest(m/'native/readback.dxf')!=ck['readback_hash']:
        raise ValueError('Initial master changed '+k)
    if holes:
        from print163 import voids
        import ezdxf
        try:doc['checks']=voids(ezdxf.readfile(m/'native/readback.dxf'),m/'native/sheet.pdf')
        except ValueError as exc:
            if not str(exc).startswith('VOID_INK'):raise
            doc['error']=str(exc)
    return doc

def report(h,out,k,reg,before):
    original=h
    if before['holes']:
        h=h/'fixed'
    m=h/'master'/k
    status=read(m/'status.json')
    if status['status']!='NATIVE_REVIEW' or status['profile']!=reg+'-M':raise ValueError(k)
    audit=read(m/'audit.json');src=read(original/'samples'/(k+'.json'));info=read(original/'info'/(k+'.json'))
    if not digest(h/'samples'/(k+'.step'))==src['sha256']==status['source_sha256']==audit['source_sha256']:raise ValueError('Stale '+k)
    void=read(m/'voids.json') if before['holes'] else None
    if void and (void['current_sha256']!=digest(m/'1/native/sheet.dwg') or void['parent_sha256']!=digest(original/'master'/k/'1/native/sheet.dwg')):raise ValueError('Hatch link '+k)
    if void and len(void['checks'])<before['holes']:
        from corpus163 import narrow_void
        void['narrow_before']=[narrow_void(original/'master'/k/'1/native',i) for i in range(before['holes'])]
        void['narrow_after']=[narrow_void(m/'1/native',i) for i in range(before['holes'])]
        if any(a['valid']<30 or a['dark']>2 for a in void['narrow_after']):raise ValueError('Narrow void '+k)
    pages=[]
    nums={}
    for p in status['pages']:
        n=nums[p['mode']]=nums.get(p['mode'],0)+1
        pages.append(page(out,m/str(p['page']),k,'P%02d'%p['page'],MODES[p['mode']]+(' '+str(n) if n>1 else '')))
    tiny=read(m/'readability.json')['pages'][0]['tiny_views']
    helped=[];detail_dims=0;detail_ink=0
    d=h/'details'/k;extra=None
    if (d/'result.json').exists():
        extra=read(d/'result.json')
        for i,p in enumerate(extra['pages'],1):
            if p['master_sha256']!=digest(m/'1/native/sheet.dwg'):raise ValueError('Detail/master mismatch '+k)
            if 4 in p['ids'] and void:
                import ezdxf
                from print163 import voids
                loc=d/str(i)/'native'
                p['void_pixels']=voids(ezdxf.readfile(loc/'readback.dxf'),loc/'sheet.pdf')
            nums='/'.join('0'+str(x) for x in p['ids'])
            pages.append(page(out,d/str(i),k,'D%02d'%i,'视图 '+nums+' 放大',True))
            detail_dims+=p['dimensions'];detail_ink+=p['printed_samples']
            if not p['readability']['flags']:helped.extend(p['ids'])
    strip=h/'strip'/k;micro=h/'micro'/k
    if (strip/'coverage.json').exists():
        records=read(strip/'coverage.json')
        for i,p in enumerate(records['pages'],1):
            loc=strip/str(i)
            ck=read(loc/'checks.json')['native']
            if read(loc/'readability.json')['flags']:raise ValueError('Strip legibility '+k)
            proof=read(loc/'proof.json')
            if proof['source']!=src['sha256']:raise ValueError('Strip source '+k)
            j=p['view']+1
            pages.append(page(out,loc,k,'S%02d'%i,'视图 0'+str(j)+' 分段',True))
            detail_dims+=ck['dimensions'];detail_ink+=ck['plot']['visible_samples']
            extra['pages'].append(dict(**p,void_pixels=ck.get('void_checks',[])))
            helped.append(j)
    if (micro/'result.json').exists():
        p=read(micro/'result.json')
        if p['master_sha256']!=digest(m/'1/native/sheet.dwg') or read(micro/'readability.json')['flags']:raise ValueError('Micro detail '+k)
        pages.append(page(out,micro,k,'M01','右视图 20:1',True))
        detail_ink+=p['printed_samples'];detail_dims+=p['dimensions']
        extra['pages'].append(p);helped.append(3)
    unserved=sorted(set(tiny)-set(helped))
    f=h/'faults'/k;fault=None
    if (f/'result.json').exists():
        fault=read(f/'result.json');fault['label']=NAMES[fault['kind']]
        if fault['control']!=digest(m/'1/native/sheet.dwg'):raise ValueError('Fault/master mismatch '+k)
        if fault['control']==fault['hash']:raise ValueError('Unchanged fault '+k)
        pages.append(page(out,f,k,'FAULT','故障对照',fault=fault))
    replay=read(h/'replays'/(k+'.json')) if (h/'replays'/(k+'.json')).exists() else []
    stats=dict(faults=0,miss=0,control=0,fp=0,skip=0)
    for item in replay:
        if item.get('skip'):stats['skip']+=1;continue
        if item['expected']:
            stats['faults']+=1;stats['miss']+=int(not item['issue'])
        else:
            stats['control']+=1;stats['fp']+=int(bool(item['issue']))
    save(out/k/'evidence.json',dict(source=src,status=status,audit=audit,route=read(m/'route.json'),detail=extra,prior_voids=before,voids=void,
        replay=replay,fault=fault,summary=stats,approved=False))
    gaps=[(v['missing_mm'],v['extra_mm']) for v in audit['views']]
    section=audit['section']
    return dict(key=k,name=LABELS[k],reg=reg,profile=status['profile'],angle='第一角' if status['projection']=='first' else '第三角',
        unit=audit['unit'],faces=status['faces'],bodies=status['solids'],cut=section['cut_bodies'],dims=audit['native_dimensions'],
        detail_dims=detail_dims,detail_ink=detail_ink,ink=audit['print_samples'],paths=sum(audit['actual_paths']),
        gaps=gaps,cuts=[section[x] for x in ['cut_gap_mm','rear_gap_mm','extra_gap_mm']],tol=section['tolerance_mm'],
        pages=pages,stats=stats,source=src,oblique=len(info['oblique']),planes=len(info['slopes']),
        tiny=tiny,pending=unserved,fault=fault,voids=void)
def build(h,out,partial):
    cases=[];out.mkdir(parents=True,exist_ok=True)
    for reg,pair in CASES.items():
        for k in pair:
            before=prior(h,k)
            root=h/'fixed' if before['holes'] else h
            if partial and not (root/'master'/k/'status.json').exists():continue
            cases.append(report(h,out,k,reg,before))
    if len({c['source']['sha256'] for c in cases})!=len(cases):raise ValueError('Repeated STEP')
    for c in cases:
        if c['stats']['faults']+c['stats']['control']+c['stats']['skip']!=9 and not partial:raise ValueError('Incomplete replay '+c['key'])
    stats={k:sum(c[k] for c in cases) for k in ['dims','detail_dims','ink','detail_ink','faces','bodies','cut','paths','planes','oblique']}
    stats.update({k:sum(c['stats'][k] for c in cases) for k in ['faults','miss','control','fp','skip']})
    stats.update({k:sum(len(c[k]) for c in cases) for k in ['tiny','pending']})
    f=[c['fault'] for c in cases if c['fault']]
    stats.update(sheets=sum(1 for c in cases for p in c['pages'] if not p['fault'] and not p['detail']),
        details=sum(1 for c in cases for p in c['pages'] if p['detail']),native_faults=len(f),
        native_detected=sum(bool(d['transport']) for d in f),step_detected=sum(bool(d['step']) for d in f))
    save(out/'summary.json',dict(stats=stats,cases=cases,approved=False))
    save(out/'sources.json',[c['source'] for c in cases])
    page_data=json.dumps([cases,stats],ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    (out/'index.html').write_text(TEMPLATE.replace('__DATA__',page_data),'utf8')
    print(json.dumps(stats))
TEMPLATE="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>机械图样核对台 · 1.6.3</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f3f5;color:#172e3a;font:14px/1.5 "Segoe UI","Microsoft Yahei",sans-serif}h1,h2,h3,p{margin:0}h1{font-size:22px;font-weight:600;letter-spacing:.03em}h2{font-size:18px}h3{font-size:15px}header{background:#112c3b;color:#fff;padding:19px max(3vw,14px);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header p{font:12px/1.8 Consolas,monospace;color:#b9d3da;letter-spacing:.04em}
a{color:#015c69;text-decoration:underline;text-underline-offset:3px}
main{width:min(94%,1700px);margin:16px auto 32px}
#meters{display:flex;gap:clamp(12px,2.7vw,44px);font-size:12px;color:#cbdee6}#meters b{display:block;color:white;font-size:19px}
nav,.row,footer{display:flex;gap:7px;flex-wrap:wrap;align-items:center}
nav{margin:0 0 12px}button{background:white;font:inherit;color:inherit;padding:7px 12px;cursor:pointer;border-radius:4px;border:1px solid #cbd6dc}button:hover{border-color:#086775}button[aria-pressed=true]{background:#076374;color:white;border-color:#076374}
button.bad{color:#8f3226;border:1px solid #b57863}button.bad[aria-pressed=true]{color:white;background:#913a29}
section{display:grid;grid-template-columns:minmax(0,1fr) minmax(264px,23%);gap:14px;align-items:start}article,aside{min-width:0;background:white;border:1px solid #d4dfe4;border-radius:8px;padding:14px}
aside{display:grid;gap:14px;overflow-wrap:anywhere}aside p,small,footer{color:#4c6675;font-size:13px}.hint{color:#385462;font-size:13px}.flag{background:#fff2df;border-left:3px solid #bd7533;padding:8px;color:#713713}.ok{background:#e5f5f1;padding:8px;color:#075c51}
#switch{margin:8px 0 10px}#switch button{padding:5px 9px;font-size:13px}.spaced{justify-content:space-between}
#panel{overflow:auto;cursor:zoom-in;width:100%;border:1px solid #cad7dc;max-height:78vh;background:#fafafa}#panel img{display:block;width:100%;height:auto}#panel.full{cursor:zoom-out}#panel.full img{width:max(165%,1350px)}
#links{margin-top:11px;gap:16px}dl{margin:4px 0;font-size:13px}dl div{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid #ebeff1;padding:5px 0}dd{margin:0;font-weight:600;color:#125b69}
footer{margin-top:12px}.report{font:12px/1.5 Consolas,monospace;color:#932719;overflow-wrap:anywhere}
@media(max-width:930px){section{display:block}aside{margin-top:10px;grid-template-columns:repeat(auto-fit,minmax(min(248px,100%),1fr))}article,aside{padding:10px}button{padding:6px 9px}#meters{width:100%;justify-content:space-between}#meters b{font-size:16px}}@media(max-width:430px){h1{font-size:19px}#meters{gap:4px}#meters div{font-size:11px}nav{gap:4px}nav button{padding:5px 6px}#links{gap:10px}}
</style>
<header><div><h1>机械图样核对台</h1><p>MECHANICAL STUDIO &nbsp; / &nbsp; 1.6.3 LOCAL</p></div><div id="meters"></div></header>
<main><nav id="regions"></nav><section><article>
<div class="row spaced"><h2 id="title"></h2><div id="models" class="row"></div></div>
<nav id="switch"></nav>
<div id="panel" tabindex="0" role="button" aria-label="切换图纸放大"><img id="sheet" alt="原生 PDF 图纸预览"></div>
<div id="links" class="row"></div></article><aside id="facts"></aside></section>
<footer>仅供审阅。底稿引擎沿用 1.6.0，图签保留原版本。本轮独立验证记录归入 1.6.3。<a href="summary.json">全量核对</a><a href="sources.json">来源与摘要</a></footer>
</main><script>
const [cases,totals]=__DATA__, el=id=>document.getElementById(id)
let active=0,sheet=0
const meter=(t,n)=>'<div><b>'+n+'</b>'+t+'</div>'
const field=(t,n)=>'<div><dt>'+t+'</dt><dd>'+n+'</dd></div>'
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
el('meters').innerHTML=meter('STEP 样件',cases.length)+meter('底稿页',totals.sheets)+meter('放大页',totals.details)+meter('故障 DWG',totals.native_faults)+meter('原生尺寸',totals.dims+totals.detail_dims)
function buttons(id,items,choose){
 const parent=el(id);parent.replaceChildren()
 items.forEach(([text,pressed,index,bad])=>{let b=document.createElement('button');b.textContent=text;b.setAttribute('aria-pressed',pressed);if(bad)b.className='bad';b.onclick=()=>choose(index);parent.appendChild(b)})
}
function display(i,n=0){
 active=i;sheet=n;const c=cases[i],p=c.pages[n],f=c.fault,s=c.stats
 buttons('regions',[...new Set(cases.map(x=>x.reg))].map(reg=>[reg+'-M',c.reg===reg,cases.findIndex(x=>x.reg===reg)]),j=>display(j))
 buttons('models',cases.map((x,j)=>[x.bodies===1?'单件':'多实体',j===i,j]).filter(a=>cases[a[2]].reg===c.reg),j=>display(j))
 buttons('switch',c.pages.map((x,j)=>[x.name,n===j,j,x.fault]),j=>display(active,j))
 el('title').textContent=c.name+' · '+c.key
 el('panel').classList.remove('full')
 el('sheet').src=p.prefix+'.png';el('sheet').alt=c.key+' '+p.name
 el('links').innerHTML=['DWG','DXF','PDF','PNG'].map(t=>'<a target="_blank" href="'+(p.dxf&&t==='DXF'?p.dxf:p.prefix+'.'+t.toLowerCase())+'">'+t+'</a>').join('')+'<small>点击图纸放大，再点还原</small>'
 let card='<div><h3>'+c.profile+' · '+c.angle+' · '+(c.unit==='mm'?'毫米':'英寸')+'</h3><dl>'+field('实体 / 拓扑面',c.bodies+' / '+c.faces)+field('斜面 / 斜向圆柱面',c.planes+' / '+c.oblique)+field('剖到的实体',c.cut)+field('可见与剖视路径',c.paths)+field('底稿尺寸 / 放大尺寸',c.dims+' / '+c.detail_dims)+field('打印线迹采样',c.ink+c.detail_ink)+'</dl></div>'
 card+='<div><h3>独立几何核对</h3><dl>'+field('比对阈值',c.tol+' mm')+field('三视图最大缺口 / 多画',Math.max(...c.gaps.map(g=>g[0])).toFixed(3)+' / '+Math.max(...c.gaps.map(g=>g[1])).toFixed(3)+' mm')+field('剖切 / 后方缺口',c.cuts[0].toFixed(3)+' / '+c.cuts[1].toFixed(3)+' mm')+'</dl><p class="'+(c.pending.length?'flag':'ok')+'">'+(c.pending.length?'仍需放大视图 '+c.pending.join('、'):c.tiny.length?'已放大 '+c.tiny.length+' 个偏小视图':'主图视图幅面核对通过')+'</p></div>'
 if(c.voids)card+='<p class="hint">剖面内环已重建。'+(c.voids.narrow_after?'内环已用 1016 dpi 复查。':'纸上空白区已复查。')+'</p>'
 if(f)card+='<div><h3>'+esc(f.label)+'</h3><p class="hint">故障副本位于 runs。图层 '+esc(f.layer)+' · '+esc(f.entity)+'</p><p class="report">'+esc(f.transport||'逐项核对未识别')+'</p><p>STEP 几何核对'+(f.step?'也已拦截':'未单独识别，需逐项核对')+'</p></div>'
 card+='<div><h3>重开 DXF 后的内存试验</h3><dl>'+field('错误拦截',(s.faults-s.miss)+' / '+s.faults)+field('对照误报',s.fp+' / '+s.control)+'</dl><p>对照包括未修改图和线段反向。另存的故障 DWG 单独计数。</p></div>'
 card+='<div><h3>模型来源</h3><p>'+esc(c.source.repo)+'</p><p>'+esc(c.source.file.split('/').at(-1))+'</p><a href="'+c.key+'/evidence.json">核对记录</a> &nbsp; <a href="'+esc(c.source.url)+'" target="_blank" rel="noreferrer">原始版本</a></div>'
 el('facts').innerHTML=card
}
el('panel').onclick=e=>{const box=el('panel'),rect=el('sheet').getBoundingClientRect(),u=(e.clientX-rect.left)/rect.width,v=(e.clientY-rect.top)/rect.height;if(box.classList.toggle('full')){box.scrollLeft=u*box.scrollWidth-box.clientWidth/2;box.scrollTop=v*box.scrollHeight-box.clientHeight/2}}
el('panel').onkeydown=e=>{if(e.key==='Enter')el('panel').classList.toggle('full')}
display(0)
</script></html>"""
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--root',type=Path,default=PROJECT/'runs/1.6.3/corpus')
    a.add_argument('--out',type=Path,default=PROJECT.parent/'outputs/Corpus-163-local')
    a.add_argument('--partial',action='store_true')
    args=a.parse_args()
    build(args.root,args.out,args.partial)
