"""Optional MCP frontend for existing CAD skills. A host binds a task or a pair of DXFs ONCE."""
from pathlib import Path
import json,os,shutil,tempfile,hashlib
from startup171 import sha,read,write,require,check,freeze

def bind(folder,*,task=None,dxf=None,prior=None,portable=None):
    folder=Path(folder)
    require((task or dxf or portable) and not (portable and (task or dxf)),'INPUT')
    require(not prior or dxf,'BASELINE')
    folder.mkdir(parents=True,exist_ok=False)
    files={}
    if portable:
        import cad
        job=read(portable);cad.prepare(job)
        write(folder/'portable.json',job);files['portable.json']=sha(folder/'portable.json')
    if task:
        freeze(read(task),folder)
        for n in ('startup.lock.json','task.json'):files[n]=sha(folder/n)
    for p,n in ((dxf,'source.dxf'),(prior,'previous.dxf')):
        if p:
            require(Path(p).suffix.lower()=='.dxf','DXF')
            files[n]=sha(p);shutil.copyfile(p,folder/n)
            require(files[n]==sha(folder/n),'DRIFT')
    write(folder/'binding.json',files)
    return dict(binding=sha(folder/'binding.json'),files=list(files),approved=False)

def bound(root):
    files=read(root/'binding.json')
    require(files and set(files)<={'startup.lock.json','task.json','source.dxf','previous.dxf','portable.json'},'BINDING')
    for n,v in files.items():
        require((root/n).resolve(strict=True)==root/n and sha(root/n)==v,'DRIFT')
    cfg=check(read(root/'task.json'),root) if 'task.json' in files else None
    return sha(root/'binding.json'),cfg,files

def catalog():
    tools=[]
    def add(name,desc,props=None,write=False):
        tools.append(dict(name=name,description=desc,inputSchema=dict(type='object',properties=props or {},
          required=list(props or {}),additionalProperties=False),annotations=dict(readOnlyHint=not write,destructiveHint=write)))
    role=dict(role=dict(type='string',enum=['part','assembly']))
    add('plan_profile','Look up one of 14 bilingual mechanical and building profiles. 地区规范卡',dict(profile=dict(type='string',enum=[region+'-'+domain for region in 'CN ISO EN DE UK US JP'.split() for domain in 'MA'])))
    add('plan_portable','Portable 2D job preflight. 平面草图与建筑项目配置')
    add('draw_portable','Draw a frozen 2D job on a fresh copy. 平面几何出图，不作机械签发',dict(binding=dict(type='string',pattern='^[0-9a-f]{64}$'),dwg=dict(type='boolean')),True)
    add('plan_startup','Locked sheet list, fonts and regional startup. 启动配置、图幅、字库与版本')
    add('plan_style','Line, layer, size and lettering rules. 线型线宽字体和标注要求')
    add('plan_sheet','Fixture sheet identity, frame, scale and paper dimensions. 零件图总装图配置',role)
    add('plan_chain','Dimension order, functional and reference spans. 尺寸链与标注顺序')
    add('plan_parts','BOM rows and instance mapping. 明细表与序号对应')
    add('draft_inventory','Inspect host-bound DXF and baseline, including unknowns. 旧图清点与差异')
    add('draw_pair','Create a new local model and A3/A1 review pair. 先建模再出图，独立复验',dict(binding=dict(type='string',pattern='^[0-9a-f]{64}$')),True)
    add('draft_progress','Draft vs reopened geometry, text, style and visibility. 初稿与重开差异',role)
    add('draft_print','View actual DWG plot or a detail. 纸图全览与局部放大',dict(**role,region=dict(type='string',enum=['sheet','upper-left','upper-right','lower-left','lower-right'])))
    add('draft_status','Independent drafting checks and ET model/drawing hashes. 出图状态与交接')
    return tools

def observe_pair(folder):
    from draftguard180 import observe
    draft=folder/'draft.dxf';back=folder/'native/readback.dxf'
    return dict(draft=observe(draft,phase='draft',limit=4),final=observe(back,baseline=draft,phase='final',limit=4))
