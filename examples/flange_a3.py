"""One CN-M teaching sheet, FL001 rev A. Use via the installed run.cmd python."""
import argparse
import math
import os
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment
import numpy as np
import shapely as sh
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

from derive14 import load
from draft_sources import require, paths, compare
from model157 import material
from native14 import backend, read, write, digest
from reference155 import check_native
from requirements155 import read_jobs
from section156 import resolved

# Model +Z faces the observer in the end view. In section the boss is on the left.
BACK, CX, CY = 130, 292, 163
SPEC = dict(outer=140, thick=16, hub=76, rise=12, bore=40, pcd=110, count=6, mount=12)


def project(step):
    body, _ = load(step)
    half = BRepAlgoAPI_Common(body, BRepPrimAPI_MakeBox(
        gp_Pnt(-80, -80, -1), gp_Pnt(0, 80, 30)).Shape())
    require(half.IsDone(), 'CUT_FAILED')
    right, eye = np.array([0., 0., -1.]), np.array([1., 0., 0.])
    cut = material(half.Shape(), np.array([right, eye, [0., -1., 0.]]), 0.)
    visible = resolved(half.Shape(), eye, right)
    front = resolved(body, np.array([0., 0., 1.]), np.array([1., 0., 0.]))
    return cut, visible, front


def make_sheet(dest, cut, visible, author):
    doc = ezdxf.new('R2013', setup=True, units=4)
    m = doc.modelspace()
    doc.header['$MEASUREMENT'] = 1
    for font in ('simfang.ttf','isocpeur.ttf'):
        require((Path(os.environ['WINDIR'])/'Fonts'/font).is_file(),'MISSING_FONT '+font)
    doc.styles.new('CN', dxfattribs={'font': 'simfang.ttf'})
    doc.styles.new('NUM', dxfattribs={'font': 'isocpeur.ttf'})
    doc.linetypes.add('AXIS_CN', pattern=[7.625, 5.5, -0.875, 0.375, -0.875])
    for layer in ('FRAME', 'TITLE', 'NOTES', 'EDGE', 'END', 'HATCH', 'AXIS', 'CUT', 'DIM'):
        doc.layers.add(layer, color=7, lineweight=50 if layer in ('FRAME','EDGE','END','CUT') else 25,
                       linetype='AXIS_CN' if layer=='AXIS' else 'Continuous')
    doc.dimstyles.new('GB35', dxfattribs=dict(dimtxt=3.5, dimtxsty='NUM', dimasz=3, dimdec=0,
        dimexo=1, dimexe=2, dimgap=0.9, dimtad=1, dimtmove=1, dimdle=0, dimdsep=46, dimzin=8,
        dimclrd=256, dimclre=256, dimclrt=256, dimlwd=25, dimlwe=25))
    def line(x,y,X,Y,layer='TITLE'):
        m.add_line((x,y),(X,Y), dxfattribs={'layer':layer})
    def text(x,y,value,h=3.5,left=False):
        style='NUM' if value.isascii() else 'CN'
        m.add_text(value, height=h, dxfattribs={'layer':'NOTES','style':style,
                   'width':0.80 if style=='CN' else 1.0}).set_placement(
                   (x,y),align=TextEntityAlignment.MIDDLE_LEFT if left else TextEntityAlignment.MIDDLE_CENTER)
    def dim(p,q,base,dia=False):
        m.add_linear_dim(base=base,p1=p,p2=q,angle=90 if dia else 0,
            dimstyle='GB35',text='%%c<>' if dia else '<>',dxfattribs={'layer':'DIM'}).render()
    # Binding margin and review title block. Signatures and missing specs stay blank.
    m.add_lwpolyline([(25,5),(415,5),(415,292),(25,292)], close=True, dxfattribs={'layer':'FRAME'})
    line(235,5,235,55,'FRAME')
    line(235,55,415,55,'FRAME')
    for y in (15,25,35,45):
        line(235,y,310,y)
    for x in (253,284,310):
        line(x,15 if x==284 else 5,x,55)
    line(385,25,385,55)
    for x in (335,360,385):
        line(x,5,x,25)
    line(310,15,415,15)
    line(310,25,415,25)
    line(310,40,415,40)
    for y,label in zip((50,40,30,20,10),('职责','设计','校核','批准','材料')):
        text(244,y,label,4.1)
    text(269,50,'署名',4.1)
    text(269,40,author)
    text(297,50,'日期',4.1)
    text(281.5,10,'待定',4.1)
    for x,a,b in [(322.5,'比例','1:1'),(347.5,'图幅','A3'),(372.5,'单位','mm'),(400,'张次','1 / 1')]:
        text(x,20,a,4.1)
        text(x,10,b)
    text(347.5,47.5,'连接法兰',6)
    text(347.5,32.5,'FL001',5)
    text(400,47.5,'评审图',4.1)
    text(400,32.5,'版次 A',4.1)
    # The model supplies both the material and the visible edges behind the cut.
    for poly in sh.get_parts(cut):
        hatch=m.add_hatch(color=7,dxfattribs={'layer':'HATCH'})
        hatch.set_pattern_fill('ANSI31',color=7,scale=1.0)
        hatch.paths.add_polyline_path([(BACK+x,CY+y) for x,y in poly.exterior.coords],is_closed=True)
    for chain in paths(sh.line_merge(visible)):
        for p,q in zip(chain,chain[1:]):
            if math.dist(p,q)>1e-5:
                line(BACK+p[0],CY+p[1],BACK+q[0],CY+q[1],'EDGE')
    for y in (CY-55,CY,CY+55):
        line(96 if y==CY else 109,y,136,y,'AXIS')
    # Exact CAD circles, checked against the STEP projection before delivery.
    for r in (70,38,20,55):
        m.add_circle((CX,CY),r,dxfattribs={'layer':'AXIS' if r==55 else 'END'})
    for i in range(6):
        a=math.tau*i/6
        u,v=math.sin(a),math.cos(a)
        m.add_circle((CX+55*u,CY+55*v),6,dxfattribs={'layer':'END'})
        if i%3:
            line(CX+46*u,CY+46*v,CX+64*u,CY+64*v,'AXIS')
    line(CX-75,CY,CX+75,CY,'AXIS')
    line(CX,CY-75,CX,CY+75,'AXIS')
    for sign in (1,-1):
        y=CY+sign*80
        line(CX,CY+sign*74,CX,y+sign*3,'CUT')
        line(CX,y,CX+12,y,'CUT')
        m.add_solid([(CX,y),(CX+4,y+0.8),(CX+4,y-0.8)],dxfattribs={'layer':'CUT'})
        text(CX+18,y,'A',5)
    text(116,269,'A-A',5)
    dim((102,143),(102,183),(81,CY),True)
    dim((102,125),(102,201),(62,CY),True)
    dim((130,93),(130,233),(163,CY),True)
    dim((114,233),(130,233),(122,250))
    dim((102,125),(114,125),(108,72))
    # AutoCAD supplies the diameter glyph for a native diametric dimension.
    for x,y,r,tx,ty,prefix in [(CX,CY,55,229,232,'<>'),
                               (CX+55*math.sqrt(3)/2,CY+27.5,6,374,232,'6×<>')]:
        m.add_diameter_dim(center=(x,y),radius=r,location=(tx,ty),text=prefix,
            dimstyle='GB35',dxfattribs={'layer':'DIM'}).render()
    text(50,45,'技术要求',5,left=True)
    text(50,32,'1.  六孔均布，均为通孔。',4.5,left=True)
    text(50,21,'2.  未注公差及表面要求待定。',4.5,left=True)
    doc.saveas(dest)
    return [e.dxf.handle for e in m.query('DIMENSION')]


