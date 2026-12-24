"""Local 1.6.3 test corpus. Work only on fresh folders, never overwrite a master."""
from pathlib import Path
import json,sys,argparse,subprocess
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'cad/cad-draw-2d/scripts'))
CASES={'CN':('XVC358','XAT61'),'ISO':('XAT12','XFC237'),'EN':('XVU31','XVU160'),
       'DE':('XAT43','XAF149'),'UK':('XVU473','XUM113'),'US':('XVU157','XMJ28'),'JP':('XAT10','XVU29')}
FAULTS={'CN':'cut','ISO':'replace','EN':'extra','DE':'hatch','UK':'shift','US':'visible','JP':'hidden'}
NAMES={'visible':'删除可见轮廓','hidden':'删除隐藏线','cut':'删除剖切轮廓','extra':'叠画重复线',
       'replace':'等数替换轮廓','hatch':'删除剖面填充','shift':'平移轮廓 0.35 mm','reverse':'反向等价线','control':'未改对照'}
def read(path):
    return json.loads(path.read_text('utf-8-sig'))
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
def mutate(doc,kind):
    from audit156 import poly
    import numpy as np
    m=doc.modelspace()
    if kind=='control':return {'kind':kind}
    unit=25.4 if doc.units==1 else 1.
    def eligible(e):
        layer=e.dxf.layer
        if kind=='hatch':return e.dxftype()=='HATCH'
        if e.dxftype() not in ('LINE','LWPOLYLINE'):return False
        if kind=='hidden':return layer.endswith('-HID')
        if kind=='cut':return layer=='V04-CUT'
        return layer in ['V01','V02','V03'] and (kind!='reverse' or e.dxftype()=='LINE' or not e.closed)
    def length(e):
        return sum(np.linalg.norm(np.diff(poly(e),axis=0),axis=1))*unit if kind!='hatch' else 0.
    items=sorted([e for e in m if eligible(e)],key=length,reverse=True)
    if not items:raise LookupError(kind)
    e=items[0];info=dict(kind=kind,handle=e.dxf.handle,layer=e.dxf.layer,entity=e.dxftype(),length_mm=length(e))
    if kind=='reverse':
        if e.dxftype()=='LINE':e.dxf.start,e.dxf.end=e.dxf.end,e.dxf.start
        else:e.set_points(e.get_points()[::-1])
    elif kind=='shift':e.translate(.35/unit,0,0)
    elif kind=='extra':m.add_entity(e.copy())
    elif kind=='replace':
        e,other=next((a,b) for a in items for b in items if b.dxf.layer==a.dxf.layer and abs(length(b)-length(a))>.001)
        info.update(handle=e.dxf.handle,layer=e.dxf.layer,entity=e.dxftype(),length_mm=length(e))
        info['copy_handle']=other.dxf.handle
        m.delete_entity(e);m.add_entity(other.copy())
    elif kind in ['hatch','visible','cut','hidden']:m.delete_entity(e)
    else:raise ValueError(kind)
    return info
def gate(fn,*args):
    try:fn(*args)
    except (ValueError,AssertionError,RuntimeError) as ex:
        return str(ex)[:186] or type(ex).__name__
    return ''
def replay(h,k):
    import ezdxf
    from draft_check import check_geometry
    p=h/'master'/k/'1';plan=read(p/'proof.json');out=[]
    for mode in NAMES:
        doc=ezdxf.readfile(p/'native/readback.dxf')
        try:row=mutate(doc,mode)
        except (LookupError,StopIteration):out.append(dict(kind=mode,skip=True));continue
        issue=gate(check_geometry,plan,doc)
        out.append(dict(**row,issue=issue,expected=(mode not in ['control','reverse'])))
    save(h/'replays'/(k+'.json'),out)
    print(k,'memory',[(d['kind'],d.get('issue','skip')[:22]) for d in out],flush=True)
