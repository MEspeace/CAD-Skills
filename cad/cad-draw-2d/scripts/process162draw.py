"""Process sheets for the explicitly bounded plate study. DWGs remain under review."""
from pathlib import Path
import sys,re,shutil,subprocess,tempfile
import numpy as np
import ezdxf
from process162 import *
from requirements161draw import drawing as base_final,dimension,datum
from draft_sheet import Page
from draft154 import save
from detail151 import table
from native14 import backend

def rows(data,page,profile):
    route=data['route'];b=route['bands'];design=data['design'];c=design['clauses']
    def pair(q):return ' TO '.join(map(f,q))
    def field(name,label,value):
        op,setup,typ=data['assignments'][name]
        return [op+' '+setup,typ,label,value]
    if page==1:
        items=[field(k.upper(),k.upper().replace('_',' '),pair(b[k])) for k in ['raw_l','raw_w','raw_t']]
        items+=[field('A_STOCK','T AFTER A',pair(b['stock_t'])),['10 S1','SET','CREATE','A  X0  Y0'],
                field('L','L',pair(c['chain']['terms'][0]['limits'])),field('W','W',pair(b['w'])),
                field('T','T',pair(b['t'])),field('F1_X','F1 X',pair(b['x'])),field('F1_Y','F1 Y',pair(b['y'])),
                field('PRE_F1','BORE PRE',pair(b['rough'])),['30 S3','SET','PROCESS',route['treatment']],
                field('DELTA','D SHIFT',pair(b['drift'])),field('POST_F1','BORE OUT',pair(b['post'])),
                field('SHIFT','RADIAL','MAX '+f(route['max_radial_shift'])),
                field('STOCK','PER SIDE',pair(data['stock_mm']))]
    else:
        t=c['thread']
        items=[['40 S4','CHECK','RESEAT','A X0 Y0 / L W T'],field('BORE','BORE F1',pair(c['fit']['bore_limits'])),
               field('RA','F1 RA',f(c['surface']['value'])+' um MAX'),
               field('CHAMFER','EDGE E1',f(c['chamfer']['leg'])+' X '+f(c['chamfer']['angle_deg'])+' DEG'),
               field('PARALLEL','B TO A','PARALLEL '+f(c['parallel']['value'])),
               field('LEFT','T1 LEFT',pair(c['chain']['terms'][1]['limits'])),
               field('PITCH','T1 PITCH',pair(c['chain']['terms'][2]['limits'])),
               field('T1_Y','T1 Y',pair(b['hole_y'])),
               field('PILOT','PILOT D',pair(b['pilot'])),field('DEPTH','DEPTH',('THRU ' if t['through'] else 'BLIND ')+pair(b['depth'])),
               field('THREAD','T1 PAIR','2X M%s X %s %s %s'%(f(t['major']),f(t['pitch']),t['class'],t['hand'])),
               field('FULL','T1 FULL','MIN '+f(t['effective'])+' / RUNOUT '+f(t['runout'])),
               field('PIN','MATE P1',pair(c['fit']['pin_limits'])),
               field('CLEARANCE','D GAP',pair(design['gap'])),
               field('RIGHT','T1 RIGHT',pair(design['right'])),
               field('MATERIAL','GRADE',route['grade'])]
    if profile=='DE-M':items=[[re.sub(r'(?<=\d)\.(?=\d)',',',v) for v in row] for row in items]
    return [['OPERATION LIMITS IN mm'],['OP SET','ROLE','ITEM','CONTROL']]+items


