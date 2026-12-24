"""Controlled negative and equivalent drawings, tagged outside the workspaces used for blind review."""
from draw182 import *
def change(doc,job,action):
    m=doc.modelspace();f=job['mm_per_unit']
    if action in ('number','revision','name'):
        old=job[action] if action!='revision' else 'REV '+job[action]
        new=dict(number='MD-404',revision='REV D9',name='SPARE HOUSING')[action]
        e,=[q for q in m.query('TEXT') if q.dxf.text==old];e.dxf.text=new
        return dict(kind=action,handle=e.dxf.handle,before=old,after=new)
    if action=='override':
        e=next(iter(m.query("DIMENSION")));e.dxf.text='999';e.render()
        return dict(kind=action,handle=e.dxf.handle,after='999')
    layers={v['hidden_layer'] if action=='hidden' else v['layer']:v['id'] for v in job['views'] if v['hidden_layer']}
    if action=='tangent':layers={v['tangent_layer']:v['id'] for v in job['views'] if 'tangent_layer' in v}
    def length(e):return float(np.linalg.norm(np.diff(poly(e),axis=0),axis=1).sum()*f)
    choices=sorted([e for e in m if e.dxf.layer in layers and e.dxftype() in ('LINE','LWPOLYLINE')],key=length,reverse=True)
    if action=='curve':choices=[e for e in choices if e.dxftype()=='LWPOLYLINE' and len(poly(e))>=12]
    if action in ('reverse','gap'):choices=sorted(choices,key=lambda e:e.dxftype()!='LINE')
    e=choices[0]
    ans=dict(kind=action,view=layers[e.dxf.layer],layer=e.dxf.layer,handle=e.dxf.handle,length_mm=length(e))
    if action in ('remove','hidden','curve','tangent'):m.delete_entity(e)
    elif action=='duplicate':
        t=e.copy();m.add_entity(t);ans['added']=t.dxf.handle
    elif action=='extra':
        p,q=poly(e)[[0,-1]];p+=np.array([1.2,1.5])/f;q=p+np.array([4,-5])/f
        t=m.add_line(p,q,dxfattribs=dict(layer=e.dxf.layer));ans['handle']=t.dxf.handle;ans['length_mm']=length(t)
    elif action=='shift':e.translate(.49/f,-.29/f,0)
    elif action=='gap':
        assert e.dxftype()=='LINE' and length(e)>.4
        e.dxf.end+=(e.dxf.start-e.dxf.end).normalize(.183/f)
    elif action=='reverse':
        if e.dxftype()=='LINE':e.dxf.end,e.dxf.start=e.dxf.start,e.dxf.end
        else:e.set_points(e.get_points()[::-1])
    else:raise ValueError('COMMAND')
    return ans

def make(h,i,phase):
    k,profile,name,arr,geom,attribute=CASES[i];root=h/'base'/k
    label=hashlib.sha256(f'draw182/{k}/{phase}'.encode()).hexdigest()[:9].upper()
    dst=h/'cases'/label
    if (dst/'ready.json').exists():return
    dst.mkdir(parents=True,exist_ok=False)
    for src,fn in [(root/'contract.json','contract.json'),(source_path(h,k),'model.step')]:shutil.copyfile(src,dst/fn)
    job=read(dst/'contract.json');plan=read(root/'native-plan.json');doc=ezdxf.readfile(root/'draft.dxf')
    assert job['source']==digest(dst/'model.step')
    edits=[change(doc,job,z) for z in [[],[geom,attribute],['reverse'],[geom],[attribute]][phase]]
    doc.saveas(dst/'draft.dxf')
    raw=backend(dst/'draft.dxf',dst/'native',plan,h/'bin/CadReview14.dll')
    d=ezdxf.readfile(dst/'native/readback.dxf')
    assert d.units==doc.units and len(d.modelspace())==len(doc.modelspace())
    dims={v['id']:v for v in raw if v['kind']=='DIM'}
    assert set(dims)=={m['handle'] for m in job['dimensions']}
    for m in job['dimensions']:
        assert abs(dims[m['handle']]['measure']*job['mm_per_unit']-m['mm'])<1.e-5
    for z in edits:
        key=z['handle'];act=z['kind']
        if act in ('number','revision','name'):assert d.entitydb[key].dxf.text==z['after']
        if act=='override':assert d.entitydb[key].dxf.text=='999' and dims[key]['values']==['999']
        if act in ('remove','hidden','curve','tangent'):assert key not in d.entitydb
        if act in ('extra','gap','shift','reverse','duplicate'):
            if act=='duplicate':key=z['added']
            assert np.allclose(poly(d.entitydb[key]),poly(doc.entitydb[key]),rtol=0,atol=.000001)
    truth=h/'truth';truth.mkdir(exist_ok=True)
    write(truth/(label+'.json'),dict(label=label,k=k,phase=phase,changes=edits,expected_faults=0 if phase in (0,2) else len(edits)))
    write(dst/'ready.json',dict(hashes={f:digest(dst/'native'/f) for f in ['sheet.dwg','sheet.pdf','measured.json','readback.dxf']}))
    print('READY',label,k,phase,flush=True)
if __name__=='__main__':
    h=Path(sys.argv[1])
    rc=0
    for pair in sys.argv[2:]:
        try:make(h,*map(int,pair.split('/')))
        except Exception:traceback.print_exc();rc=1
    raise SystemExit(rc)
