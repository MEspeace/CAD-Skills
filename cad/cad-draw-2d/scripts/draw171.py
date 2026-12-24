"""Publish a local review pair only after the complete project setup has been frozen."""
from pathlib import Path
import math,subprocess
import ezdxf,numpy as np
from ezdxf.enums import TextEntityAlignment
from startup171 import check,read,require,sha,write
from native14 import backend
from derive14 import load
from projection170 import _projection
from section156 import resolved
from draft_sources import paths
from layout171 import title,bbox,schedules,locate,chain_points

def norm(v):return np.array(v[:2],float)
def style_for(t):
    return 'SCRIPT171' if any(ord(c)>127 for c in t) else 'LATIN171'


class Sheet:
    def __init__(self,cfg,task,role):
        self.s=s=cfg['sheets'][role];self.cfg=cfg;self.task=task;self.role=role
        self.f=s['factor'];self.k=s['paper_factor'];self.ratio=s['ratio'];self.m=s['preset']
        self.large=role=='assembly'
        doc=self.doc=ezdxf.new('R2013',setup=True,units=1 if self.f>1 else 4)
        self.ms=doc.modelspace()
        doc.header['$LTSCALE']=self.k;doc.header['$MEASUREMENT']=1
        doc.styles.new('SCRIPT171',dxfattribs={'font':cfg['regional']['font']})
        doc.styles.new('LATIN171',dxfattribs={'font':cfg['regional']['caption']})
        for layer,definition in s['styles'].items():
            lt=definition['linetype'];p=definition['pattern']
            if lt not in doc.linetypes:doc.linetypes.add(lt,pattern=[sum(abs(i) for i in p),*p])
            doc.layers.add(layer,color=definition['color'],linetype=lt,lineweight=definition['lineweight'])
        self.native=dict(scale=self.k,frames=[],paper=s['paper_mm'],rows=[],widths=[],table=[0,0])
        self.marks=[]

    def line(self,a,b,layer='CARTOUCHE'):
        return self.ms.add_line(norm(a)*self.k,norm(b)*self.k,dxfattribs=dict(layer=layer))
    def text(self,xy,t,ht=None,layer='NOTES',middle=False):
        style=style_for(t)
        ht=ht or self.m['latin' if style=='LATIN171' else 'cjk']
        obj=self.ms.add_text(t,height=ht*self.k,dxfattribs=dict(style=style,layer=layer))
        obj.set_placement(norm(xy)*self.k,align=TextEntityAlignment.MIDDLE_CENTER if middle else TextEntityAlignment.LEFT)
        return obj

    def frame(self):
        s=self.s;K=self.k;left,bottom,right,top=bbox(s)
        self.ms.add_lwpolyline(np.array([[left,bottom],[right,bottom],[right,top],[left,top]])*K,close=True,dxfattribs=dict(layer='BORDER'))
        block=self.doc.blocks.new(s['template']['title'])
        cells,lines=title(s)
        for a,b in lines:block.add_line(norm(a)*K,norm(b)*K,dxfattribs=dict(layer='CARTOUCHE'))
        for tag,cell in cells.items():
            cap=cell['label'];v=s['title'][tag];style=style_for(v)
            block.add_text(cap,height=self.m['caption']*K,dxfattribs=dict(style=style_for(cap),layer='CARTOUCHE')).set_placement(norm(cell['caption'])*K)
            block.add_attdef(tag,norm(cell['value'])*K,height=self.m['cjk' if style=='SCRIPT171' else 'latin']*K,
                            dxfattribs=dict(style=style,layer='TITLES',prompt=tag))
        insert=self.ms.add_blockref(s['template']['title'],(0,0),dxfattribs=dict(layer='CARTOUCHE'))
        insert.add_auto_attribs(s['title'])
        info=s['title'];a=1.6 if self.large else 1.
        self.line((left,top-16*a),(right,top-16*a),'BORDER')
        self.text((left+6*a,top-10*a),info['NUMBER']+'   /   '+info['NAME'],5*a)
        self.text((right-142*a,top-10*a),info['VIEW']+' ANGLE   /   '+info['SCALE']+'   /   '+info['UNIT']+'   /   '+info['FORMAT'],3.5*a)

    def scene(self,step,stock):
        part=self.role=='part';L,W,T=stock;f=self.f;z=T;am=self.task['assembly_mm']
        if not part:z+=am['sleeve_height']+am['head_height']
        body,solids=load(step)
        o=locate(self.s,stock,z);self.origins=o
        frames=[('FRONT',[0,0,1],[1,0,0]),('TOP',[0,1,0],[1,0,0]),('RIGHT',[1,0,0],[0,0,-1])]
        for i,(nm,n,u) in enumerate(frames):
            view,curves=_projection(body,nm,n,u,concealed=True)
            for key,rounds in [('paths',curves),('hidden',view['rear'])]:
                layer='V0'+str(i+1)+('-HID' if key=='hidden' else '')
                for pts in view[key]:
                    if len(pts)<2:continue
                    coords=(pts+o[i])/f
                    if len(pts)==2:self.ms.add_line(*coords,dxfattribs=dict(layer=layer))
                    else:self.ms.add_lwpolyline(coords,dxfattribs=dict(layer=layer))
                for xy,r,angles in rounds:
                    centre=(o[i]+xy)/f
                    if angles:self.ms.add_arc(centre,r/f,*angles,dxfattribs=dict(layer=layer))
                    else:self.ms.add_circle(centre,r/f,dxfattribs=dict(layer=layer))
        self.dimensions(o,stock,z);self.axes(o,stock,z)
        if not part:
            self.balloons(o[0],stock)
            self.isometric(body)
        self.schedule(stock,z)

    def dimensions(self,origins,stock,zheight):
        m=self.m;K=self.k;f=self.f
        # Preserve true observations, including on inch sheets. Reference framing uses DIMPOST.
        ds=dict(dimtxt=m['latin']*K,dimexe=1.6*K,dimexo=1*K,dimasz=m['arrow']*K,dimgap=.8*K,dimlfac=1.,
                dimtad=1,dimdec=self.s['precision'],dimdsep=ord(self.cfg['regional']['decimal']),dimzin=8,
                dimscale=1.,dimtxsty='LATIN171',dimclrd=256,dimclre=256,dimclrt=256,dimlwd=-1,dimlwe=-1)
        dims=self.doc.dimstyles.new('PROJECT_171',dxfattribs=ds)
        for key in chain_points(self.task,self.s,origins,stock,zheight):
            override={'dimpost':'(<>)'} if key['role']=='reference' else {}
            d=self.ms.add_linear_dim(base=np.array(key['base'])/f,p1=key['p']/f,p2=key['q']/f,
                angle=90*key['axis'],dimstyle=dims.dxf.name,override=override,text='<>',dxfattribs=dict(layer='DIM'))
            d.render()
            self.marks.append(dict(id=key['id'],handle=d.dimension.dxf.handle))

    def axes(self,o,stock,z):
        q=self.ratio;front=o[0]*q
        features=self.req['features'];T=stock[2];am=self.task['assembly_mm']
        xs={};ys={}
        for f in features:
            x,y=f['x'],f['y'];a=f['a'];b=f['b'];kind=f['kind']
            if kind not in ('through','counterbore','slot_x','slot_y','blind'):raise ValueError('TITLE171_NO_AXIS '+kind)
            if kind=='slot_x':dx,dy=a,b
            elif kind=='slot_y':dx,dy=b,a
            else:dx=dy=b or a
            mount=self.large and any(np.allclose(p,[x,y]) for p in am['seats'])
            if mount:dx=dy=am['sleeve_d']
            cx,cy=front+np.array([x,y])*q
            for v in (np.array([1.,0.]),np.array([0.,1.])):
                reach=(dx if v[0] else dy)*q/2+2.5
                layer='AXIS-S' if 2*reach<54.5*self.m['weights'][1]/100 else 'AXIS'
                self.line([cx,cy]-reach*v,[cx,cy]+reach*v,layer)
            if not self.large:
                if kind=='counterbore':
                    # Keep a paper-space gap beyond the end of the crosshair.
                    at=[cx+(dx*q/2+4.5 if x<stock[0]/2 else -dx*q/2-10.5),cy-1.6]
                elif y<stock[1]/3 and x>stock[0]/2:at=[cx-dx*q/2-10,cy+dy*q/2+1.3]
                else:at=[cx+dx*q/2+2,cy+dy*q/2+1.3]
                self.text(at,f['id'])
            if kind.startswith('slot'):continue
            xs[x]=max(xs.get(x,0),z if mount else T);ys[y]=max(ys.get(y,0),z if mount else T)
        for x,h in xs.items():self.line(o[1]*q+[x*q,2.5],o[1]*q+[x*q,-h*q-2.5],'AXIS')
        for y,h in ys.items():self.line(o[2]*q+[2.5,y*q],o[2]*q+[-h*q-2.5,y*q],'AXIS')

    def balloons(self,o,stock):
        L,W,T=stock;am=self.task['assembly_mm'];q=self.ratio
        require(len(am['seats'])==2,'TWO_POST_LAYOUT')
        tips={1:[L/2,W-8]}
        for i,(cx,cy) in enumerate(am['seats']):
            sign=-1 if i==0 else 1
            tips[2+i]=[cx+sign*2.5,cy+5]
            tips[4+i]=[cx+sign*(am['head_d']+am['sleeve_d'])/5,cy+(am['head_d']+am['sleeve_d'])*.15]
        for row in self.task['assembly']['bom']:
            for index in row['bodies']:
                tip=(o+tips[index])*q
                c=np.array([tip[0]+{1:0,2:2,3:-2,4:-23,5:23}[index],(o[1]+W)*q+29])
                end=c+(tip-c)/np.linalg.norm(tip-c)*8
                self.line(tip,end,'CALLOUT')
                self.ms.add_circle(c*self.k,8*self.k,dxfattribs=dict(layer='CALLOUT'))
                self.ms.add_circle(tip*self.k,1.05*self.k,dxfattribs=dict(layer='CALLOUT'))
                self.text(c,str(row['item']),5,'CALLOUT',True)

    def isometric(self,body):
        n=np.array([1.,-1.,1.]);n/=np.linalg.norm(n)
        u=np.array([1.,1.,0.]);u/=np.linalg.norm(u)
        ink=resolved(body,n,u);curves=paths(ink)
        pts=np.vstack(curves);mid=(pts.max(0)+pts.min(0))/2
        w,h=self.s['paper_mm'];right=w-self.s['margin'][2];centre=[right-119,h-169]
        require(np.all(np.ptp(pts,axis=0)<[224,200]),'AXONOMETRIC_OVERFLOW')
        for p in curves:
            self.ms.add_lwpolyline((p-mid+centre)*self.k,dxfattribs=dict(layer='AUX'))
        self.text((right-223,h-287),'ISOMETRIC     /     1:1     /     REFERENCE')

    def schedule(self,stock,z):
        s=self.s;anchor,cols,height=schedules(s);x,y=anchor;w,h=s['paper_mm'];l,b,r,t=s['margin']
        key=self.task['profile'];unit=s['title']['UNIT'];fmt=self.cfg['regional']['decimal']
        a=self.task['assembly_mm']
        def num(v):
            if v is None:return '-'
            return f'{v/self.f:.{s["precision"]}f}'.rstrip('0').rstrip('.').replace('.',fmt)
        if self.role=='part':
            rows=[['FEATURE LOCATIONS     /     '+unit],['ID','CUT','X','Y','A','B','Z']]
            tags={'through':'THRU','counterbore':'CB','slot_x':'S-X','slot_y':'S-Y','blind':'BLIND'}
            for j,f in enumerate(self.req['features']):
                cols1=[num(f[i]) for i in ('x','y','a','b','depth')]
                if any(np.allclose(pt,[f['x'],f['y']]) for pt in a['seats']):cols1[0]='DIM'
                if f['kind'] in ('through','slot_x','slot_y'):cols1[-1]='THRU'
                rows.append([f['id'],tags[f['kind']],*cols1])
            lines=['XY    STOCK LOWER LEFT','DIM    SEE LOCATION CHAIN','A    THROUGH / BLIND DIA',
                   'CB    BORE DIA B, DEPTH Z','S-X    OVERALL A, WIDTH B','Z    DEPTH FROM FRONT',
                   '(  )    REFERENCE ONLY']
            for i,msg in enumerate(lines):self.text([x+1,y-height*len(rows)-13-i*10],msg)
            self.text([l+6,b+13],'REVIEW ONLY   /   PROCESS DATA NOT SET')
            self.text([l+6,b+25],'DATUM   /   STOCK LOWER LEFT')
        else:
            rows=[['PARTS LIST'],s['template']['columns']]
            for p in self.task['assembly']['bom']:
                rows.append([str(p['item']),p['number'],p['name'],str(len(p['bodies'])),p['material']])
            self.text([x+52,y+90],'ASSEMBLY NOTES    /    '+unit)
            for i,msg in enumerate(['01   BALLOONS IDENTIFY INSTANCES','02   (  )   REFERENCE ONLY','03   EMPTY FIELDS UNASSIGNED']):
                self.text([x+52,y+71-i*15],msg)
            self.text([l+9,b+12],'REVIEW ONLY    /    NO PRODUCTION APPROVAL')
        self.native.update(table=(np.array(anchor)*self.k).tolist(),widths=cols,rows=rows,rowHeight=height,
                           tableStyle='SCRIPT171' if self.large else 'LATIN171',tableFont=self.m['latin'])

    def draft(self,step,req,folder):
        self.req=req;folder.mkdir(parents=True,exist_ok=False)
        self.frame();self.scene(step,req['stock_mm'])
        self.doc.saveas(folder/'draft.dxf')
        write(folder/'native-plan.json',self.native)
        write(folder/'locations.json',dict(origins=self.origins.tolist(),dims=self.marks,source=sha(step)))


