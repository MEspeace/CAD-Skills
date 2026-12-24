"""Small descriptors, lazy backends. No path, expression or free-form CAD command is a tool argument."""
import base64, hashlib, json, os, subprocess, tempfile
from pathlib import Path
import checkpoint180 as cp

SCOPES='ID UNITS ANGLE COUNT ROUTE SIZE FRONT TOP RIGHT SECTION FILL NOTE'.split()
VIEWS='FRONT TOP RIGHT SECTION TITLE TABLE SHEET'.split()
def catalog():
    out=[]
    def enum(xs):return dict(type='string',enum=xs)
    s=dict(type='string',minLength=1,maxLength=96)
    rev=dict(type='string',pattern='^[a-f0-9]{64}$')
    page=dict(cursor=dict(type='integer',minimum=0),limit=dict(type='integer',minimum=1,maximum=50))
    def card(name,desc,props=None,req='',risk=False,hide=False,aliases=''):
        if os.getenv('CAD180_BLIND')=='1' and (hide or risk):return
        out.append(dict(name=name,description=desc,aliases=aliases.split(','),hiddenForBlind=hide or risk,
           inputSchema=dict(type='object',properties=props or {},required=req.split(),additionalProperties=False),
           annotations=dict(readOnlyHint=not risk,destructiveHint=risk)))
    card('review_matrix','12 aligned ET facts with evidence IDs. 全项对照，不含程序结论',aliases='审图,token,coverage')
    card('review_scope','One review scope with diagnostic coordinates and supporting handles. 单项证据',dict(scope=enum(SCOPES),**page),'scope')
    card('view_crop','Inspect one view or entire plotted sheet as PNG. 打印实图局部放大',dict(view=enum(VIEWS)),'view',aliases='局部截图,render')
    card('window_crop','A3 paper rectangle in mm from lower left. 指定纸面区域',dict.fromkeys('x y width height'.split(),dict(type='number',minimum=0,maximum=420)),'x y width height')
    card('drawing_overview','Drawing units, identity, revision and entity counts. 图纸概览')
    card('plan_contract','Frozen source, units, projection, cutting path and task limits. 规划与约束')
    card('plan_views','View allocation and paper zones. 核对视图排布与投影法')
    card('model_summary','STEP independent inventory. 三维零件与装配实体摘要',page)
    card('feature_groups','Model feature groups and face counts. 特征组',page)
    card('topology_get','STEP node details by ID. 拓扑关系',dict(node=s),'node')
    card('layer_stats','Complete layer counts. 图层数量')
    card('entity_page','Native drawing entities by layer with pagination. 图元分页',dict(layer=s,**page))
    card('entity_detail','Read one native entity and geometry by handle. 句柄详查',dict(handle=s),'handle')
    card('dim_observe','Native measured values, display, precision, literal overrides. 标注实测')
    card('text_search','Native title and note text with bounding boxes. 文字检索',dict(contains=s,**page))
    card('cut_schedule','Section path, cut positions and hatch evidence. 剖视表与填充')
    card('draft_inventory','Inventory frozen DXF before planning, during drawing or after reopen. 绘图观察',dict(phase=enum(['preflight','draft','final'])),'phase',hide=True)
    card('program_findings','Independent deterministic results. 程序独立校核',hide=True)
    card('history_status','Check revision and rollback availability. 快照状态',hide=True)
    card('repair_preview','Propose bounded changes from locked model and title anchors. 修复预览',hide=True)
    card('repair_apply','Patch a copy by verified plan digest. 修正副本',dict(revision=rev,plan=rev),'revision plan',True)
    card('repair_rollback','Restore prior snapshot by revision. 回滚',dict(revision=rev),'revision',True)
    return out

def read(path):return json.loads(path.read_text('utf-8-sig'))
def matrix(path,revision):
    from engtokens import unpack,digest
    from engtokens.review import compact
    doc=unpack(read(path/'et.json'));rows=[]
    for name in SCOPES:
        v=doc['nodes'][name]['data']
        ref=digest([revision,name,v['facts'],v['support']])[:14]
        rows.append(dict(id=name,scope=name,evidence=[ref],data=v['facts']))
    return compact(dict(batch=revision,items=rows))

def zones(job):
    a=(25,151,139,117);b=(164,151,140,117);c=(25,34,139,117);d=(164,34,140,117)
    z=dict(zip(VIEWS,(c,a,d,b) if job['angle']=='third' else (b,d,a,c)))
    return dict(z,TITLE=(20,4,396,31),TABLE=(303,34,112,235),SHEET=(0,0,420,297))