def fault(h,k,dll,mode):
    import ezdxf
    from draft_check import check_page
    from native14 import backend,digest
    from audit157 import geometry
    case=h/'master'/k;p=case/'1';status=read(case/'status.json');plan=read(p/'proof.json')
    if status['status']!='NATIVE_REVIEW':raise ValueError(k+' master hold')
    dst=h/'faults'/k;nat=dst/'native'
    doc=ezdxf.readfile(p/'draft.dxf')
    row=mutate(doc,mode)
    dst.mkdir(exist_ok=False,parents=True)
    doc.saveas(dst/'draft.dxf')
    backend(dst/'draft.dxf',nat,plan['native'],dll)
    issue=gate(check_page,nat,plan,True)
    iso=gate(geometry,h/'samples'/(k+'.step'),nat,status['profile'],status['projection'],read(case/'route.json'))
    subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','1800',nat/'sheet.pdf',nat/'sheet'],check=True,capture_output=True,timeout=90)
    save(dst/'result.json',dict(**row,profile=status['profile'],transport=issue,step=iso,
         hash=digest(nat/'sheet.dwg'),control=digest(p/'native/sheet.dwg'),expected=True,approved=False))
    print(k,mode,'DWG',issue,'STEP',iso,flush=True)
def preflight(h,k,tag):
    """Plan and independently compare one candidate before invoking AutoCAD."""
    from model157 import inventory,plan,views,decode
    from native14 import digest
    import oracle157,shapely as sh
    dest=h/'pre'/(k+'_'+tag+'.json')
    if dest.exists():raise FileExistsError(dest)
    variant,legs=map(int,tag.split('_'))
    step=h/'samples'/(k+'.step')
    record=dict(name=k,ok=False)
    try:
        src=inventory(step);route=plan(src,variant,legs)
        if route['source']!=digest(step):raise ValueError('SOURCE_CHANGED')
        record.update(route=route,faces=src[4]['faces'],solids=len(src[1]))
        vs=views(src,route);matrix,bands=decode(src,route)
        record['counts']=[len(x['paths']) for x in vs]
        def edges(v):return sh.union_all([sh.LineString(p) for p in v['paths']])
        rings=[sh.Polygon(r['outer'],r['holes']) for r in vs[3]['rings']]
        section=oracle157.check(step,matrix,bands,rings,edges(vs[3]))
        record['sec']=[section['rear_mm'],section['cut_bodies']]
        for v in vs[:3]:
            record['stage']=v['name']
            oracle157.view(step,v['frame'],edges(v))
        record['ok']=True
    except Exception as exc:
        record['error']=type(exc).__name__+' '+str(exc)[:260]
        raise
    finally:save(dest,record)
def master(h,k,dll,region,tag):
    from draft157 import build,finish
    profile=region+'-M';angle='third' if region in ['UK','US','JP'] else 'first'
    d=read(h/'pre'/(k+'_'+tag+'.json'))
    if not d['ok'] or d['name']!=k:raise ValueError('precheck required')
    step=h/'samples'/(k+'.step');dst=h/'master'/k
    result=build(step,dst,profile,k,angle,dll,d['route'],revision='1.6.0')
    if result['status']=='PENDING_AUDIT':result=finish(step,dst,profile,angle,d['route'],'1.6.0')
    else:save(dst/'status.json',result)
    print(k,result['status'],result.get('reason',''),flush=True)
