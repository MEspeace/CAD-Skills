"""Include the untouched original plot and the alternative tangent-edge study after a side-by-side crop."""
import sys,io,os,json,subprocess
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
h=Path(sys.argv[1])
original=h/'cases/C5E5995A2/native/sheet.pdf';other=h/'EN-tangency.pdf'
pdfmetrics.registerFont(TTFont('cn',str(Path(os.environ['WINDIR'])/'Fonts/simhei.ttf')))
b=io.BytesIO();c=Canvas(b,pagesize=(420*mm,297*mm))
def text(x,y,txt,size=13,color='#19394B'):
    c.setFillColor(HexColor(color));c.setFont('cn',size);c.drawString(x*mm,y*mm,txt)
text(14,276,'斜置接线端子    /    圆角接缝与相切线',26)
text(14,262,'EN-M   /   C5E5995A2   /   轴测视图 V04   /   分区 P1T10                          本地观察稿，未签发',13,'#446777')
for i,(src,k,label) in enumerate([(original,'original','原图   |   省略相切线，圆角接缝孤立可见'),(other,'tangency','对照图   |   显示 34 条可见相切线')]):
    dst=h/('EN-'+k)
    subprocess.run(['pdftoppm','-singlefile','-scale-to','2436','-x','585','-y','1084','-W','681','-H','639','-png',str(src),str(dst)],check=True)
    x=14+199*i
    text(x,243,label,16,'#09655F')
    c.drawImage(str(dst.with_suffix('.png')),x*mm,61*mm,width=190*mm,height=(190*639/681)*mm)
    c.setStrokeColor(HexColor('#BCCCD6'));c.rect(x*mm,61*mm,190*mm,(190*639/681)*mm)
text(14,46,'图中两个短划对应三维圆角边的可见 B 样条接缝。两条连接它们的相切边投影长度各约 148 像素。',14)
text(14,33,'对照版另存为原生 DWG 后重开打印。仅在轴测视图添加相切线和独立说明，原有视图图元坐标和三个尺寸显示值均未变。',13)
text(14,18,'原始图纸与对照图分别见第 2 页、第 3 页。具体制图表达由任务和适用标准决定。',12,'#446777')
c.save()
w=PdfWriter()
for i,(q,title) in enumerate([(io.BytesIO(b.getvalue()),'局部对照'),(original,'原生基准图'),(other,'显式相切线')]):
    w.add_page(PdfReader(q).pages[0]);w.add_outline_item(title,i)
path=h/'EN-comparison.pdf';w.write(path);w.close()
assert len(PdfReader(path).pages)==3