def verify_sheet(doc, records, cut, visible, front, handles):
    """Read the reopened DWG. Check material, rear edges and dimensions separately."""
    m=doc.modelspace()
    require(doc.units==4 and len(m.query('DIMENSION'))==7,'UNITS_OR_COUNT')
    for name in ('EDGE','END','HATCH','DIM','AXIS','FRAME','NOTES','CUT','TITLE'):
        layer=doc.layers.get(name)
        require(layer.is_on() and not layer.is_frozen() and layer.dxf.plot,'NONPLOTTING '+name)
    require(not any(e.dxf.get('invisible',0) for e in m),'HIDDEN_ENTITY')
    lines=[sh.LineString([np.array(tuple(pt)[:2])-[BACK,CY] for pt in (e.dxf.start,e.dxf.end)])
           for e in m.query('LINE[layer=="EDGE"]')]
    edge=sh.union_all(lines)
    require(abs(sum(x.length for x in lines)-edge.length)<0.001,'DUPLICATE_SECTION_EDGE')
    # Three through openings show their two rear edges in the retained half.
    rear=sh.MultiLineString([[(x,y-r),(x,y+r)] for y,r,z in
        [(55,6,16),(0,20,28),(-55,6,16)] for x in (-z,0)])
    require(rear.difference(edge.buffer(0.002)).length<0.002,'MISSING_BORE_BACK_EDGE')
    section=compare(visible,edge,0.006,'SECTION')
    regions=[sh.Polygon([(x-BACK,y-CY) for x,y,_ in p.vertices])
             for h in m.query('HATCH') for p in h.paths]
    require(len(regions)==4 and cut.symmetric_difference(sh.union_all(regions)).area<0.001,'HATCH')
    circles=[sh.LineString([(x-CX,y-CY) for x,y,z in e.flattening(0.0004)])
             for e in m.query('CIRCLE[layer=="END"]')]
    require(len(circles)==9,'END_CIRCLES')
    end=compare(front,sh.union_all(circles),0.006,'END_VIEW')
    pitch,=m.query('CIRCLE[layer=="AXIS"]')
    require(abs(pitch.dxf.radius-55)<1e-5 and math.dist(tuple(pitch.dxf.center),(CX,CY,0))<1e-5,'PCD')
    labels={r['text'] for r in records if r['kind']=='TEXT'}
    require({'FL001','连接法兰','A-A','1:1','A3','评审图','版次 A'}<=labels,'TITLE')
    boxes=[]
    for row in records:
        if row['kind'] not in ('TEXT','DIM'):continue
        for b in row.get('boxes',[row['box']]):
            box=sh.box(*b)
            require(sh.box(25,5,415,292).contains(box),'TEXT_OUTSIDE')
            require(all(box.distance(other)>.2 for other in boxes),'TEXT_COLLISION')
            boxes.append(box)
    native={r['id']:r for r in records if r['kind']=='DIM'}
    targets=[]
    for handle,key,prefix in zip(handles,['bore','hub','outer','thick','rise','pcd','mount'],
                                 ['Ø','Ø','Ø','','','Ø','6×Ø'],strict=True):
        entity=doc.entitydb[handle]
        d=native[handle]
        expected=SPEC[key]
        require(abs(d['measure']-expected)<1e-5 and abs(entity.get_measurement()-expected)<1e-5
                and '<>' in entity.dxf.text and d['linearFactor']==1,'DIMENSION '+key)
        label,=d['values']
        require(label.replace('∅','Ø').replace('⌀','Ø')==prefix+str(expected),'DISPLAY '+key)
        spec=dict(handle=handle,id=key,mm=expected,diameter='Ø' in prefix)
        if key=='mount':spec['count']=SPEC['count']
        targets.append(spec)
    return dict(section=section,end_view=end,hatch_regions=len(regions),rear_edges=6,dimensions=targets)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('run', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--author',choices=('Codex','Claude'),required=True,
                    help='Design credit for this demo, never an approval or signature')
    args=ap.parse_args()
    root=args.run.resolve()
    out=args.out.resolve()
    job,=read_jobs(Path(__file__).with_name('flange-cn.txt'))
    require(job['states'][0]['mm']==SPEC and read(root/'jobs.json')==[job], 'ONLY_FL001_REV_A')
    folder=root/'models/FL001_A'
    step=folder/'FL001_A.step'
    model=check_native(job,job['states'][0],folder,persist=False)
    require(not model['issues'],'NATIVE_PROJECTION')
    cut,visible,front=project(step)
    out.mkdir(exist_ok=False,parents=True)
    src=out/'FL001.dxf'
    handles=make_sheet(src,cut,visible,args.author)
    plan=dict(paper=[420,297],frames=[],rows=[],scale=1,widths=[],table=[0,0],census180=True)
    native=out/'native'
    records=backend(src,native,plan,os.environ.get('CAD180_DLL'))
    require(any(r.get('text')==args.author for r in records if r['kind']=='TEXT'),'DESIGN_CREDIT')
    facts=verify_sheet(ezdxf.readfile(native/'readback.dxf'),records,cut,visible,front,handles)
    write(out/'checks.json',dict(facts,model=model['solid'],approved=False,
          hashes={f:digest(native/f) for f in ('sheet.dwg','sheet.pdf','readback.dxf','measured.json')}))
    end=dict(id='END',frame=np.eye(3).tolist(),origin_mm=[CX,CY],layer='END',scale=1)
    write(out/'contract.json',dict(source=digest(step),paper=[420,297],scale=1,mm_per_unit=1,
          views=[end],dimensions=facts['dimensions'],requirement=job['requirement']))
    from review190.run import capture
    report=capture(native,out/'review',step=step,contract=out/'contract.json',proof=out/'checks.json')
    print('Review:',report['status'],out/'review')
    print('Native files:',native)
    print('Dimensions:',[r.get('values') for r in records if r['kind']=='DIM'])


if __name__=='__main__':
    main()