def narrow_void(m,index=0):
    """Higher-resolution independent target for narrow inner rings in this corpus."""
    import ezdxf,numpy as np,shapely as sh,tempfile
    from PIL import Image
    from audit156 import poly
    doc=ezdxf.readfile(m/'readback.dxf');s=doc.header['$LTSCALE']
    shape=[sh.Polygon(np.array(p.vertices)[:,:2]/s) for e in doc.modelspace().query('HATCH') for p in list(e.paths)[1:]][index]
    shell=shape.buffer(-.30)
    for e in doc.modelspace():
        if e.dxftype()=='LINE' or (e.dxftype()=='LWPOLYLINE' and not e.closed):
            shell=shell.difference(sh.LineString(poly(e)/s).buffer(.32))
    if shell.is_empty:raise ValueError('empty')
    x,y,X,Y=shape.bounds;f=40
    x0,y0=int(x*f)-10,int((297-Y)*f)-10
    w,hh=int((X-x)*f)+21,int((Y-y)*f)+21
    with tempfile.TemporaryDirectory() as tmp:
        prefix=Path(tmp)/'void'
        subprocess.run(['pdftoppm','-singlefile','-r','1016','-gray','-x',str(x0),'-y',str(y0),'-W',str(w),'-H',str(hh),str(m/'sheet.pdf'),prefix],check=True)
        from io import BytesIO
        with Image.open(BytesIO(prefix.with_suffix('.pgm').read_bytes())) as im:ink=np.asarray(im)<198
    xx,yy=np.meshgrid(np.arange(w),np.arange(hh))
    valid=sh.contains_xy(shell,(xx+x0+.5)/f,297-(yy+y0+.5)/f)
    stats=dict(dpi=1016,margin=.30,valid=int(valid.sum()),dark=int(ink[valid].sum()))
    return stats

def rebuild_hatch(h,k,dll):
    """Revise only the verified inner-loop hatch style, then reopen and audit the entire set."""
    import shutil,ezdxf
    from draft157 import finish
    from native14 import backend,digest
    from draft_check import check_page
    from print163 import voids
    src=h/'master'/k;dst=h/'fixed'/'master'/k
    data=read(src/'status.json')
    if data['status']!='NATIVE_REVIEW':raise ValueError('Parent was incomplete')
    step=h/'fixed/samples'/(k+'.step');step.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(h/'samples'/(k+'.step'),step)
    dst.mkdir(parents=True,exist_ok=False)
    for name in ['build.json','inventory.json','route.json']:shutil.copyfile(src/name,dst/name)
    for p in data['pages'][1:]:
        name=str(p['page']);shutil.copytree(src/name,dst/name)
    loc=dst/'1';nat=loc/'native';loc.mkdir()
    shutil.copyfile(src/'1/proof.json',loc/'proof.json')
    proof=read(loc/'proof.json')
    doc=ezdxf.readfile(src/'1/draft.dxf')
    changed=0
    for e in doc.modelspace().query('HATCH'):
        if len(e.paths)>1:
            e.dxf.hatch_style=0;changed+=1
    if not changed:raise ValueError('No inner loops')
    doc.saveas(loc/'draft.dxf')
    ck=dict(initial=check_page(loc,proof,False))
    backend(loc/'draft.dxf',nat,proof['native'],dll)
    ck.update(native=check_page(nat,proof,True),dwg_hash=digest(nat/'sheet.dwg'),
              pdf_hash=digest(nat/'sheet.pdf'),readback_hash=digest(nat/'readback.dxf'))
    save(loc/'checks.json',ck)
    subprocess.run(['pdftoppm','-singlefile','-png','-scale-to','1800',nat/'sheet.pdf',nat/'sheet'],check=True,capture_output=True,timeout=90)
    after=ezdxf.readfile(nat/'readback.dxf')
    rings=[e for e in after.modelspace().query('HATCH') if len(e.paths)>1]
    if len(rings)!=changed or any(e.dxf.hatch_style!=0 for e in rings):raise ValueError('Style lost')
    pixels=voids(after,nat/'sheet.pdf')
    save(dst/'voids.json',dict(checks=pixels,changed=changed,parent_sha256=digest(src/'1/native/sheet.dwg'),
               current_sha256=ck['dwg_hash'],sampleable=bool(pixels),approved=False))
    result=finish(step,dst,data['profile'],data['projection'],read(dst/'route.json'),'1.6.0')
    print(k,result['status'],pixels,result.get('reason',''),flush=True)
    if result['status']!='NATIVE_REVIEW':raise ValueError(k+' audit failed')

def detail_groups(plan,ids):
    """Pack small views in pairs only if both projections stay above legibility limits."""
    from reading157 import select_layout
    boxes=[v['bounds'] for v in plan['views']]
    left=[i-1 for i in ids]
    while left:
        first=left.pop(0)
        candidates=[]
        for j in left:
            s,_,_=select_layout(boxes,plan['profile'],(first,j))
            spans=[[abs(b-a)/s for a,b in zip(*boxes[i])] for i in (first,j)]
            if s<plan['scale'] and all(max(z)>=49 and min(z)>=17 for z in spans):
                candidates.append((s,j))
        if candidates:
            _,j=min(candidates);left.remove(j)
            yield (first,j)
        else:yield (first,)
