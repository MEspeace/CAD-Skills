"""Generate original A3 review fixtures. Profile selection is independent of label language.
生成独立构造的机械与建筑评审样图。切换图面语言不会切换标准或图形单位。
"""
import argparse, math, json, sys, hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGIONS=('CN','ISO','EN','DE','UK','US','JP')
# Outside diameter, hub, bore, pitch diameter, bolt holes, flange thickness, axial length (mm).
PARTS=[
 (148,76,40,116,6,12,18,52),(136,70,36,104,8,10,16,50),
 (152,80,42,122,10,12,20,62),(146.5,72,38,114,6,10.5,17.5,56.5),
 (140,74,32,112,8,12,16,58),(152.4,76.2,38.1,120.65,8,12.7,19.05,57.15),
 (144,78,44,112,12,10,18,54)]
# Model dimensions use mm. Inch output is converted once by cad.py.
PLAN=[
 (9000,5400,3300,3600),(8400,5200,3050,3400),(9200,5600,3200,3800),
 (8650,5350,3150,3575),(8800,5100,3100,3500),(8534.4,4876.8,3048,3657.6),
 (9100,5460,3185,3640)]
def create(cards,code,language):
    region,disc=code.split('-');i=REGIONS.index(region);spec=cards[code]
    mech=disc=='M';zh=language=='zh';us=region=='US'
    scale=1 if mech else 48 if us else 50
    unit='in' if us else 'mm';factor=25.4 if us else 1.
    dec=4 if us else 2;mark=',' if region=='DE' else '.'
    def pick(c,e):return c if zh else e
    def fmt(x):
        text=f'{x/factor:.{dec}f}'.rstrip('0').rstrip('.')
        return text.replace('.',mark)
    projection='third' if region in ('US','JP') else 'first'
    meta=dict(profile=code,unit='mm',output_unit=unit,scale='1:'+str(scale),template='A3 / review',
              purpose='Original bilingual software fixture',standards=list(spec['standards']),sheet='A3',
              decimals=dec,decimal_mark=mark,revision='B',binding='left',weights_mm=[.5,.25],margins_mm=[25,5,5,5])
    options=dict(country='FR' if region=='EN' else region,national_basis='Fixture only, adoption pending',
        gps_basis='Demo drawing, no implicit tolerances',gdt_basis='Test geometry only',japanese_font='MS Gothic',
        fit_basis='No fits specified',precision=str(dec)+' decimal places',storey='01',grid='1,2,3,A,B',datum='FFL 01',cut_plane='1200 mm',
        elevation_unit='m',drawing_level='GA',zone='W1',phase='Existing / new study',sheet_id='A-101',
        layer_map='Fixture: wall, opening, grid',display_unit=unit,decimal_mark=mark,revision='B',sheet='A3',binding='left')
    for field in spec['fields']:meta[field]=options[field]
    E=[];checks=[];layers={}
    def add(k,key=None,**kw):
        key=key or 'e%04d'%len(E);E.append(dict(type=k,id=key,**kw));return key
    def point(x,y):return [x*scale,y*scale]
    def line(a,b,c,d,layer='fine',key=None):
        return add('line',key,p=point(a,b),q=point(c,d),layer=layer)
    def rect(x,y,x1,y1,layer='outline'):
        return poly([(x,y),(x1,y),(x1,y1),(x,y1)],layer)
    def poly(points,layer='outline'):
        return add('polyline',points=[point(*p) for p in points],closed=True,layer=layer)
    def circ(x,y,r,layer='outline',key=None):return add('circle',key,center=point(x,y),radius=r*scale,layer=layer)
    def label(x,y,value,h=3.5):
        kwargs={} if code=='CN-M' else dict(height=h*scale)
        add('text',value=value,p=point(x,y),**kwargs)
    def verify(op,ids,v):
        checks.append(dict(op=op,ids=ids,mm=v,tolerance_mm=.00001))
    def dim(a,b,base,name,mm,angle=0):
        add('linear',name,p=point(*a),q=point(*b),base=point(*base),angle=angle)
        if name in ('outside','boreWidth','hubWidth'):E[-1]['diameter_symbol']=True
        verify('measure',[name],mm)
    heading=pick('法兰轴套  /  轴向剖视','FLANGED BUSH  /  AXIAL SECTION') if mech else pick('工作室  /  平面与立面','STUDIO  /  PLAN AND ELEVATION')
    border='frame' if code=='CN-M' else 'outline'
    rect(25,5,415,292,border)
    line(25,263,415,263,border);line(25,43,415,43,border)
    line(240,5,240,43,border);line(348,5,348,43,border);line(240,24,415,24)
    label(34,276,'CAD   /   '+code+'     '+heading,4.5)
    label(329,276,'1.5.4    /    '+language.upper(),3.5)
    label(34,29,pick('仅供评审    请核实项目依据','REVIEW ONLY    /    VERIFY PROJECT BASIS'),3.5)
    if spec['hold']:note=pick('暂停正式签发    核对国家采用版','HOLD   /   CONFIRM NATIONAL EDITION')
    elif mech:note=pick('示例约定    第一角法' if projection=='first' else '示例约定    第三角法','SAMPLE   /   '+projection.upper()+' ANGLE')
    else:note=pick('平面剖切高度    1200 mm','PLAN CUT    /    1200 mm')
    label(34,14,note)
    label(247,31,'R-'+code+'-01   /   REV B')
    label(247,12,'A3     '+meta['scale']+'     '+unit)
    label(355,31,'01   /   01');label(355,12,'HOLD' if spec['hold'] else 'REVIEW')
    if mech:
        meta.update(view_scope='multi',projection=projection,left_view='right' if projection=='first' else 'left')
        od,hub,bore,pcd,count,hole,t,L=PARTS[i]
        if code=='CN-M':
            meta['standards']+=['GB/T 4457.5-2013','GB/T 4458.6-2002']
            meta['cn']=dict(kind='study',parts={f'mat{j}':'body' for j in range(4)})
        x,sx=(121,306) if projection=='first' else (308,125)
        y=155;R=od/2;B=bore/2;H=hub/2;P=pcd/2;h=hole/2
        label(x-29,248,pick('端面视图','END VIEW'))
        label(sx-22,248,pick('剖视图  A-A','SECTION  A-A'))
        for name,radius,layer in [('rim',R,'outline'),('boss',H,'outline'),('bore',B,'outline'),('pitch',P,'center')]:
            circ(x,y,radius,layer,name);verify('diameter',[name],radius*2)
        line(x-R-6,y,x+R+6,y,'center');line(x,y-R-7,x,y+R+7,'center')
        for j in range(count):
            a=j*math.tau/count;cx=x+P*math.sin(a);cy=y+P*math.cos(a)
            circ(cx,cy,h,key='hole'+str(j))
            if abs(math.sin(a))>1e-6:line(cx,cy-h-2,cx,cy+h+2,'center')
            if abs(math.cos(a))>1e-6:line(cx-h-2,cy,cx+h+2,cy,'center')
        verify('distance',['hole0','hole'+str(count//2)],pcd)
        verify('diameter',['hole0'],hole)
        checks.append(dict(op='count',type='circle',expected=count+4))
        if code=='CN-M':
            meta['cn']['patterns']=[dict(ids=['hole'+str(k) for k in range(count)],count=count,pcd_mm=pcd,diameter_mm=hole,center=[x,y],uniform=True)]
        for sign in (1,-1):
            a=y+sign*(R+4)
            line(x,a,x,a+sign*5,'outline');line(x-9,a,x,a,'outline')
            for o in (-.75,.75):line(x,a,x-3.2,a+o,'fine')
            label(x-15,a-1.7,'A')
        x0=sx-L/2;x1=x0+t;x2=x0+L
        for side,sign in enumerate((1,-1)):
            for j,shape in enumerate([[(x0,B),(x2,B),(x2,H),(x1,H),(x1,P-h),(x0,P-h)],
                                     [(x0,P+h),(x1,P+h),(x1,R),(x0,R)]]):
                pts=[(a,y+sign*b) for a,b in shape]
                poly(pts);add('hatch','mat'+str(side*2+j),points=[point(*p) for p in pts],pitch=3,angle=45)
            line(x0-4,y+sign*P,x1+4,y+sign*P,'center')
        # A full sectional view includes the visible rims of the remaining half-cylinder.
        # The gaps within a cut face stay unhatched, but the far edges still project.
        for name,level,radius,exit_x in [('bore',y,B,x2),('upper',y+P,h,x1),('lower',y-P,h,x1)]:
            for end,at in [('in',x0),('out',exit_x)]:
                key=line(at,level-radius,at,level+radius,'outline',name+'Rim_'+end)
                verify('length',[key],2*radius)
        line(x0-9,y,x2+8,y,'center')
        dim((x0,y-R),(x0,y+R),(x0-22,y),'outside',od,90)
        dim((x2,y-B),(x2,y+B),(x2+17,y),'boreWidth',bore,90)
        dim((x2,y-H),(x2,y+H),(x2+33,y),'hubWidth',hub,90)
        dim((x0,y+R),(x1,y+R),(x0,y+R+10),'flange',t)
        dim((x0,y-R),(x2,y-H),(sx,y-R-12),'axial',L)
        label(x-68,53,(pick('孔组  ','HOLES   ')+str(count)+' x Ø'+fmt(hole)+'     PCD '+fmt(pcd)+' '+unit))
        label(sx-54,53,pick('等分布孔   贯通','EQUALLY SPACED   /   THRU'))
    else:
        W,D,Z,split=PLAN[i];meta.update(elevation_value='3.000',elevation_mm=3000,elevation_unit='m')
        layers.update(wall=[7,.5,'Continuous'],opening=[7,.25,'Continuous'],grid=[7,.18,'CENTER'])
        w=W/scale;dep=D/scale;z=Z/scale;gap=900/scale;t=200/scale
        x=57;y=107;end=x+w;top=y+dep;mid=x+split/scale
        label(95,248,pick('首层平面','LEVEL 01    /    PLAN'))
        label(299,248,pick('东立面','EAST ELEVATION'))
        for v,tag in [(x+t/2,'1'),(mid,'2'),(end-t/2,'3')]:
            line(v,y-5,v,231,'grid');circ(v,236,4.5,'fine');label(v-1.1,234.7,tag,2.7)
        for v,tag in [(y+t/2,'A'),(top-t/2,'B')]:
            line(x-5,v,end+7,v,'grid');circ(x-10,v,4.5,'fine');label(x-11,v-1.25,tag,2.6)
        # Unbroken left wall. Two glazed openings along the north wall.
        rect(x,y,x+t,top,'wall')
        for a,b in [(x+t,x+16),(mid-14,mid+14),(end-16,end-t)]:
            rect(a,top-t,b,top,'wall')
        for a,b in [(x+16,mid-14),(mid+14,end-16)]:
            for dy in (.9,t-.9):line(a,top-dy,b,top-dy,'opening')
        xdoor=mid+12
        rect(x+t,y,xdoor,y+t,'wall');rect(xdoor+gap,y,end-t,y+t,'wall')
        line(xdoor,y+t,xdoor,y+t+gap,'opening','leaf')
        add('arc',center=point(xdoor,y+t),radius=gap*scale,start=0,end=90,layer='opening')
        py=y+21;rect(mid-1.5,y+t,mid+1.5,py,'wall');rect(mid-1.5,py+gap,mid+1.5,top-t,'wall')
        line(mid-1.5,py,mid-1.5-gap,py,'opening')
        add('arc',center=point(mid-1.5,py),radius=gap*scale,start=90,end=180,layer='opening')
        v1=y+dep*.34;v2=y+dep*.68
        rect(end-t,y,end,v1,'wall');rect(end-t,v2,end,top,'wall')
        for dx in (1,t-1):line(end-dx,v1,end-dx,v2,'opening')
        label(x+15,y+dep*.60,pick('前室','LOBBY'),3.6);label(mid+25,y+dep*.60,pick('工作室','STUDIO'),3.6)
        label(mid+25,y+dep*.60-10,'FL +3.000 m',2.7);label(xdoor+5,y-10,'D01',2.8)
        label(end-20,(v1+v2)/2,'W01',2.7)
        dim((x,y),(end,y),(x,75),'width',W)
        dim((end,top),(end,y),(end+14,y),'depth',D,90)
        dim((xdoor,y),(xdoor+gap,y),(xdoor,90),'door',900)
        verify('length',['leaf'],900)
        ex=278;ey=126;et=ey+z;win1=ex+v1-y;win2=ex+v2-y
        rect(ex,ey,ex+dep,et,'wall');rect(ex-2,et,ex+dep+2,et+3,'wall')
        line(ex-6,ey,ex+dep+6,ey,'outline','grade')
        line(ex,ey+4,ex+dep,ey+4)
        rect(win1,ey+18,win2,et-11,'opening');rect(win1+1.7,ey+19.7,win2-1.7,et-12.7,'opening')
        line((win1+win2)/2,ey+18,(win1+win2)/2,et-11,'opening')
        label(ex+4,ey+9,'W01',2.7)
        dim((ex+dep,ey),(ex+dep,et),(ex+dep+10,ey),'height',Z,90)
        label(ex+7,105,'FL +3.000 m',3)
        label(59,55,pick('定位轴网   1 - 3  /  A - B','GRID   1 - 3  /  A - B'))
        label(272,55,pick('标高单位  m','LEVELS IN m'))
        verify('length',['grade'],D+12*scale)
    job=dict(project=meta,entities=E,layers=layers,checks=checks)
    if mech:
        job['outline_checks']=[dict(kind='flanged_bush',dimensions_mm=list(PARTS[i]),centre_mm=[sx,y])]
    else:
        job['outline_checks']=[dict(kind='studio_building',dimensions_mm=[W,D,Z,split,scale],view=v,origin_mm=o)
                               for v,o in [('plan',point(x,y)),('east',point(ex,ey))]]
    return job

def run(root,code,lang,out,native=False,dll=None):
    sys.path.insert(0,str(root/'scripts'))
    import cad,ezdxf
    from native14 import backend,read,write,digest
    cards=read(root/'references/profiles.json')
    name=cards[code]['reference_en' if lang=='en' else 'reference']
    card=root/'references'/name
    if code not in card.read_text('utf8').splitlines()[0]:raise ValueError(name)
    job=create(cards,code,lang)
    out.mkdir(exist_ok=False,parents=True)
    write(out/'job.json',job)
    source=out/'drawing.dxf'
    pre=cad.render(job,source)
    # Explicit test font selection is scoped to these review fixtures.
    doc=ezdxf.readfile(source);doc.styles.add('REGIONAL_CJK',font='simsun.ttc')
    for text in doc.modelspace().query('TEXT'):
        if any(ord(c)>255 for c in text.dxf.text) or 'Ø' in text.dxf.text:text.dxf.style='REGIONAL_CJK'
    doc.saveas(source)
    result=dict(profile=code,language=lang,card=name,card_sha256=digest(card),
        preflight=pre['status'],flags=pre['review'],output=pre['output_unit'],
        dxf=cad.audit(job,source),certified=False)
    if result['dxf']['issues']:raise ValueError(str(result['dxf']['issues'])[:400])
    if native:
        a,b=map(float,job['project']['scale'].split(':'))
        paper=b/a/float(cad.MM[pre['output_unit']])
        plan=dict(scale=paper,frames=[],rows=[],widths=[],table=[0,0])
        measured=backend(source,out/'native',plan,dll)
        result['dwg']=cad.audit(job,out/'native/readback.dxf')
        result['dwg_sha256']=digest(out/'native/sheet.dwg')
        if code.endswith('-M'):
            result['section_witness']=result['dwg']['geometry']['checks'][0]
            if not result['section_witness']['passed']:
                result['dwg']['issues'].append('SECTION_HLR_MISMATCH')
        result['native_texts']=[p['text'] for p in measured if p['kind']=='TEXT']
        wanted=[p['value'] for p in job['entities'] if p['type']=='text']
        if sorted(wanted)!=sorted(result['native_texts']):result['dwg']['issues'].append('NATIVE_TEXT')
        bnds=[box for p in measured for box in p.get('boxes',[p['box']])]
        result['text_overlaps']=sum(min(b[2],c[2])-max(b[0],c[0])>1.e-5 and min(b[3],c[3])-max(b[1],c[1])>1.e-5 for i,b in enumerate(bnds) for c in bnds[:i])
        if result['text_overlaps']:result['dwg']['issues'].append('TEXT_OVERLAP')
    write(out/'result.json',result)
    if native and result['dwg']['issues']:raise ValueError(str(result['dwg']['issues'])[:350])
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',choices=[k+'-'+t for k in REGIONS for t in ('M','A')])
    parser.add_argument('--lang',choices=['zh','en'],required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--native',action='store_true',help='Run AutoCAD 2024, reopen and plot / 保存并重开 DWG')
    parser.add_argument('--dll',type=Path,help='Locally built bridge only / 只用本机编译的 DLL')
    parser.add_argument('--skill',type=Path,default=ROOT/'cad-draw-2d')
    a=parser.parse_args()
    row=run(a.skill.resolve(),a.profile,a.lang,a.out,a.native,a.dll)
    print(a.profile,a.lang,row['preflight'],row['flags'],len(row['dxf']['checks']),'checks')
