"""Regenerate an isolated comparison of two actual section plots. Keep bad DWGs out of the delivery."""
from pathlib import Path
from html import escape
import math,subprocess,sys,json
from requirements155 import require,ROOT,read_jobs
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
from native14 import digest,read
from draft_check import check_geometry,plotted
import ezdxf

def gallery(delivery,faults):
    out=delivery/'QA'
    out.mkdir(exist_ok=True)
    rows=read(faults/'results.json')
    jobs=read_jobs(delivery/'mechanical.txt')
    require(sorted(x['case'] for x in rows)==sorted(j['id']+'_B' for j in jobs if len(j['states'])==2),'FAULT_COVERAGE')
    blocks=[]
    for r in sorted(rows,key=lambda x:x['profile']):
        name=r['case'];bad=faults/name/'native';good=delivery/'drawings'/name/'1/native'
        plan=read(good.parent/'proof.json')
        require(r['profile']==plan['profile'] and digest(good/'sheet.dwg')==r['original_dwg'],'REVISION')
        require(digest(bad/'sheet.dwg')==r['faulty_dwg'] and digest(bad/'sheet.pdf')==r['faulty_pdf'],'FAULT_CHANGED')
        a,b=[ezdxf.readfile(d/'readback.dxf') for d in (good,bad)]
        check_geometry(plan,a)
        count=lambda doc:sum(e.dxf.layer==r['layer'] for e in doc.modelspace())
        require(count(a)==count(b) and count(a)>0,'UNEQUAL_COUNT')
        try:check_geometry(plan,b)
        except ValueError as exc:require('UNMATCHED' in str(exc) and str(exc)==r['geometry'],'OTHER_ERROR')
        else:raise ValueError('FALSE_NEGATIVE')
        require(plotted(good/'sheet.pdf',plan)['failures']==0 and plotted(bad/'sheet.pdf',plan)==r['plot'] and r['plot']['failures']>0,'INK_TEST')
        x1,y1,x2,y2=r['bounds_paper_mm']
        # Same viewport for each pair. Poppler renders the requested source region directly.
        cols=[]
        for d,k,t in [(good,'ok','原图 · 基准位置'),(bad,'qa','试验副本 · 有意错位')]:
            img=name+'-'+k
            dpi=508;scale=dpi/25.4
            left=math.floor((x1-6)*scale);top=math.floor((297-y2-6)*scale)
            w=math.ceil((x2-x1+12)*scale);h=math.ceil((y2-y1+12)*scale)
            subprocess.run(['pdftoppm','-singlefile','-r',str(dpi),'-png','-x',str(left),'-y',str(top),'-W',str(w),'-H',str(h),d/'sheet.pdf',out/img],check=True,capture_output=True)
            cols.append(f'<figure><figcaption>{t}</figcaption><img alt="{t}" src="{img}.png"></figure>')
        x,y=r['plot']['examples'][0][-2:]
        blocks.append(f'<section><h2>{escape(r["profile"])} · {name}</h2><p>剖面轮廓数 {count(a)} → {count(b)}　/　检出缺线的首个采样点在纸面 ({x:g}, {y:g}) mm　/　<a href="../drawings/{name}/1/native/sheet.pdf">打开原图 PDF</a></p><div>{"".join(cols)}</div></section>')
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>剖面缺线检验</title>
<style>body{max-width:1220px;margin:2em auto;padding:0 20px;color:#14364b;font:16px/1.7 'Segoe UI','Microsoft YaHei',sans-serif}a{color:teal}h1,h2{margin-bottom:5px}section{padding:14px 0;border-top:1px solid #ccc;margin-top:24px}div{display:grid;gap:12px;grid-template-columns:1fr 1fr}figure{margin:0;border:1px solid #cddfdb}img{width:100%;display:block}figcaption{padding:8px 12px;background:#e6f4f3}figure+figure figcaption{background:#fff1de;color:#924606}@media(max-width:700px){div{grid-template-columns:1fr}}</style>
<a href="../index.html">← 返回图册</a><h1>剖视图缺线检验</h1><p>在每份 B 版的独立副本中，把 A-A 剖视图最长的可见轮廓向右移动 1.70 mm、向下移动 0.83 mm，距离均按纸面计。图元数量相同。下方按同一坐标直接渲染两份打印 PDF 的局部。</p>
<p>全部试验副本均被 DWG 重开几何检查和 254 dpi 打印检查分别拦截。原图在这两项检查中均通过。只对这些受控样本作结论。<a href="results.json">逐图记录</a></p>"""
    (out/'index.html').write_text(html+''.join(blocks)+'</html>','utf8')
    (out/'results.json').write_bytes((faults/'results.json').read_bytes())
    print(len(rows),'native cases confirmed')
if __name__=='__main__':gallery(*map(Path,sys.argv[1:]))