def rough(data,profile,dest):
    d=data['design'];m=d['geometry'];r=data['route'];L,W,T=(m[k] for k in ['length','width','thickness'])
    diam=float(r['rough_nominal']);R=diam/2
    p=Page(profile,d['part']+'   /   '+d['drawing']+'   /   '+d['rev'],1.,dict(sha256=r['design_sha256']),'OP 10 - 30',1)
    for obj in p.entities:
        if obj.get('value','').startswith('REV   '):obj['value']='REV   1.6.2'
    p.notes=['REV   1.6.2' if t.startswith('REV   ') else t for t in p.notes]
    p.line(229,36,229,269,'outline')
    p.text(31,259,'OP 20   /   ROUGH BORE   /   S2',3.2)
    p.text(235,259,'TRIAL ONLY' if d['synthetic'] else 'REVIEW',3.5)
    p.text(293,259,r['route']+'   /   '+r['issue'],3.5)
    p.text(366,259,data['route_sha256'][:10].upper(),3.1)
    p.text(31,45,'REMOVED SECTION R-R   /   PRE-TREATMENT',3.1)
    def box(a,b,h):return np.array([[a,0.],[b,0.],[b,h],[a,h],[a,0.]])
    t=np.linspace(0,2*np.pi,385)
    circle=np.column_stack([L/2+R*np.cos(t),W/2+R*np.sin(t)])
    top=p.locate(dict(name='ROUGH TOP',paths=[box(0,L,W),circle],proof={}),[122,199])
    p.dimension(top,0,10);p.dimension(top,1,-14)
    # Witness lines start at the axis ends, leaving the bore and R-R cut marks clear.
    dimension(p,top,[0,0],[L/2,W/2-R-4],[L/4,-10],0,'F1_X')
    dimension(p,top,[L,0],[L/2+R+4,W/2],[L+10,W/4],1,'F1_Y')
    p.line(122-R-4,199,122+R+4,199,'center')
    p.line(122,199-R-4,122,199+R+4,'center')
    for side in [-1,1]:
        a=122+side*L/2+(14 if side>0 else 0);b=a+side*7
        p.line(a,199,b,199,'outline');p.line(b,191,b,202,'outline')
        for shift in [-.9,.9]:p.line(b,202,b+shift,199,'fine')
        p.text(b-1.1,205,'R',3.1)
    shapes=[box(0,L/2-R,T),box(L/2+R,L,T)]
    sec=p.locate(dict(name='R-R',paths=shapes,proof={},rings=[dict(outer=x,holes=[]) for x in shapes]),[122,95])
    p.dimension(sec,1,-13)
    dimension(p,sec,[L/2-R,0],[L/2+R,0],[L/2,-13],0,'PRE_F1',True)
    p.line(122,95-T/2-4,122,95+T/2+4,'center')
    datum(p,122-L/2+26,95-T/2)
    p.text(50,123,'S2   /   LOCATE ON A   /   X0 LEFT   /   Y0 LOWER',3)
    p.text(236,60,'POST LIMITS INCLUDE THE DECLARED D SHIFT',2.9)
    p.text(236,47,'SINGLE-SIDE STOCK INCLUDES RESEAT ERROR',2.9)
    schedule=rows(data,1,profile)
    table(p,schedule[0][0],schedule[1],schedule[2:],[23,24,36,90],left=235,top=249)
    return p.build(dest)


def finish(data,src,profile,dest):
    # Reuse the independently checked final view definitions from 1.6.1.
    # Only the sheet identification and operation schedule change.
    dest.mkdir(parents=True,exist_ok=False)
    r=data['route'];design=data['design']
    with tempfile.TemporaryDirectory(dir=dest) as td:
        folder=Path(td)/'basis'
        p=base_final(src,profile,folder,r['design_sha256'])
        d=ezdxf.readfile(folder/'draft.dxf')
        updates={'INTERFACE REVIEW':'OP 40 - 60','REV   1.6.1':'REV   1.6.2',
                 design['authority']+'   /   '+design['rev']:r['route']+'   /   '+r['issue'],
                 r['design_sha256'][:10].upper():data['route_sha256'][:10].upper(),
                 'NEGATIVE GAP = INTERFERENCE   /   RIGHT IS DERIVED':'S4   /   '+r['finish']+' F1   /   STOP IF RECHECK FAILS',
                 'PILOT CYLINDERS ONLY   /   VERIFY FINAL THREAD':'S5   /   CHECK '+design['fit']+'   /   REF IS DERIVED',
                 profile+'   /   01':profile+'   /   02','SHEET  01':'SHEET  02'}
        for e in d.modelspace().query('TEXT'):e.dxf.text=updates.get(e.dxf.text,e.dxf.text)
        for e in p['annotations']:
            if e['type']=='text':e['value']=updates.get(e['value'],e['value'])
        p['text']=[updates.get(v,v) for v in p['text']]
        p['native'].update(rows=rows(data,2,profile),widths=[23,24,36,90])
        p['mode']='OP 40 - 60'
        d.saveas(dest/'draft.dxf')
    return p


def render(src,profile,dest,approved,dll,page):
    data=compile_case(src,approved)
    if page==1:proof=rough(data,profile,dest)
    elif page==2:proof=finish(data,src,profile,dest)
    else:raise ValueError('PAGE')
    save(dest/'proof.json',proof)
    n=dest/'native'
    backend(dest/'draft.dxf',n,proof['native'],dll)
    subprocess.run(['pdftoppm','-png','-singlefile','-scale-to','2380',n/'sheet.pdf',n/'sheet'],check=True,capture_output=True)

if __name__=='__main__':
    src,profile,dest,approved,dll,page=sys.argv[1:]
    render(Path(src),profile,Path(dest),approved,Path(dll),int(page))