def detail(h,k,dll):
    import reading157
    from legibility157 import analyze
    case=h/'master'/k
    ids=read(case/'readability.json')['pages'][0]['tiny_views']
    if not ids:return
    dest=h/'details'/k;dest.mkdir(parents=True,exist_ok=False)
    plan,doc=reading157.validated_master(case)
    axes=reading157.local_axes(doc,plan['scale'],25.4 if doc.units==1 else 1.,plan['views'])
    checks=[]
    pairs=list(detail_groups(plan,ids))
    for n,pair in enumerate(pairs,1):
        f=dest/str(n)
        a=reading157.render(case,f,pair,n,doc,plan,axes,dll,0)
        checks.append(dict(**a,ids=[i+1 for i in pair],readability=analyze(f)))
        save(dest/'result.json',dict(status='REVIEW' if len(checks)==len(pairs) else 'PENDING',pages=checks,approved=False))
        print(k,'detail',n,a['views'],checks[-1]['readability']['flags'],flush=True)
def supplement(h,k,dll):
    from reading157 import validated_master,validate
    from layout158 import page,axes,add_axes,dimensions
    from detail158 import export
    import shapely as sh
    src=h/'master'/k
    prior=h/'details'/k
    sequence=1+len(read(src/'status.json')['pages'])+len(read(prior/'result.json')['pages'])
    if k!='XUM113':
        from tiles159 import run
        return run(src,prior,h/'strip'/k,dll,sequence)
    m,doc=validated_master(src)
    p=page(m,k+'   /   RIGHT',.05,'VIEW DETAIL',sequence)
    p.master_scale=m['scale']
    for ent in p.entities:
        if ent.get('value')=='REV   1.5.8':ent['value']='REV   1.6.0'
    p.notes=['REV   1.6.0' if t=='REV   1.5.8' else t for t in p.notes]
    p.text(33,258,'03   RIGHT   /   FULL VIEW',4.2)
    p.text(300,278,'MASTER 01',3.5)
    v=m['views'][2]
    q=p.locate(v,[220,148])
    reference=axes(doc,m,2)
    add_axes(p,reference,q['origin'])
    dimensions(p,q,v['exact_box'],[sh.LineString(a/p.s) for a in reference],True)
    p.routes.append(dict(master=k,ids=[2]))
    out=h/'micro'/k
    export(p,out,dll)
    data=validate(src,out,[2])
    save(out/'result.json',data)
    return data

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['preflight','master','fault','replay','detail','rebuild-hatch','supplement'])
    parser.add_argument('keys',nargs='+')
    parser.add_argument('--root',type=Path,default=PROJECT/'runs/1.6.3/corpus')
    parser.add_argument('--dll',type=Path,default=PROJECT/'runs/1.5.7/bin/CadReview14.dll')
    opts=parser.parse_args()
    import re
    for arg in opts.keys:
        if not re.fullmatch(r'(?:CN|ISO|UK|US|JP|EN|DE)=X[A-Z]{2}[0-9]+(?:/[A-Za-z0-9_]+)?',arg):parser.error(arg)
        reg,pair=arg.split('=');k,_,name=pair.partition('/')
        if opts.action=='supplement':print(supplement(opts.root,k,opts.dll))
        elif opts.action=='rebuild-hatch':rebuild_hatch(opts.root,k,opts.dll)
        elif opts.action=='preflight':preflight(opts.root,k,name or '0_3')
        elif opts.action=='master':master(opts.root,k,opts.dll,reg,name or '0_3')
        elif opts.action=='replay':replay(opts.root,k)
        elif opts.action=='fault':fault(opts.root,k,opts.dll,name or FAULTS[reg])
        elif opts.action=='detail':detail(opts.root,k,opts.dll)
