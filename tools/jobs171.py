"""Explicit local design inputs for an A3 plate and matching A1 locator assembly."""
from pathlib import Path
import json,sys
NAMES={
'CN':['定位底板','双销定位总成','定位销','隔套'],
'ISO':['Locator plate','Twin-pin fixture','Locating pin','Spacer'],
'EN':['Guide plate','Guide assembly','Guide pin','Guide sleeve'],
'DE':['Grundplatte','Zweistiftaufnahme','Passstift','Distanzring'],
'UK':['Fixture plate','Twin post fixture','Register pin','Bush'],
'US':['Datum plate','Locating fixture','Tooling pin','Sleeve'],
'JP':['位置決め板','位置決め組立図','位置決めピン','カラー']}
def task(k):
    i=list(NAMES).index(k);p,a,pin,sleeve=NAMES[k]
    L,W,T=160+i*2,86+i%3*2,14+i%3
    U='mm';left=24+i%3;D=14;slot=54+i
    if k=='US':L,W,T,left,D,slot=165.1,88.9,12.7,25.4,12.7,50.8
    x2=round(L-left,5);mid=W/2
    ux=round(L-36,5);uy=round(W-15,5)
    # Inch brief deliberately mixes explicit mm and inch dimensions.
    intro=f'Draw a plate with length {L}, width {W}, thickness {T}. Units mm. Datum lower left.'
    if k=='US':intro='Draw a plate with length 6.5, width 3.5, thickness 0.5. Units in. Datum lower left.'
    def n(v):return str(v)+(' mm' if k=='US' else '')
    brief=f"""{intro}
Centers ({n(left)},{n(mid)}) and ({n(x2)},{n(mid)}): through holes diameter {n(D)}.
Centers ({n(36)},{n(15)}) and ({n(ux)},{n(15)}): through holes diameter {n(8)}.
Front face centers ({n(36)},{n(uy)}) and ({n(ux)},{n(uy)}): through holes diameter {n(8)} with counterbore diameter {n(14)} depth {n(5)}.
Center ({n(L/2)},{n(mid)}): horizontal obround through slot overall length {n(slot)} width {n(12)}."""
    if k=='CN':
        brief=f"""单位毫米。画一块长 {L} 宽 {W} 厚 {T} 的底板。以毛坯左下角为原点。
孔心在 ({left},{mid}) 和 ({x2},{mid}) 各开直径 {D} 的通孔。
孔心在 (36,15) 和 ({ux},15) 各开直径 8 的通孔。
从正面中心在 (36,{uy}) 和 ({ux},{uy}) 各开直径 8 的通孔带直径 14 深 5 的柱形沉孔。
中心在 ({L/2},{mid}) 开总长 {slot} 宽 12 的水平腰形通槽。"""
    def row(j,name,refs):
        return dict(item=j,number=f'{k}-17-{j:02d}',name=name,material='',bodies=refs)
    lines=[row(1,p,[1]),row(2,pin,[2,3]),row(3,sleeve,[4,5])]
    spans=[dict(id=name,lo=x,hi=y,tier=t,role=role) for name,x,y,t,role in [
        ('X1',0,left,0,'control'),('PITCH',left,x2,0,'control'),('END',x2,L,0,'reference'),('L',0,L,1,'control')]]
    return dict(profile=k+'-M',unit='in' if k=='US' else 'mm',projection='third' if k in ('US','UK','JP') else 'first',
        edition_basis='Local test design A. Metric sheets explicitly requested. Project style MS171. No signature or process authority.',
        binding='left',organization='MECHANICAL STUDIO',revision='A',brief=brief,spans=spans,
        part=dict(name=p,number=lines[0]['number'],paper='A3',orientation='landscape',scale='1:1',template='MS171-P'),
        assembly=dict(name=a,number=f'{k}-17-00',paper='A1',orientation='landscape',scale='2:1',template='MS171-A',bom=lines),
        assembly_mm=dict(seats=[[left,mid],[x2,mid]],pin_d=D,head_d=20,head_height=7,sleeve_height=24+i,sleeve_d=30))
if __name__=='__main__':
    root=Path(sys.argv[1]);root.mkdir(exist_ok=False,parents=True)
    for key in NAMES:(root/(key+'.json')).write_text(json.dumps(task(key),indent=2,ensure_ascii=False),'utf8')
