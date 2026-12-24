"""Independent observer for the controlled offset sheet family. Never reads mutation keys, plans or benchmark truth."""
from pathlib import Path
from collections import Counter
import traceback,sys,re,time,json,math,functools
import numpy as np,ezdxf,shapely as sh
from ledger import tokenize_model,drawing,require,save,read,digest,hashjson
from audit156 import poly
from intent_marks import dims
from audit157 import route_read,checks_axes
from sizecheck157 import verify_table
import oracle157,hidden170
from derive14 import load

# Frozen external policy. A required row cannot be removed by a view parser.
CODES=('ID','UNITS','ANGLE','COUNT','ROUTE','SIZE','FRONT','TOP','RIGHT','SECTION','FILL','NOTE')
LABELS=['图名与版次','单位与图幅','投影方向','实体与剖切段数','剖切位置与表格','尺寸实测','主视轮廓与隐线','俯视轮廓与隐线','右视轮廓与隐线','剖切边与后方边','剖面材料','设计指令权限']
def check(fn,*args):
    try:fn(*args);return None
    except Exception as ex:return str(ex)[:220] or type(ex).__name__
def roundn(x):return round(float(x),6)
def deficit(a,b,eps=.025):
    g=a.difference(b.buffer(eps,quad_segs=12)) if not a.is_empty else a
    return roundn(g.length),None if g.is_empty else [roundn(z) for z in g.bounds]
def longest(a,b):
    if a.is_empty:return 0.
    # Run the independent hidden-line support test; record actual unsupported segment length.
    try:return roundn(hidden170.support(a,b,'OBS'))
    except ValueError as e:
        match=re.search('gap_mm=([.0-9]+)',str(e))
        if not match:raise
        return float(match[1])
def signature(data):
    return sh.normalize(sh.set_precision(sh.LineString(data),1.e-8)).wkb

@functools.lru_cache(9)
def context(path,sha,routekey):
    route=json.loads(routekey)
    solids,boxes,_=oracle157._scene(path,sha)
    u,n=[np.eye(3)['XYZ'.index(z)] for z in route['axes']]
    v=np.cross(n,u);f=np.array([u,v,n])
    raw=np.vstack([boxes[:,0].min(0),boxes[:,1].max(0)])
    lo,hi=np.sort(raw@f.T,axis=0)
    frames=[f,np.array([u,-n,v]),np.array([-n,v,u])]
    xyz=load(path)[0]
    projection=[]
    for frame in frames:
        main,seams,_=oracle157._projection((path,sha),tuple(frame.flat),.025)
        projection.append((main,sh.union_all([main,seams]),hidden170.behind(xyz,frame)))
    cuts=[lo[0]-1]+route['turns']+[hi[0]+1]
    bands=[[x,y,z] for x,y,z in zip(cuts,cuts[1:],route['levels'])]
    legs=oracle157._bands(bands,lo[0],hi[0],.025)
    material,rim,rear,seams,stats,join=oracle157._section((path,sha),tuple(f.flat),legs,.025)
    return (solids,lo,hi,frames,projection,legs,material,rim,rear,seams)

