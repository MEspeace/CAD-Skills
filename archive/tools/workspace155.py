"""Generate a clickable local home page. Read known project folders, never move linked files."""
from pathlib import Path
from html import escape
from urllib.parse import quote
import json
from requirements155 import ROOT,require
base=ROOT.parent
def link(rel,label,kind=''):
    target=base/rel
    if not target.exists():return ''
    return f'<a class="{kind}" href="{quote(rel,safe="/-_.")}">{escape(label)}</a>'
def render():
    dest=base/'机械工作台.html'
    sign='<!doctype html><!-- mechanical-studio-local -->'
    require(not dest.exists() or dest.read_text('utf8').startswith(sign),'PROTECTED_FILE')
    inv=json.loads((ROOT/'local/inventory.json').read_text('utf8'))
    r='outputs/Mechanical-155/'
    a=json.loads((base/r/'validation.json').read_text('utf8'))['totals']
    rows=json.loads((base/r/'QA/results.json').read_text('utf8'))
    nav=''.join(link(path,name,'tab') for path,name in [
        ('MechanicalStudio/CURRENT.md','当前能力'),('MechanicalStudio/reports/1.5.5.md','本轮记录'),
        ('MechanicalStudio/README.md','使用说明'),('MechanicalStudio/SKILL.md','技能入口'),
        ('MechanicalStudio/examples/mechanical.txt','需求样例'),('MechanicalStudio/docs/WORKSPACE.md','目录与版本'),
        ('MechanicalStudio/','源码库'),('MechanicalStudio/local/inventory.json','本机清单')])
    parts=''.join(link(path,name,'tag') for path,name in [
        ('outputs/Mechanical-155.zip','图模成果 ZIP'),('outputs/MechanicalStudio-1.5.5-local.zip','源码 ZIP'),
        ('outputs/MechanicalStudio-1.5.5-local.bundle','Git 备份'),('outputs/Mechanical-155-SHA256.txt','文件摘要'),
        ('outputs/CAD-Drafting-154/index.html','上版 CAD 实测'),('outputs/SW-154-local/index.html','上版 SW 联动')])
    legacy=''
    for label,group in inv['groups'].items():
        n=sum(e['files'] for e in group);size=sum(e['bytes'] for e in group)/2**30
        legacy+=f'<section><h3>{escape(label)}　<small>{len(group)} 个目录 · {n:,} 个文件 · {size:.3f} GiB</small></h3><nav>'
        legacy+=''.join(link(x['folder']+'/',x['folder'],'tab') for x in group)+'</nav></section>'
    packs=''.join(link('outputs/'+t['name'],t['name'],'tab') for t in inv['archives'])
    html=sign+"""<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>机械工作台 · 1.5.5</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f4;color:#17384c;font:16px/1.62 'Segoe UI','Microsoft YaHei',sans-serif}main{max-width:1250px;padding:26px 3vw;margin:auto}header{background:#102f42;color:white;padding:26px 3vw}header div{max-width:1174px;margin:auto}span,small{font-size:14px;font-weight:400;color:#4b6372}header span{color:#c4dfe5}h1,h2,h3{margin:0 0 8px}h1{font-size:30px}h2{font-size:22px;margin-top:22px}h3{font-size:18px}p{margin:5px 0 12px}a{color:#075b63;text-decoration:none}a:hover{text-decoration:underline}nav{display:flex;gap:8px;flex-wrap:wrap}section,article{padding:16px;border:1px solid #d4e0e4;background:#fff;border-radius:8px;margin-bottom:10px}.tab,.tag,.button{display:inline-block;border-radius:5px;border:1px solid #ccdfe0;padding:7px 12px;background:#fff;overflow-wrap:anywhere;max-width:100%}.tag{background:#e4eef0}.button{background:#076968;color:#fff;border:none}summary{cursor:pointer;margin:14px 0}b{color:#006763}.grid{display:grid;grid-template-columns:1.1fr .9fr;gap:14px}img{width:100%;display:block;max-height:325px;object-fit:cover;object-position:top;border:1px solid #e1e9e9;margin:10px auto}li{margin-bottom:10px}ul{padding-left:22px}@media(max-width:800px){.grid{grid-template-columns:1fr}main{padding:16px}h1{font-size:24px}}
</style>"""+f"""<header><div><span>MECHANICAL STUDIO　 /　 1.5.5 LOCAL　 /　 {inv['date']}</span>
<h1>机械工作台</h1><span>本机验证版　·　工程复核稿　·　未发布</span></div></header>
<main><div class="grid"><article><h3>从尺寸到原生零件和图纸</h3>
<p>{a['profiles']} 个机械配置　/　{a['models']} 个零件状态　/　{a['cad_pages']} 张 DWG</p>
<a href="{r}index.html"><img alt="点击进入按尺寸改参的图模对照" src="{r}preview.png"></a>
<nav>{link(r+'index.html','查看 A / B 图册','button')}{link(r+'UK-first/index.html','英国第一角补测','tab')}{link(r+'QA/index.html','剖面错图对照','tab')}</nav></article>
<article><h3>现在可以做什么</h3><ul>
<li><b>给定尺寸建模</b>　转接板、法兰、台阶轴、开腔壳体。以原生特征建模，支持副本改参、重建与重开。</li>
<li><b>带模型出图</b>　关联 SLDDRW 视图，按 STEP 分版生成 AutoCAD 图纸、尺寸和孔表。修改后需重出 DWG。</li>
<li><b>几何与漏线核对</b>　{a['orthographic']} 个正投影视图、{a['cad_segments']} 段孔道。{len(rows)} 张剖面错图均被图元和打印两道检查检出。</li>
<li><b>仍需设计依据</b>　陌生图反建、复杂自由曲面、装配配合、公差和工艺批准需另行确认。</li></ul>
<p><small>本机已装 CAD 双技能为 1.4.1 Beta。上方工作流调用项目内 1.5.4 出图器，未覆盖已安装版本。</small></p>
{link(r+'validation.json','核对逐件数据 →')}</article></div>
<h2>工作入口</h2><nav>{nav}</nav><h2>打包文件与上一版</h2><nav>{parts}</nav>
<h2>历史目录</h2><p>按用途归类，保留原路径和外部引用。仅统计本项目历史目录，不含成果区和新源码库。</p>
{legacy}<details><summary>历史压缩包 · {len(inv['archives'])} 份</summary><nav>{packs}</nav></details></main></html>"""
    recent=base/'outputs/Mechanical-156/validation.json'
    if recent.exists():
        html=html.replace('机械工作台 · 1.5.5','机械工作台 · 1.5.6').replace('1.5.5 LOCAL','1.5.6 LOCAL')
        latest=''.join(link(p,label,'button' if i<2 else 'tab') for i,(p,label) in enumerate([
          ('outputs/Mechanical-156/index.html','CAD 独立验收'),('outputs/SW-156-local/index.html','SW 关联工程图'),
          ('outputs/Mechanical-156/controlled/index.html','转接板 A / B'),('MechanicalStudio/reports/1.5.6.md','本轮记录'),
          ('outputs/Mechanical-156.zip','CAD 成果包'),('outputs/SW-156-local.zip','SW 成果包'),
          ('outputs/MechanicalStudio-1.5.6-local.zip','源码包'),('outputs/MechanicalStudio-1.5.6-local.bundle','Git 备份')]))
        html=html.replace('<main>', '<main><section><h2>1.5.6　剖视漏线修正与独立验收</h2><p>七个机械配置。AutoCAD 14 件新样本加一件回归，SolidWorks 14 套已知设计改参复核。</p><a href="outputs/Mechanical-156/index.html"><img alt="剖视修正前后" style="max-height:none" src="outputs/Mechanical-156/comparison.png"></a><nav>'+latest+'</nav></section><h2>历史 1.5.5　已知缺陷，图纸需要重验</h2>')
        html=html.replace('上方工作流调用项目内 1.5.4 出图器','历史工作流调用项目内 1.5.4 出图器').replace('打包文件与上一版','历史打包文件与 1.5.4').replace('本轮记录</a><a class="tab" href="MechanicalStudio/README','1.5.5 记录</a><a class="tab" href="MechanicalStudio/README')
    latest=base/'outputs/Mechanical-157/index.html'
    if latest.is_file():
        links=''.join(link(path,label,'button' if i<2 else 'tab') for i,(path,label) in enumerate([
          ('outputs/Mechanical-157/index.html','阶梯剖与故障对照'),('outputs/SW-157-local/index.html','陌生零件与联动'),
          ('MechanicalStudio/reports/1.5.7.md','本轮开发记录'),('MechanicalStudio/CURRENT.md','当前能力与边界'),
          ('outputs/CAD-Skills-1.5.7-local.zip','CAD 双技能'),('outputs/Mechanical-157.zip','CAD 图纸包'),
          ('outputs/SW-157-local.zip','SW 图模包'),('outputs/MechanicalStudio-1.5.7-local.zip','源码'),
          ('outputs/MechanicalStudio-1.5.7-local.bundle','Git 备份')]))
        html=html.replace('机械工作台 · 1.5.6','机械工作台 · 1.5.7').replace('1.5.6 LOCAL','1.5.7 LOCAL')
        html=html.replace('<main>', '<main><section><h2>1.5.7　阶梯剖、曲面与原生重建</h2><p>7 件零件与 7 套多实体装配。AutoCAD 主批 51 页，SolidWorks 陌生 STEP 重建和回退 24 个版本。</p><div class="grid"><a href="outputs/Mechanical-157/index.html"><img src="outputs/Mechanical-157/preview.png" alt="CAD 多段剖视与独立核对"></a><a href="outputs/SW-157-local/index.html"><img src="outputs/SW-157-local/preview.png" alt="原生联动图模"></a></div><nav>'+links+'</nav></section><h2>历史记录</h2>')
    if (base/'outputs/Drawing-Readability-157/index.html').exists():
        html=html.replace('<main>','<main><section><h2>1.5.7　大图阅读</h2><p>保留总图，可切换放大视图与大字表格。按标注读数。</p>'+
            '　'.join(link('outputs/Drawing-Readability-157/'+f,s) for f,s in
            [('index.html','打开阅读页'),('CAD-A3.pdf','CAD 分视图 30 页'),('SW-A3.pdf','SolidWorks 阅读图 48 页')])+'</section>',1)
    if (base/'outputs/Mechanical-158/index.html').exists():
        html=html.replace('机械工作台 · 1.5.7','机械工作台 · 1.5.8').replace('1.5.7 LOCAL','1.5.8 LOCAL')
        html=html.replace('<main>','<main><section><h2>1.5.8　机械局部视图和标注</h2><p>16 件 CAD 样件，115 张 DWG。SolidWorks 独立测试 7 件，21 套原生图模。</p>'+
            '　'.join(link('outputs/'+f,s) for f,s in [('Mechanical-158/index.html','CAD 大图阅读'),
            ('Mechanical-158/Details-B.pdf','16 张局部图'),('Mechanical-158/Mechanical-A3.pdf','整套 A3'),
            ('SW-158-local/index.html','SolidWorks 图模')])+'</section>',1)
    if (base/'outputs/Mechanical-159/index.html').exists():
        html=html.replace('机械工作台 · 1.5.8','机械工作台 · 1.5.9').replace('1.5.8 LOCAL','1.5.9 LOCAL')
        html=html.replace('<main>','<main><section><h2>1.5.9　联合排版、加工尺寸与断裂长轴</h2><p>七种机械配置。16 件外部样本、7 根断裂试验轴与一个 SolidWorks 二级装配试件。</p>'+
            '　'.join(link('outputs/'+f,s) for f,s in [('Mechanical-159/index.html','CAD 阅读页与特征清单'),
            ('Mechanical-159/Details-BCD.pdf','联合放大图'),('Mechanical-159/Machining.pdf','尺寸附页'),
            ('Shaft-159-local/index.html','长轴断裂'),('SW-159-local/index.html','原生局部剖视和装配')])+'</section>',1)
    if (base/'outputs/Mechanical-160/index.html').exists():
        html=html.replace('机械工作台 · 1.5.9','机械工作台 · 1.6.0').replace('1.5.9 LOCAL','1.6.0 LOCAL')
        html=html.replace('<main>','<main><section><h2>1.6.0　加工几何与独立复验</h2><p>七个机械配置，14 件新样本共 177 页。另列上一版 693 面、轴组件补线、同轴装配。</p>'+
            '　'.join(link('outputs/'+f,s) for f,s in [('Mechanical-160/index.html','新图册'),
            ('Mechanical-160/Station-maps.pdf','孔段坐标'),('Mechanical-160/Machining.pdf','加工页'),
            ('Dimensions-160-local/index.html','693 面追踪'),('Gap-160-local/index.html','补线对照'),
            ('SW-160-local/index.html','原生配合')])+'</section>',1)
    dest.write_text(html,'utf8')
    print(dest)
if __name__=='__main__':render()
