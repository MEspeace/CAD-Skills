"""Native drafting and mapping of the signed design requirements to CAD bore records."""
import json,sys,os,subprocess,math,time
from pathlib import Path
from requirements155 import ROOT,require
from reference155 import check_native,sha,read,save
ENGINE=ROOT/'cad/cad-draw-2d/scripts'
sys.path.insert(0,str(ENGINE))

def expected(kind,x):
    z=x.get('thick',0)
    if kind=='tray':yield ('bore',0.,0.,x['bore'],-z,-x['pocket_z'])
    elif kind=='shaft':
        yield ('bore',0.,0.,x['bore'],0.,x['length'])
        return
    else:yield ('bore',0.,0.,x['bore'],0.,z+x['rise'])
    if kind=='flange':
        for i in range(x['count']):
            a=i*math.tau/x['count']
            yield ('bolt',x['pcd']*.5*math.sin(a),x['pcd']*.5*math.cos(a),x['mount'],0.,z)
    else:
        for k in [-1,1]:
            for j in [-1,1]:
                a,b=k*x['px']/2,j*x['py']/2
                if kind=='adapter':
                    yield ('recess',a,b,x['counter'],0.,x['seat'])
                    yield ('mount',a,b,x['mount'],x['seat'],z)
                else:yield ('mount',a,b,x['mount'],-z,0.)

def match(job,state,r):
    rows=r['holes'];x0,y0,z0=r['origins_mm'];mapped=[];used=set()
    for role,x,y,d,lo,hi in expected(job['family'],state['mm']):
        possible=[]
        for j,t in enumerate(rows):
            if t['axis']!='Z' or j in used:continue
            a,b=t['uv_mm']
            e=max(abs(a+x0-x),abs(b+y0-y),abs(t['diameter_mm']-d),abs(z0+t['from_mm']-lo),abs(z0+t['to_mm']-hi))
            if e<.00002:possible.append((j,e))
        require(len(possible)==1,'UNASSIGNED_HOLE '+str((role,x,y,d,lo,hi)))
        j,e=possible[0];used.add(j)
        mapped.append(dict(role=role,x_mm=x,y_mm=y,d_mm=d,start=lo,end=hi,error_mm=e,id=rows[j]['id']))
    require(len(used)==len(rows),'EXTRA_BORE')
    return mapped

def run(job,index,sw,folder,dll):
    name=job['id']+('_B' if index else '_A')
    model=sw/name
    state=job['states'][index];step=model/(name+'.step')
    check=check_native(job,state,model)
    args=[sys.executable,'-B',str(ENGINE/'draft154.py'),str(step),'--profile',job['profile'],'--title',name,
           '--projection',job['projection'],'--out',str(folder)]
    if dll:args+=['--dll',str(dll)]
    cp=subprocess.run(args,capture_output=True,encoding='utf8',errors='replace',env=dict(os.environ,PYTHONPATH='',PYTHONUTF8='1'),timeout=1200)
    require(cp.returncode==2,'DRAFT_ERROR '+cp.stdout[-350:]+cp.stderr[-150:])
    st=read(folder/'status.json');p=read(folder/'1/proof.json');r=read(folder/'register.json')
    require(st['status']==('NATIVE_REVIEW' if dll else 'DXF_REVIEW'),'CAD_STATUS')
    require(st['source_sha256']==sha(step)==p['source'],'CAD_MODEL_REVISION')
    require(job['projection']==p['notes'][0]['projection'] and job['profile']==p['profile'],'CAD_METHOD')
    require(p['unit']==('in' if job['profile']=='US-M' else 'mm'),'CAD_UNITS')
    rows=match(job,state,r)
    record=dict(name=name,requirement=job['sourceHash'],step=sha(step),profile=job['profile'],projection=job['projection'],
                pages=len(st['pages']),bore_segments=rows,issues=check['issues'],approved=False)
    save(folder/'mapped.json',record)
    if dll:
        for s in st['pages']:
            if s['page']==1:
                n=folder/'1/native'
                subprocess.run(['pdftoppm','-scale-to','1550','-singlefile','-png',n/'sheet.pdf',n/'sheet'],check=True,capture_output=True)
    return record
