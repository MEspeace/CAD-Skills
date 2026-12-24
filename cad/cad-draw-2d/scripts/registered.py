"""Generate editable A3 review sheets for a specified STEP route or two IFC cutting planes."""
import sys,argparse,re
from pathlib import Path
from native14 import read,write,digest,backend
import cad,ezdxf,numpy as np,shapely as sh
from ifc_cut import extract,grouped
from model_reference import witness
from repair_views import restore
cards=read(Path(__file__).resolve().parents[1]/'references/profiles.json')
def dimensions(g):
    return np.diff(np.array(g.bounds).reshape(2,2),axis=0)[0]
def cut_data(model,job):
    key=job['profile']
    if job.get('source_sha256') and job['source_sha256']!=digest(model):raise ValueError('different model revision')
    if key.endswith('-M') and job['kind']=='step':
        from derive14 import g,load,projection,cut
        body,solids=load(model)
        if len(solids)!=1:raise ValueError('one solid required')
        route=job['route'];u,v,z=np.array(route['axes'])
        rings,back,_=cut(solids[0],route)
        front=grouped(projection(body,z,u))
        side=grouped(back+[c for q in rings for c in [q['outer']]+q['holes']])
        info=dict(rings=rings,faces=len(list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))),kind=route['kind'])
        return [front,side],dict(kind='step',route=route),info
    if key.endswith('-A') and job['kind']=='ifc':
        planes=job['planes']
        if len(planes)!=2 or planes[0]['axis']!=2 or planes[1]['axis'] not in (0,1):raise ValueError('XY plan and one vertical section required')
        edges,evidence=extract(model,planes,'mesh')
        if evidence['failures'] or evidence['no_representation']:raise ValueError('incomplete mesh evidence')
        return edges,dict(kind='ifc',planes=planes),dict(count=[len(rows) for rows in evidence['cut_ids']])
    raise ValueError('profile/model mismatch')
def pieces(g):
    for ln in sh.get_parts(g):
        if ln.geom_type not in ('LineString','LinearRing') or ln.length<1e-5:continue
        a=np.asarray(ln.coords);lengths=np.linalg.norm(np.diff(a,axis=0),axis=1)
        # Keep short curved chains as polylines. Separate machining edges and wall runs.
        keep=2.5 if g.length<5000 else 140.
        if len(a)==2:yield a;continue
        start=0
        for i in np.where(lengths>=keep)[0]:
            if i>start:yield a[start:i+1]
            yield a[i:i+2];start=i+1
        if start<len(a)-1:yield a[start:]