def observe(step,job,loc,doc,records,dr):
    key=job['profile'];f=25.4 if job['unit']=='in' else 1.;s=job['scale']
    sha=digest(step);route=job['route'];require(route['source']==sha,'STALE_STEP')
    solids,lo,hi,frames,projs,bands,material,rim,rear,seams=context(str(step.resolve()),sha,json.dumps(route,sort_keys=True))
    a,b,c=(lo+hi)/2
    x,X,y,Y=(99,237,97,210) if job['angle']=='third' else (237,99,210,97)
    org=np.array([[x,y],[x,Y],[X,y],[X,Y]])*s-np.array([[a,b],[a,-c],[-c,b],[a,-c]])
    handles=dr['L3'];clauses={};facts={};links={};diag={};notes=[]
    def put(k,valid,data,refs,reason=''):
        require(k not in clauses,'DUPLICATE_RULE')
        clauses[k]='REVIEW_AI' if valid is None else 'OK' if valid else 'FLAG'
        facts[k]=data;links[k]=list(dict.fromkeys(refs))
        if reason:diag[k]=reason
    def textrows(pred):
        return {e['id']:' '.join(e['text'].split()) for e in records if e['kind']=='TEXT' and pred(' '.join(e['text'].split()))}
    text=[e['text'] for e in records if e['kind']=='TEXT']
    def pair(k,wanted,pred,more=True,extras=None):
        o=textrows(pred)
        got=sorted(o.values());want=sorted(wanted)
        put(k,got==want and more,dict(spec=want,read=got,**(extras or {})),list(o))
    # Title identified by placement in the fixed sheet family, independently from title spelling.
    names={e['id']:' '.join(e['text'].split()) for e in records if e['kind']=='TEXT' and
           e['box'][0]*f/s<115 and e['box'][1]*f/s>270}
    names.update(textrows(lambda t:t.startswith('REV ')))
    expect=sorted([job['name'],'REV '+job['revision']])
    put('ID',sorted(names.values())==expect,dict(spec=expect,read=sorted(names.values())),list(names))
    unit=job['unit'].upper();fmt=job['format']
    pair('UNITS',[key+' / '+unit,'FORMAT '+fmt],lambda t:t.startswith('FORMAT ') or t.startswith(key+' / ') and not t.endswith('01'),
         doc.units==(1 if f>1 else 4) and abs(doc.header['$LTSCALE']*f-s)<.000001,
         dict(insunits=doc.units,mm_per_unit=f,model_mm_per_paper_mm=s,measured_scale=roundn(doc.header['$LTSCALE']*f)))
    axes=route['axes']
    pair('ANGLE',[job['angle'].upper()+' ANGLE','U +'+axes[0]+' N +'+axes[1]],lambda t:t.endswith(' ANGLE') or t.startswith('U +'))
    pair('COUNT',[str(len(solids))+' BODY / '+str(len(bands))+' CUT LEGS'],lambda t:' BODY / ' in t,job['count']==len(solids))
    tabs=[x for x in records if x['kind']=='TABLE'];require(len(tabs)==1,'TABLE_COUNT')
    tab=tabs[0];actual=tab['rows'][2:]
    cutrows=[[roundn(max(i,lo[0])-lo[0]),roundn(min(j,hi[0])-lo[0]),roundn(l-lo[1])] for i,j,l in bands]
    rc=check(route_read,loc,doc,text,f,s,org[0],lo,hi,route)
    refs=[tab['id']]+[e.dxf.handle for e in doc.modelspace().query('LWPOLYLINE[layer=="center"]')]
    put('ROUTE',not rc,dict(spec_mm=cutrows,table_with_index=actual,mm_per_unit=f,rounding_mm=roundn(.00005001*f+.000004)),refs,rc)
    ms=[e for e in records if e['kind']=='DIM']
    vals=[roundn(e['measure']*f) for e in ms]
    expected=[roundn(y) for y in hi-lo]
    dimerr=check(dims,doc,f)
    ok=len(vals)==3 and np.allclose(sorted(vals),sorted(expected),rtol=0,atol=.0001) and not dimerr
    put('SIZE',ok,dict(model_extents_mm=expected,native_mm=vals,display=[e['values'] for e in ms],mm_per_unit=f),[x['id'] for x in ms],dimerr)
    rows=[[],[],[],[]];hids=[[],[],[]];loops=[];seen=set();copies=[0]*4;issues=[]
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer.startswith('V'):
            require(layer in ('V01','V02','V03','V01-HID','V02-HID','V03-HID','V04-CUT','V04-BACK'),'UNSUPPORTED_VIEW')
            j=int(layer[2])-1;xy=poly(e)*f-org[j];code=(layer,signature(xy))
            if code in seen:copies[j]+=1
            seen.add(code)
            (hids if layer.endswith('-HID') else rows)[j].append((e.dxf.handle,sh.LineString(xy)))
            if e.dxf.linetype.upper()!='BYLAYER' or e.dxf.color!=256 or e.dxf.lineweight!=-1:issues.append('STYLE:'+e.dxf.handle)
        elif e.dxftype()=='HATCH':
            pts=[np.array(q.vertices)[:,:2]*f-org[3] for q in e.paths]
            loops.append((e.dxf.handle,sh.Polygon(pts[0],pts[1:])))
    for j,(main,allow,buried) in enumerate(projs):
        ink=sh.union_all([x for _,x in rows[j]]);hid=sh.union_all([x for _,x in hids[j]])
        m,ma=deficit(main,ink);ex,ea=deficit(ink,allow)
        gap=longest(buried,sh.union_all([hid,ink]));exh=longest(hid,buried)
        obs=dict(visible_residual_mm=[m,ex],hidden_residual_mm=[gap,exh],duplicate_paths=copies[j])
        put(CODES[6+j],max(m,ex)<=.025 and max(gap,exh)<=.012 and not copies[j],obs,
            [t for t,_ in rows[j]+hids[j]],dict(local_gap=ma,local_extra=ea,origin_model_mm=org[j]))
    ink=sh.union_all([x for _,x in rows[3]])
    m,ma=deficit(rim,ink);e,ea=deficit(rear,ink);u,ua=deficit(ink,sh.union_all([rim,rear,seams]))
    put('SECTION',max(m,e,u)<=.025 and not copies[3],dict(visible_residual_mm=[m,e,u],duplicate_paths=copies[3]),
        [t for t,_ in rows[3]],dict(cut=ma,behind=ea,extra=ua,origin_model_mm=org[3]))
    shapes=[x for _,x in loops];matched=check(oracle157._fill,shapes,material,.025)
    want=sh.union_all(material);actual=sh.union_all(shapes)
    outside=want.symmetric_difference(actual).difference(want.boundary.buffer(.025)).area
    put('FILL',not matched,dict(model_area=roundn(want.area),hatch_area=roundn(actual.area),
        off_boundary_difference_mm2=roundn(outside),loops=len(shapes)),[t for t,_ in loops],matched)
    note=textrows(lambda t:t not in [*expect,*names.values(),'OFFSET SECTION',key+' / 01','FOR REVIEW','CHECK EDITION','HOLD','SHEET 01','REVIEW ONLY / NO RELEASE',
                'A','A-A / OFFSET','U V FROM FRONT MIN','SIGHT -V UP -N','REVIEW CUT SELECTION'] and
                  not re.match(r'^(?:SOURCE |FORMAT |0[1-4] |REV |U \+|[0-9]+ BODY |(?:FIRST|THIRD) ANGLE|[A-Z]+-M / )',t))
    put('NOTE',None,dict(requirement=job['purpose'],notes=list(note.values())),list(note))
    # Separate consistency checks cover pitch, material interfaces, arrow geometry and dimension anchors.
    aux=check_all(step,loc,key,job,doc)
    issues+=dr['issues']
    for k in CODES:
        if k not in clauses:issues.append('MISSING:'+k)
    return dict(facts=facts,links=links,checks=clauses,diagnostics=diag,issues=issues,auxiliary=aux)
