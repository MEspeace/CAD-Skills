"""Explicit synthetic process agreements for 1.6.1 study fixtures. Never infer a real route."""
from process162 import *
from native14 import write
import shutil,sys

SAMPLES=[
 ('GUIDE','STABILIZE','HONE',31.72,[-.01,.01],['31.69','31.75']),
 ('RETAINER','COAT','FINISH',39.72,[-.04,-.02],['39.66','39.72']),
 ('INSERT','HEAT TREAT','GRIND',24.72,[-.03,.03],['24.67','24.77'])]
MATRIX={'CN':'GUIDE','US':'RETAINER','DE':'INSERT','ISO':'RETAINER','EN':'GUIDE','UK':'INSERT','JP':'GUIDE'}

def fixture(source,dest):
    root=Path(dest)
    root.mkdir(exist_ok=False,parents=True)
    approved={}
    for i,(name,treatment,finish,rough,drift,post) in enumerate(SAMPLES):
        folder=root/name;folder.mkdir()
        for filename in ['plate.step','pin.step','release.json','card.json']:
            shutil.copyfile(Path(source)/name/filename,folder/filename)
        manifest=load(folder/'release.json')
        m=ledger(folder/'plate.step',folder/'pin.step',manifest)
        d=compile_file(folder/'card.json',m,manifest['authority_sha256'])
        model=d['geometry'];a=d['clauses']
        thread=a['thread']
        def band(v,left,right):
            v=scalar(v);return [f(v+scalar(left)),f(v+scalar(right))]
        L,W,T=(model[k] for k in ['length','width','thickness'])
        bands=dict(raw_l=band(L,3,5),raw_w=band(W,3,5),raw_t=band(T,3,4),stock_t=band(T,1,1.5),
                   w=band(W,-.05,.05),t=band(T,0,.04),rough=band(rough,-.02,.02),drift=drift,post=post,
                   allowance=['0.08','0.24'],pilot=band(thread['pilot'],-.03,.03),
                   depth=band(thread['drill_depth'],0,.04 if thread['through'] else .25),
                   x=band(L/2,-.005,.005),y=band(W/2,-.005,.005),hole_y=band(W/2,-.02,.02))
        operations=[]
        for k,(setup,kind,inputs,outputs,fields) in OPS.items():
            depends={'10':[],'20':['10'],'30':['20'],'40':['30'],'50':['40'],'60':['50']}[k]
            operations.append(dict(id=k,setup=setup,kind=kind,requires=list(inputs),creates=list(outputs),
                                   after=depends,assign={item:role(item) for item in fields}))
        card=dict(status='SYNTHETIC_TEST',length='mm',texture='um',part=name,drawing=d['drawing'],revision=d['rev'],
                  route='PLAN-'+str(1620+i),issue='P01',design_sha256=d['authority_sha256'],grade=a['material']['grade'],
                  locators={'S1':'RAW CLAMPS','S2':'A X0 Y0','S3':'TREATMENT','S4':'A X0 Y0','S5':'A X0 Y0'},
                  operations=operations[::-1],treatment=treatment,finish=finish,transfer='RECHECK A X0 Y0 L W T BEFORE CUT',
                  after_failure='HOLD',bands=bands,max_radial_shift='.02',axis_shift_limit='.025',min_floor='3.5',
                  rough_nominal=rough,radial_unit='PER_SIDE',drift_unit='DIAMETER')
        write(folder/'route.json',card)
        sha=hash_file(folder/'route.json')
        report=compile_case(folder,sha);approved[name]=sha
        write(folder/'gate.json',report)
        print(name,report['stock_mm'],report['sequence'],flush=True)
    write(root/'authority.json',approved)
if __name__=='__main__':fixture(*sys.argv[1:])