def png(path,rect,paper=(420,297)):
    x,y,w,h=rect
    if min(x,y)<0 or min(w,h)<2 or x+w>paper[0] or y+h>paper[1]:raise ValueError('paper bounds')
    scale=min(12,1450/max(w,h))
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'crop'
        cmd=['pdftoppm','-singlefile','-r',str(scale*25.4),'-png']
        for k,v in zip(['-x','-y','-W','-H'],[x,paper[1]-y-h,w,h]):cmd.extend([k,str(round(v*scale))])
        subprocess.run(cmd+[str(path/'sheet.pdf'),str(p)],capture_output=True,timeout=22,check=True)
        return dict(paper_mm=rect,_image=dict(mimeType='image/png',data=base64.b64encode(p.with_suffix('.png').read_bytes()).decode('ascii')))
def dispatch(workspace,name,arguments):
    from discover180 import validate
    schema=next((x['inputSchema'] for x in catalog() if x['name']==name),None)
    if not schema:raise ValueError('scope')
    a=arguments;validate(a,schema)
    if name=='repair_rollback':return cp.rollback(workspace,a['revision'])
    meta=cp.status(workspace)
    if meta['status']!='READY':raise ValueError('invalid checkpoint')
    if name=='history_status':return meta
    p=cp.current(workspace);rev=meta['revision']
    if cp.status(workspace)['revision']!=rev:raise ValueError('revision changed')
    def get(n):return read(p/(n+'.json'))
    def page(rows):
        rows=list(rows);cursor=a.get('cursor',0);end=cursor+a.get('limit',20)
        if cursor>len(rows):raise ValueError('cursor')
        return dict(total=len(rows),items=rows[cursor:end],returned=len(rows[cursor:end]),truncated=end<len(rows),next=end if end<len(rows) else None)
    job=get('contract')
    if name=='review_matrix':return matrix(p,rev)
    if name=='review_scope':
        k=a['scope'];ob=get('observations')
        return dict(scope=k,data=ob['facts'][k],evidence=next(x[2] for x in matrix(p,rev)['rows'] if x[1]==k),
            handles=page(ob['links'][k]),detail=ob['diagnostics'].get(k) if k in VIEWS else None)
    if name=='view_crop':return png(p,zones(job)[a['view']])
    if name=='window_crop':return png(p,[a[k] for k in 'x y width height'.split()])
    if name=='drawing_overview':return dict(revision=rev,profile=job['profile'],unit=job['unit'],counts=get('L0')['counts'])
    if name=='plan_contract':return job
    if name=='plan_views':return dict(angle=job['angle'],paper_rectangles_mm=zones(job),model_mm_per_paper_mm=job['scale'])
    if name=='model_summary':
        m=get('model');return dict(counts=m['counts'],bodies=page(dict(id=k,groups=len(v['groups'])) for k,v in m['L1'].items()))
    if name=='feature_groups':return page(dict(id=k,faces=len(v['members']),sample=v['members'][:3]) for k,v in get('model')['L2'].items())
    if name=='topology_get':
        k=a['node'];m=get('model')
        if k in m['L1']:return dict(id=k,level=1,data=m['L1'][k])
        if k in m['L2']:return dict(id=k,level=2,data=m['L2'][k])
        return dict(id=k,summary=m['L3'][k],data=m['L4'][k])
    if name=='layer_stats':return dict(counts={k:len(v) for k,v in get('drawing')['L2'].items()})
    if name=='entity_page':
        d=get('drawing')
        return page(dict(handle=k,summary=v) for k,v in d['L3'].items() if 'layer' not in a or v['layer']==a['layer'])
    if name=='entity_detail':return get('drawing')['L4'][a['handle']]
    if name=='dim_observe':return dict(unit=job['unit'],dimensions={k:{f:v for f,v in r.items() if f!='issues'} for k,r in get('dimensions').items()})
    if name=='text_search':return page(v for v in get('measured') if v['kind']=='TEXT' and a.get('contains','').casefold() in v['text'].casefold())
    if name=='cut_schedule':return {k:get('observations')['facts'][k] for k in ('ROUTE','SECTION','FILL')}
    if name=='draft_inventory':
        from draftguard180 import observe
        return observe(p/'readback.dxf',phase=a['phase'])
    if name=='program_findings':
        from prepare180 import findings
        return findings(p)
    if name=='repair_preview':
        from repair180 import preview
        return preview(p,rev)
    if name=='repair_apply':
        from repair180 import apply
        r=apply(workspace,a['revision'],a['plan'])
        if r.get('reason') and not r['reason'].replace('_','').isalnum():r['reason']='STAGE_FAILED_CHECK_LOCAL_LOG'
        return r
    raise ValueError('unsupported')
