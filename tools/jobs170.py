"""New controlled briefs. These are reproducible test inputs and not customer orders."""
from pathlib import Path
import sys
DATA={
'CN':'''单位毫米。画一块长 180 宽 104 厚 16 的底板。以毛坯左下角为原点。
右上角切去宽 28 高 18 的贯穿台阶。
从 (20,18) 起沿 +X 方向间距 28 开 6 个直径 8 的通孔。
中心在 (63,63) 开总长 56 宽 14 的水平腰形通槽。
从正面中心在 (123,64) 开直径 10 的通孔带直径 20 深 6 的柱形沉孔。
从正面中心在 (160,58) 开直径 14 深 9 的平底盲孔。''',
'ISO':'''Draw a rectangular plate with length 170, width 100, thickness 15. Units mm. Datum lower left.
Cut upper left corner through step width 22 height 24.
Top edge centered at X=92: rectangular through notch width 26 depth 14.
Front face centers (28,23) and (141,24): through holes diameter 9 with counterbore diameter 18 depth 5.
Center (74,47): vertical obround through slot overall length 56 width 13.
Front face center (133,70): flat bottom blind hole diameter 22 depth 9.''',
'EN':'''Draw a plate with length 160, width 106, thickness 18. Units mm. Datum lower left.
Remove lower right corner through step width 26 height 18.
Centers (20,24) and (20,82): through holes diameter 11.
Front face centers (61,25) and (110,25): flat bottom blind hole diameter 18 depth 7.
Center (87,75): horizontal obround through slot overall length 81 width 15.
Front face center (142,62): through hole diameter 8 with counterbore diameter 16 depth 6.''',
'DE':'''单位毫米。绘制矩形板 长×宽×厚 174 × 96 × 14，以毛坯左下角为原点。
左边中心在 Y=48 处开宽 20 深 18 的矩形贯穿缺口。
从 (38,18) 起沿 +Y 间距 30 开 3 个直径 9 的通孔。
中心在 (86,48) 开总长 58 宽 13 的竖直圆端通槽。
从正面中心在 (143,23) 和 (143,72) 各开直径 11 的通孔带直径 19 深 5 的柱形沉孔。''',
'UK':'''Draw a plate with length 176, width 100, thickness 12. Units mm. Origin bottom left.
Remove upper right corner through step width 30 height 18.
Top edge centered at X=82: rectangular through notch width 24 depth 13.
Center (34,51): vertical obround through slot overall length 62 width 12.
Front face centers (81,32) and (119,71): flat bottom blind hole diameter 18 depth 6.
Centers (120,23) and (151,51): through holes diameter 10.''',
'US':'''Draw a plate with length 7, width 4, thickness 0.625. Units in. Datum lower left.
Cut upper right corner through step width 1 height 0.625.
Front face centers (0.875,0.875) and (0.875,3.125): through holes diameter 0.375 with counterbore diameter 0.625 depth 0.25.
Center (3.5,2): horizontal obround through slot overall length 2.5 width 0.5.
Center (152.4 mm,1): through hole diameter 0.5 in.
Front face center (5.5,2.75): flat bottom blind hole diameter 0.75 depth 0.375.''',
'JP':'''请绘制一块长 166 宽 102 厚 12 的矩形板，单位毫米，以左下角为原点。
左上角切去宽 20 高 17 的贯穿台阶。
右下角切去宽 21 高 18 的贯穿台阶。
中心在 (48,53) 和 (102,49) 各开总长 60 宽 13 的垂直腰形通槽。
孔心在 (16,18) 和 (144,81) 各开直径 8 的通孔。
从正面中心在 (141,41) 开直径 14 深 5 的平底盲孔。'''}


def angle(k):return 'third' if k in ('US','JP','UK') else 'first'
if __name__=='__main__':
    dest=Path(sys.argv[1]);dest.mkdir(exist_ok=False,parents=True)
    for k,v in DATA.items():(dest/(k+'.txt')).write_text(v+'\n','utf8')

CHANGES={'CN':('开 6 个','开 5 个'),'ISO':('depth 5','depth 6'),'EN':('diameter 11','diameter 9'),
    'DE':('间距 30','间距 28'),'UK':('length 62','length 54'),'US':('152.4 mm','150.4 mm'),'JP':('深 5','深 6')}