def prepare(model,job,title,folder):
    key=job['profile']
    if key not in cards or not re.fullmatch('[A-Za-z0-9 _.-]{1,26}',title):raise ValueError('profile or short ASCII title required')
    region=key.split('-')[0];mech=key.endswith('-M');us=region=='US'
    views,proof,info=cut_data(model,job)
    widths=[(190,144),(143,138)]
    dims=[dimensions(v) for v in views]
    need=max(np.max(dims[i]/widths[i]) for i in range(2))
    scales=[(.125,'8:1'),(.2,'5:1'),(.25,'4:1'),(1/3,'3:1'),(.4,'5:2'),(.5,'2:1'),(1,'1:1'),(1.5,'2:3'),(2,'1:2'),(2.5,'2:5'),(3,'1:3'),(5,'1:5')]
    scales+=[(x,'1:'+str(x)) for x in [30,50,75,90,100,120,125,150,175,180,200,240,250,300,350,360,400,450,500,600,750,1000]]
    if need>=scales[-1][0]:raise ValueError('sheet is too small for views')
    scale,ratio=next(s for s in scales if s[0]>need)
    unit=25.4 if us else 1.;s=scale/unit
    positions=np.array([[144,155],[332,155]],float)
    origins=[centre*scale-np.mean(np.array(geo.bounds).reshape(2,2),axis=0) for geo,centre in zip(views,positions)]
    proof.update(source_sha256=digest(model),profile=key,unit='in' if us else 'mm',
        origin_mm=[list(x) for x in origins],managed_layers=['MC-PRIMARY','MC-SECTION'],scale=scale,
        source_revision='SRC-'+digest(model)[:12],scope='generated views only',card=cards[key]['reference'])
    if mech:proof['section']=info['kind']
    E=[]
    def add(k,**kwargs):E.append(dict(id='a'+str(len(E)),type=k,**kwargs))
    def line(x,y,X,Y,layer='fine'):add('line',p=[x*scale,y*scale],q=[X*scale,Y*scale],layer=layer)
    def txt(x,y,t,h=3.4):add('text',value=t,height=(3.5 if key=='CN-M' else h)*scale,p=[x*scale,y*scale])
    def rect(x,y,X,Y,layer='outline'):
        add('polyline',points=[[a*scale,b*scale] for a,b in [(x,y),(X,y),(X,Y),(x,Y)]],closed=True,layer=layer)
    def dim(i,k,offset):
        geo=views[i];q=np.array(geo.bounds).reshape(2,2)+origins[i]
        points=np.array(sh.get_coordinates(geo))+origins[i]
        ends=[]
        for limit in q[:,k]:
            pts=points[abs(points[:,k]-limit)<.0001]
            ends.append(pts[np.argmin(pts[:,1-k])])
        base=q.mean(0);base[1-k]=q[0,1-k]-offset*scale
        add('linear',p=ends[0].tolist(),q=ends[1].tolist(),base=base.tolist(),angle=k*90)
    rect(25,5,415,292);line(25,262,415,262,'outline');line(25,47,415,47,'outline')
    line(249,5,249,47);line(345,5,345,47);line(249,24,415,24)
    txt(34,276,'CAD    /    '+key+'     '+title.upper(),4.3)
    txt(328,276,'3D   /   CHECK   01')
    txt(33,246,'01    '+('PROJECTED VIEW' if mech else 'HORIZONTAL CUT'))
    txt(263,246,'02    '+('A-A   /   '+info['kind'].upper() if mech else 'B-B   /   VERTICAL CUT'))
    txt(33,31,'MODEL   /   '+proof['source_revision'])
    txt(33,15,'REVIEW ONLY   /   VERIFY BEFORE ISSUE' if not cards[key]['hold'] else 'HOLD   /   CONFIRM ADOPTED EDITION')
    txt(256,32,key+'    /    01 - 01');txt(256,13,'A3    '+ratio+'    '+proof['unit'])
    txt(352,32,'QA   /   B');txt(352,13,'REVIEW' if not cards[key]['hold'] else 'HOLD')
    if not mech:
        ha,va=proof['planes'];axis='XY'[va['axis']]
        txt(33,55,'Z = '+str(round(ha['level_mm'],2))+' mm   /   '+str(info['count'][0])+' CUT OBJECTS',2.8)
        txt(263,55,axis+' = '+str(round(va['level_mm'],2))+' mm   /   '+str(info['count'][1])+' OBJECTS',2.8)
    else:
        txt(34,55,str(info['faces'])+' B-REP FACES    /    VISIBLE EDGES',2.8)
        txt(259,55,'STUDY   /   '+str(len(info['rings']))+' MATERIAL REGIONS',2.8)
    dim(0,0,13);dim(0,1,12);dim(1,0,13)
    data=dict(profile=key,purpose='External model review',template='Research A3',sheet='A3',unit='mm',output_unit=proof['unit'],scale=ratio,
         standards=list(cards[key]['standards']),weights_mm=[.5,.25],binding='left',margins_mm=[25,5,5,5],
         decimals=4 if us else 2,decimal_mark=',' if region=='DE' else '.',revision='B')
    if mech:
        data.update(view_scope='single',gps_basis='Unspecified / check',gdt_basis='No tolerance inference',country='FR' if region=='EN' else region,precision=str(data['decimals'])+' digits',fit_basis='No fit data',japanese_font='MS Gothic')
        if region=='CN':data['cn']={'kind':'study'}
    else:
        data.update(country='FR' if region=='EN' else region,national_basis='Review pending',datum='IFC world origin',cut_plane=str(proof['planes'][0]['level_mm'])+' mm',storey='Check IFC elevation',elevation_unit='m',layer_map='Managed geometry',zone='study',drawing_level='study',phase='existing',display_unit=data['output_unit'],sheet_id='A-01',japanese_font='MS Gothic',grid='X,Y')
    job=dict(project=data,entities=E);base=folder/'input.dxf'
    pre=cad.render(job,base);doc=ezdxf.readfile(base);m=doc.modelspace()
    for layer,weight in [('MC-PRIMARY',35),('MC-SECTION',35),('USER-NOTES',25),('CUT-GUIDE',18),('MATERIAL',18)]:
        doc.layers.add(layer,color=7,lineweight=weight)
    for ix,(view,layer,origin) in enumerate(zip(views,proof['managed_layers'],origins)):
        for segment in pieces(view):
            p=(segment+origin)/unit
            if len(p)==2:en=m.add_line(p[0],p[1],dxfattribs={'layer':layer})
            else:en=m.add_lwpolyline(p,dxfattribs={'layer':layer})
    if mech:
        for r in info['rings']:
            h=m.add_hatch(color=256,dxfattribs={'layer':'MATERIAL'});h.set_pattern_fill('ANSI31',scale=.86*s,color=256)
            for j,loop in enumerate([r['outer']]+r['holes']):
                h.paths.add_polyline_path((np.array(loop)[:-1]+origins[1])/unit,is_closed=True,flags=1 if j==0 else 0)
        marked=(np.array(proof['route']['path'])+origins[0])/unit
        m.add_lwpolyline(marked,dxfattribs={'layer':'CUT-GUIDE','linetype':'CENTER'})
        for pt in [marked[0],marked[-1]]:m.add_text('A',height=3*s,dxfattribs={'layer':'CUT-GUIDE'}).set_placement(pt+[1.4*s,2.0*s])
    else:
        cut=proof['planes'][1];a=cut['axis'];q=np.array(views[0].bounds).reshape(2,2)
        q[:,a]=cut['level_mm'];q[:,1-a]+=[-4*scale,4*scale]
        q=(q+origins[0])/unit
        m.add_line(q[0],q[1],dxfattribs={'layer':'CUT-GUIDE','linetype':'CENTER'})
        for pt in q:m.add_text('B',height=3*s,dxfattribs={'layer':'CUT-GUIDE'}).set_placement(pt+[1.4*s,2*s])
    m.add_text('CHECK CLEARANCES',height=2.5*s,dxfattribs={'layer':'USER-NOTES'}).set_placement((159*s,31*s))
    m.add_line((157*s,29*s),(203*s,29*s),dxfattribs={'layer':'USER-NOTES'})
    doc.saveas(base)
    write(folder/'view.json',proof);write(folder/'project.json',data)
    write(folder/'sheet.json',dict(scale=s,frames=[],rows=[],widths=[],table=[0,0]))
    return dict(profile=key,review=pre['review'],sizes=[v.tolist() for v in dims],scale=scale,entities=len(m))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('--job',type=Path,required=True)
    parser.add_argument('--title',default='Model review')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--dwg',action='store_true')
    parser.add_argument('--dll',type=Path)
    args=parser.parse_args();folder=args.out;folder.mkdir(exist_ok=False,parents=True)
    try:
        original=digest(args.model)
        info=prepare(args.model,read(args.job),args.title,folder)
        if digest(args.model)!=original:raise ValueError('model revision changed during generation')
        view=read(folder/'view.json')
        refs,proof,tol=witness(args.model,view)
        result=restore(folder/'input.dxf',folder/'unused.dxf',view,refs,tol)
        result.update(model=proof,profile=info['profile'])
        if args.dwg and result['status']=='MATCHED_SCOPE':
            backend(folder/'input.dxf',folder/'native',read(folder/'sheet.json'),args.dll)
            result['reopened']=restore(folder/'native/readback.dxf',folder/'unused.dxf',view,refs,tol)
            result['status']=result['reopened']['status']
    except Exception as exc:result=dict(status='HOLD',reason=str(exc),certified=False)
    write(folder/'drawing-review.json',result)
    print(result['status'],result.get('reason',''))
    return 2 if result['status']=='MATCHED_SCOPE' else 1
if __name__=='__main__':sys.exit(main())