def export(t,root,role,dll):
    import brief161parse
    cfg=check(t,root);model=read(root/'model.json');step=root/(role+'.step')
    require(sha(step)==model[role],'SOURCE_CHANGED')
    req=brief161parse.parse(t['brief'],t['profile'],t['projection'])
    folder=root/role
    plate=Sheet(cfg,t,role)
    plate.draft(step,req,folder)
    from draftguard180 import observe
    observation=observe(folder/'draft.dxf',phase='draft',limit=5)
    write(folder/'draft-observation.json',observation)
    require(observation['status']=='REVIEW','DRAFT_RISK')
    if dll:
        render(folder,dll)
        reopened=observe(folder/'native/readback.dxf',baseline=folder/'draft.dxf',phase='final',limit=5)
        write(folder/'reopen-observation.json',reopened)
        require(reopened['status']=='REVIEW','READBACK_RISK')


def render(folder,dll):
    n=folder/'native'
    backend(folder/'draft.dxf',n,read(folder/'native-plan.json'),dll)
    write(folder/'sealed.json',{k:sha(n/k) for k in ('sheet.dwg','readback.dxf','measured.json','sheet.pdf')})
    subprocess.run(['pdftoppm','-singlefile','-scale-to','2580','-png',n/'sheet.pdf',n/'sheet'],
                   check=True,capture_output=True,timeout=120)