def build(root,expected):
    from mechanical171 import project
    from audit171 import review
    from engineering_tokens import export_pair
    binding,cfg,files=bound(root)
    require(binding==expected and cfg and 'source.dxf' not in files,'TASK_ONLY')
    require('sheets' not in read(root/'task.json'),'LAYOUT_ADAPTER_REQUIRED')
    require(not (root/'output').exists(),'ALREADY_DRAWN')
    # An interrupted write is never silently replayed by a retrying agent.
    write(root/'attempt.json',dict(binding=expected))
    with tempfile.TemporaryDirectory(prefix='draw-',dir=root) as temp:
        out=Path(temp)/'pair';task=root/'task.json'
        project(task,out,Path(os.environ['CAD180_DLL']))
        r=review(task,out)
        require(r['status']=='REVIEW' and r['approved'] is False,'AUDIT')
        tokens=export_pair(task,out,r,out/'et')
        require(expected==bound(root)[0],'BINDING')
        result=dict(binding=expected,approved=False,status='REVIEW',tokens=tokens,
           files={role:r['sheets'][role]['artifacts'] for role in ('part','assembly')})
        write(out/'decision.json',r);write(out/'handoff.json',result)
        out.rename(root/'output')
    return result
def dispatch(workspace,name,arguments):
    from discover180 import validate
    schema=next((t['inputSchema'] for t in catalog() if name==t['name']),None)
    require(schema,'TOOL');validate(arguments,schema)
    root=Path(workspace).resolve(strict=True)
    binding,cfg,files=bound(root)
    if name=='plan_profile':
        from project import CARDS
        return dict(profile=arguments['profile'],card=CARDS[arguments['profile']],approved=False)
    if name in ('plan_portable','draw_portable'):
        import cad
        require('portable.json' in files,'BIND_PORTABLE')
        job=read(root/'portable.json')
        pre,entities,*_=cad.prepare(job)
        if name=='plan_portable':return dict(binding=binding,preflight=pre,entities=len(entities),approved=False)
        require(arguments['binding']==binding and not (root/'output').exists(),'BINDING_OR_OUTPUT')
        write(root/'attempt.json',dict(binding=binding))
        with tempfile.TemporaryDirectory(prefix='flat-',dir=root) as temp:
            out=Path(temp)/'drawing'
            result=cad.process(job,out,arguments['dwg'])
            # A missing STEP or print is a reported evidence gap, not an I/O failure.
            # Preserve that HOLD and its documents, while blocking failed file checks.
            require(result['status'] in ('ROUNDTRIP_OK','REVIEW') and bound(root)[0]==binding,'FAILED_OR_CHANGED')
            out.rename(root/'output')
        return dict(status=result['release'],approved=False,scope='PORTABLE_2D_ONLY',
                    geometry=result['geometry_status'],files=result['sha256'],
                    engineering_review=result['engineering_review'])
    if name=='draft_inventory':
        from draftguard180 import observe
        require('source.dxf' in files,'BIND_INPUT')
        return observe(root/'source.dxf',baseline=root/'previous.dxf' if 'previous.dxf' in files else None,limit=6)
    if name=='plan_startup':
        return dict(binding=binding,approved=False,inputs=list(files),profile=read(root/'task.json')['profile'] if cfg else None,
                    sheets=list(cfg['sheets']) if cfg else [],fonts=list(cfg['fonts']) if cfg else [])
    require(cfg,'NO_TASK')
    task=read(root/'task.json');role=arguments.get('role')
    if name=='plan_style':return dict(region=cfg['regional'],dimensions=cfg['dimensions'],preset=cfg['preset_hash'])
    if name=='plan_sheet':return cfg['sheets'][role]
    if name=='plan_chain':return dict(rules=cfg['dimensions'],spans=task.get('spans') or [v['chain_mm'] for rows in cfg['sheets'].values() for v in rows])
    if name=='plan_parts':return dict(rows=task['assembly']['bom'] if 'assembly' in task else [v.get('bom',[]) for rows in cfg['sheets'].values() for v in rows])
    if name=='draw_pair':return build(root,arguments['binding'])
    out=root/'output'
    require(out.resolve(strict=True)==out,'PATH')
    info=read(out/'handoff.json')
    require(binding==info['binding'],'STALE')
    for key in ['part','assembly']:
        for k in ['sheet.pdf','sheet.dwg','measured.json','readback.dxf']:
            f=out/key/'native'/k
            require(f.resolve(strict=True)==f and sha(f)==info['files'][key][k],'OUTPUT_DRIFT')
    if name=='draft_status':
        from engtokens import unpack,read as load
        for k in ['part-sheet','part-model','assembly-sheet','assembly-model']:
            wire=load(out/'et'/(k+'.json'));unpack(wire);require(wire['sha256']==info['tokens'][k],'ET_DRIFT')
        return info
    if name=='draft_progress':return observe_pair(out/role)
    if name=='draft_print':
        from engine180 import png
        z=arguments['region'];x,y=(420,297) if role=='part' else (841,594)
        rect=(0,0,x,y) if z=='sheet' else (x/2 if 'right' in z else 0,y/2 if 'upper' in z else 0,x/2,y/2)
        return png(out/role/'native',rect,(x,y))
    raise ValueError('TOOL')
