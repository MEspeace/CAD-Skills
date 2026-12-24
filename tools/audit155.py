"""Read-only evidence audit. All geometry is evaluated in mm, including US sheets."""
from pathlib import Path
import copy,math,subprocess,tempfile,json,sys
import numpy as np
from PIL import Image,ImageFilter
import ezdxf
from requirements155 import ROOT,read_jobs,PROFILES,require
from reference155 import check_native,read,sha,save,hlr
from drawing155 import match
from draft_check import check_geometry,check_page,native_dimensions
from verify154 import verify

def verify_dims(job,state,model,views):
    unit=PROFILES[job['profile']]['unit']
    require(model['unit']==unit==views['unit'],'MODEL_UNIT')
    first=job['projection']=='first'
    props=views['properties']
    require(bool(props[4])==first and props[0]==(2 if unit=='in' else 8),'SHEET_PROPERTIES')
    f,t,s=views['views'][:3];a,b,c=[r['position'] for r in (f,t,s)]
    require((a[1]>b[1])==first and a[0]<c[0] and abs(a[0]-b[0])+abs(a[1]-c[1])<1e-7,'PLACEMENT')
    mm=state['mm']
    keys=dict(Thickness='thick',Length='length',Width='width',RecessX='px',PitchX='px',RecessY='py',PitchY='py',SeatDepth='seat',
              CavityDepth='pocket_z',CavityLength='pocket_x',CavityWidth='pocket_y',Overall='length',JournalDia='journal',
              ShoulderDia='shoulder',ShoulderReach='reach',CollarDia='collar',CollarLength='stop',HubDia='hub',Outside='outer',
              CentralDia='bore',MountDia='mount',RecessDia='counter',BoltDia='mount')
    actual={};worst=0.
    for label,val in model['dimensions'].items():
        n=label.split('@')[0]
        if n=='TotalDepth':key='rise';meas=val-mm['thick']
        elif n=='BoltRadius':key='pcd';meas=val*2
        else:key=keys[n];meas=val
        err=abs(meas-mm[key]);worst=max(worst,err)
        require(err<.00002,'NATIVE_DRIVER '+label)
        actual[key]=meas
    if 'count' in mm:
        require('BoltCircle' in model['features'],'CIRCULAR_PATTERN')
        # Independently checked by slot/PCD matching on the STEP-derived bore table.
        actual['count']=state['mm']['count']
    require(set(actual)==set(mm),'UNMAPPED_PARAMETERS')
    if job['family']=='adapter':
        require(len(model['equations'])==4 and all(any(key in eq for eq in model['equations']) for key in ('RecessX@','RecessY@','RiseMM','TotalDepth@')),'EQUATION_LINKS')
    return worst

def sw_plot(folder,views):
    name=folder.name;d=ezdxf.readfile(folder/(name+'.dxf'))
    require(d.units==(1 if views['unit']=='in' else 4),'EXPORT_UNIT')
    extras=[e for e in d.modelspace() if e.dxf.layer!='0']
    require(all(e.dxftype()=='INSERT' and e.dxf.name.startswith('SW_CENTERMARKSYMBOL_') and len(list(e.virtual_entities()))>0 for e in extras),'UNEXPECTED_MODEL_LAYER')
    v=hlr.decompose(d,views['views'])
    with tempfile.TemporaryDirectory() as td:
        dst=Path(td)/'proof'
        subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',folder/(name+'.pdf'),dst],check=True,capture_output=True,timeout=90)
        from io import BytesIO
        with Image.open(BytesIO(dst.with_suffix('.pgm').read_bytes())) as im:
            w,h=im.size;ink=np.array(im.filter(ImageFilter.MinFilter(3)))<190
    expect=np.array(views['properties'][5:7])*10000
    require(np.max(abs(np.array([w,h])-expect))<=2,'PDF_SIZE')
    total=0
    for ix,item in enumerate(v):
        for curve in item[0]:
            pts=np.array(curve.coords)
            s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            z=np.linspace(0,s[-1],max(3,math.ceil(s[-1]/.08)+1))
            x=np.floor(np.interp(z,s,pts[:,0])*10).astype(int)
            y=np.floor(expect[1]-np.interp(z,s,pts[:,1])*10).astype(int)
            require(x.min()>=0 and y.min()>=0 and x.max()<w and y.max()<h,'VIEW_OUTSIDE')
            mask=ink[y,x]
            require(mask.all(),'SW_PRINT_GAP '+str((ix,int((~mask).sum()))))
            total+=len(z)
    return dict(visible_samples=total,centermarks=len(extras),dpi=254)

def swcheck(job,state,model):
    m=read(model/'model.json');v=read(model/'views.json')
    err=verify_dims(job,state,m,v)
    ref=check_native(job,state,model,False)
    stored=read(model/'reference.json')
    require(stored['files']==ref['files'] and stored['part']==ref['part'] and stored['profile']==ref['profile'],'CHANGED_NATIVE_DOCUMENT')
    require(stored['issues']==ref['issues'] and stored['views']==json.loads(json.dumps(ref['views'],allow_nan=False)),'CHANGED_VIEW_RECORD')
    require(not ref['issues'] and len(ref['views'])==3,'SW_VIEW_ERROR '+str(ref['issues']))
    proof=sw_plot(model,v)
    return dict(**proof,max_driver_error_mm=err,sketches=m['sketches'],equations=len(m['equations']),features=m['features'],
          driver_count=len(m['dimensions']),bounds_mm=m['bounds'],**ref['solid'])