def check_all(step,loc,key,job,doc):
    import audit157
    return check(audit157.geometry,step,loc,key,job['angle'],job['route'],doc)

def extract(h,label):
    loc=h/'capture'/label
    k=read(h/'files'/label/'source.json')['model']
    step=h/'samples'/(k+'.step');jobfile=h/'contracts'/(k+'.json');job=read(jobfile)
    require(digest(jobfile)==read(h/'files'/label/'source.json')['job'],'SOURCE_MISMATCH')
    binding=read(loc/'capture.json')
    require(set(binding)=={'sheet.dwg','sheet.pdf','readback.dxf','measured.json'} and
        all(digest(loc/p)==v for p,v in binding.items()),'ARTIFACT_MISMATCH')
    require(digest(h/'files'/label/'native/sheet.dwg')==binding['sheet.dwg'],'STALE_DWG')
    src=h/'tokens/models'/(k+'.json')
    if not src.exists():save(src,tokenize_model(step))
    model=read(src);require(model['source']==digest(step),'STALE_MODEL')
    raw=read(loc/'measured.json');doc=ezdxf.readfile(loc/'readback.dxf')
    dr=drawing(doc,raw)
    result=observe(step,job,loc,doc,raw,dr)
    root=h/'tokens'/label
    save(root/'drawing.json',dr)
    save(root/'observations.json',result)
    parent=dict(id=label,model=k,counts=dict(**model['counts'],**dr['counts']),rules=list(CODES),
       inputs={**binding,'job':digest(jobfile),'step':digest(step)},
       layers=dict(model=digest(src),drawing=digest(root/'drawing.json'),facts=digest(root/'observations.json')))
    save(root/'L0.json',parent)
    print(label,k,'events',[key for key,v in result['checks'].items() if v=='FLAG'],result['issues'][:3],result['auxiliary'],result['facts']['NOTE']['notes'],flush=True)

if __name__=='__main__':
    h=Path(sys.argv[1]);tried=set();start=time.time()
    while True:
        for f in sorted((h/'capture').glob('*/capture.json')):
            label=f.parent.name
            if label in tried or (h/'tokens'/label/'L0.json').exists():continue
            try:extract(h,label)
            except Exception:print('ERROR',label,flush=True);traceback.print_exc()
            tried.add(label)
        if len(sys.argv)<3 or len(list((h/'tokens').glob('*/L0.json')))>=int(sys.argv[2]) or time.time()-start>700:break
        time.sleep(4)