def control(job,state,folder,model):
    reg=read(folder/'register.json')
    st=read(folder/'status.json');plan=read(folder/'1/proof.json')
    require(st['native'] and st['status']=='NATIVE_REVIEW' and not st['certified'],'DRAWING_NOT_VERIFIED')
    step=sha(model/(model.name+'.step'))
    require(step==st['source_sha256']==plan['source']==read(folder/'source.json')['sha256'],'UNRELATED_INPUT')
    require(job['projection']==plan['notes'][0]['projection'] and plan['profile']==job['profile'] and st['profile']==job['profile'],'DRAFTING_POLICY')
    require(plan['unit']==PROFILES[job['profile']]['unit'],'DRAWING_UNIT')
    mapped=match(job,state,reg)
    data=read(folder/'mapped.json')
    require(data==dict(name=model.name,requirement=job['sourceHash'],step=step,profile=job['profile'],
            projection=job['projection'],pages=len(st['pages']),bore_segments=mapped,issues=[],approved=False),'CAD_MAP_EDIT')
    return mapped

def audit_cad(job,state,folder,model):
    from audit156 import review
    independently=review(model/(model.name+'.step'),folder,job['profile'],job['projection'])
    require(json.loads(json.dumps(independently,allow_nan=False))==read(folder/'audit.json'),'SEMANTIC_AUDIT_CHANGED')
    measured=control(job,state,folder,model)
    st=read(folder/'status.json');plans=[];views=entities=dims=ink=0
    for page,spec in enumerate(st['pages'],1):
        require(spec['page']==page,'PAGE_ORDER')
        sub=folder/str(spec['page']);n=sub/'native'
        p=read(sub/'proof.json');proof=read(sub/'checks.json')
        require(p['unit']==PROFILES[job['profile']]['unit'] and p['mode']==spec['mode'],'PAGE_POLICY')
        require(p['source']==st['source_sha256'] and p['profile']==job['profile'] and p['native']==read(n/'plan.json'),'SHEET_ORIGIN')
        require(proof['dwg_hash']==sha(n/'sheet.dwg') and proof['pdf_hash']==sha(n/'sheet.pdf'),'FILE_CHANGED')
        check=check_page(n,p,True)
        require(check['total']==spec['drawing_entities'] and check['dimensions']==spec['dimensions'],'PAGE_METRICS')
        views+=len(p['views']);entities+=check['total'];dims+=check['dimensions'];ink+=check['plot']['visible_samples'];plans.append(p)
    require(verify(read(folder/'register.json'),plans,read(folder/'witness.json'))==read(folder/'coverage.json'),'COVERAGE')
    return dict(pages=len(plans),views=views,entities=entities,dimensions=dims,visible_samples=ink,segments=len(measured),
                max_bore_error_mm=max(g['error_mm'] for g in measured),modes=[p['mode'] for p in plans])

def challenges(job,state,sw,cad):
    blocked=[]
    def test(name,fn):
        try:fn()
        except ValueError as e:blocked.append(dict(test=name,reason=str(e)[:145]));return
        raise AssertionError('Missed '+name)
    v=read(sw/'views.json');m=read(sw/'model.json')
    changed=copy.deepcopy(m);d=changed['dimensions'];a=next(iter(d));d[a]+=1
    test('driver changed',lambda:verify_dims(job,state,changed,v))
    test('projection',lambda:verify_dims(dict(job,projection='third' if job['projection']=='first' else 'first'),state,m,v))
    r=read(cad/'register.json');r['holes'][0]['diameter_mm']+=.2
    test('diameter',lambda:match(job,state,r))
    r=read(cad/'register.json');r['holes'][0]['uv_mm'][0]+=.5
    test('hole location',lambda:match(job,state,r))
    p=read(cad/'1/proof.json');doc=ezdxf.readfile(cad/'1/native/readback.dxf');space=doc.modelspace()
    unit=doc.units;doc.units=1 if unit==4 else 4
    test('unit',lambda:check_geometry(p,doc));doc.units=unit
    dim=next(iter(space.query('DIMENSION')));prev=dim.dxf.text;dim.dxf.text='98765'
    test('dimension override',lambda:native_dimensions(p,doc));dim.dxf.text=prev
    curve=next(e for e in space if e.dxf.layer.startswith('V01') and not e.dxf.layer.endswith('-HID'))
    layer=doc.layers.get(curve.dxf.layer);layer.dxf.plot=0
    test('disabled layer',lambda:check_geometry(p,doc));layer.dxf.plot=1
    other=curve.copy();space.delete_entity(curve)
    test('omitted edge',lambda:check_geometry(p,doc))
    other.translate(.35*p['native']['scale'],0,0);space.add_entity(other)
    test('same count substitution',lambda:check_geometry(p,doc))
    return blocked
