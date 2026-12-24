"""Conservative copy-only actions. Never accept coordinates, commands or handle lists from the reviewer."""
import tempfile,os,shutil,json,math,re
from pathlib import Path
from collections import Counter
import numpy as np
from .ledger import require,file_hash,digest,read,write
from .drawing import base_doc,shape,signature,style,canon_text,FAC
from .delta import safe_line,diff,duplicate_ops,baseline_ops,approved_layer
from native14 import backend
import checkpoint180 as cp

def plan_model(step,dxf,measure,contract=None,registration=None):
    doc,entities=base_doc(dxf);f=FAC[doc.units]
    cfg=read(contract) if contract else {}
    if contract:
        require(file_hash(step)==cfg['source'] and cfg['mm_per_unit']==f,'MODEL_OR_UNIT_CHANGED')
        views=cfg['views']
    else:
        require(registration,'PLACEMENT_REQUIRED')
        reg=read(registration)
        require(file_hash(step)==reg['step'] and file_hash(dxf)==reg['dxf'],'STALE_REGISTRATION')
        views=[v for v in reg['views'] if v.get('fit',{}).get('unique')]
        require(views,'NO_RELIABLE_VIEW')
    ops=[];changed=diff(step,dxf,views)
    for delta in changed:
        reason=delta['reason'];layer=delta['layer']
        require(approved_layer(doc,layer),'LAYER')
        require(reason!='different segmentation','NOT_UNIQUE')
        new=delta['missing'];old=delta['extra']
        require(len(new)<=1 and len(old)<=1 and len(changed)==1,'SCOPE_TOO_LARGE')
        if old:
            h=old[0]['handle'];e=entities[h]
            require(safe_line(e) and style(e)[1:]==[256,'BYLAYER',-1,0],'REFERENCE_OR_STYLE')
            if not new and not contract:
                require(any(a['handle']==h for a in duplicate_ops(dxf)),'UNEXPLAINED_EXTRA')
            if e.dxftype()=='LINE' and new and len(new[0])==2:
                pts=new[0];left=tuple(e.dxf.start)[:2]
                if math.dist(left,pts[-1])<math.dist(left,pts[0]):pts=pts[::-1]
                require(max(math.dist(a,b)*f for a,b in zip([left,tuple(e.dxf.end)[:2]],pts))<=.5,'SHIFT')
                ops.append(dict(action='reshape',handle=h,layer=layer,points=pts));continue
            ops.append(dict(action='erase',handle=h,layer=layer))
        for pts in new:
            op=dict(action='add',layer=layer,points=pts)
            if len(pts)>2 and any(v.get('hidden_layer')==layer and v.get('hidden_sequence')=='CONTINUOUS_DASH' for v in views):
                op['across182']=True
            ops.append(op)
    if cfg:
        native={x['id']:x for x in read(measure) if x['kind']=='DIM'}
        for target in cfg.get('dimensions',[]):
            h=target['handle'];e=entities[h];t=e.dxf.text
            if t in ('','<>','(<>)',None):continue
            obs=native[h]
            require(re.fullmatch(r'[0-9]+([.,][0-9]+)?',t) and abs(target['mm']-obs['measure']*f)<.00001 and obs['linearFactor']==1,'UNSAFE_DIMENSION')
            require(np.allclose(np.array([tuple(e.dxf.defpoint2)[:2],tuple(e.dxf.defpoint3)[:2]])*f,[target['p1_mm'],target['p2_mm']],atol=.00001,rtol=0),'BROKEN_WITNESS')
            ops.append(dict(action='clearLiteral',handle=h,layer=e.dxf.layer,oldText=t))
        observed=[e for e in entities.values() if e.dxftype()=='TEXT']
        want=Counter(cfg.get('texts',[]));got=Counter(e.dxf.text for e in observed)
        if want!=got:
            a=list((want-got).elements());b=list((got-want).elements())
            require(len(a)==len(b)==1 and a[0] in (cfg['name'],cfg['number'],'REV '+cfg['revision']),'TEXT_NOT_OWNED')
            e,=[e for e in observed if e.dxf.text==b[0]]
            # A lone differing string is not enough. Require its anchor in the locked title row.
            title=[cfg['name'],cfg['number'],'REV '+cfg['revision']]
            others=[x for x in observed if x.dxf.text in title]
            if 'title_mm' in cfg:
                anchors=['DESCRIPTION','DRAWING NO.','REVISION']
                l,bottom,r,t=cfg['title_mm'];k=f/cfg['scale']
                for value,caption in zip(title,anchors):
                    label,=[x for x in observed if x.dxf.text==caption]
                    target,=[x for x in observed if x.dxf.text==(b[0] if value==a[0] else value)]
                    x,y=np.array(list(target.dxf.insert)[:2])*k
                    cx,cy=np.array(list(label.dxf.insert)[:2])*k
                    require(l<x<r and bottom<y<cy<t and abs(x-cx)<.05 and abs(cy-y-10)<.05 and label.dxf.layer==target.dxf.layer,'TITLE_CELL')
            else:
                require(len(others)==2 and all(abs(x.dxf.insert.y-e.dxf.insert.y)*f<.002 and x.dxf.layer==e.dxf.layer for x in others),'NOT_TITLE_ROW')
                require([x.dxf.text if x!=e else a[0] for x in sorted([e]+others,key=lambda x:x.dxf.insert.x)]==title,'TITLE_ORDER')
            ops.append(dict(action='text',handle=e.dxf.handle,layer=e.dxf.layer,oldText=b[0],newText=a[0]))
    return ops,views

def unchanged(before,after,ops):
    from audit156 import poly
    d,left=base_doc(before);n,right=base_doc(after)
    require(n.units==d.units,'UNIT_DRIFT')
    def layers(x):
        return {l.dxf.name:(l.dxf.color,l.dxf.flags,l.dxf.linetype,l.dxf.lineweight,l.dxf.plot) for l in x.layers}
    require(layers(d)==layers(n),'STYLE_DRIFT')
    erased={o['handle'] for o in ops if o['action']=='erase'}
    other={o['handle']:o for o in ops if o['action'] not in ('erase','add','arc182','bore182')}
    require(left.keys()-right.keys()==erased,'UNPLANNED_ERASURE')
    for h in left.keys()&right.keys():
        a=left[h];b=right[h]
        if h not in other:
            require(signature(a)==signature(b),'UNPLANNED_CHANGE_'+h)
            continue
        op=other[h]
        require(style(a)==style(b) and a.dxftype()==b.dxftype(),'PROPERTY_DRIFT')
        if op['action']=='text':
            require(b.dxf.text==op['newText'] and a.dxf.insert.isclose(b.dxf.insert) and a.dxf.height==b.dxf.height and a.dxf.style==b.dxf.style,'TEXT_DRIFT')
        elif op['action']=='clearLiteral':
            require(b.dxf.text in ('','<>',None) and abs(a.get_measurement()-b.get_measurement())<1e-8,'DIMENSION_DRIFT')
        else:require(np.allclose(poly(b),op['points'],rtol=0,atol=1e-7),'ENDPOINT_DRIFT')
    added=[o for o in ops if o['action'] in ('add','bore182','arc182')];ids=right.keys()-left.keys()
    require(len(added)==len(ids)<=2,'UNPLANNED_ADD')
    for r in added:
        if len(added)==2:
            require(r['action']=='add','MULTIPLE_NONLINEAR')
            matches=[k for k in ids if right[k].dxftype()=='LINE' and np.allclose(poly(right[k]),r['points'],rtol=0,atol=1e-7)]
            require(len(matches)==1,'AMBIGUOUS_NEW_ENTITY')
            ent=right[matches[0]];ids.remove(matches[0])
        else:ent=right[next(iter(ids))]
        require(ent.dxf.layer==r['layer'],'NEW_ENTITY_LAYER')
        if r.get('across182'):require(ent.dxftype()=='LWPOLYLINE' and ent.dxf.flags&128,'DASH_PHASE_RESET')
        if r['action']=='add':require(np.allclose(poly(ent),r['points'],rtol=0,atol=1e-7),'NEW_ENTITY_DRIFT')
        else:
            require(ent.dxftype()==('ARC' if r['action']=='arc182' else 'CIRCLE'),'NEW_KIND')
            require(np.allclose(tuple(ent.dxf.center)[:2],r['points'][0],rtol=0,atol=1e-7) and abs(ent.dxf.radius-r['points'][1][0])<1e-7,'NEW_CARRIER')
            if ent.dxftype()=='ARC':
                for a,b in [(ent.dxf.start_angle,r['points'][1][1]),(ent.dxf.end_angle,r['points'][2][0])]:
                    require(abs(math.remainder(math.radians(a)-b,math.tau))<1e-8,'NEW_ARC_SWEEP')
    return len(left)

def proposal(src,mode):
    dxf=src/'readback.dxf'
    if mode=='internal':
        from .recover182 import infer
        evidence=infer(dxf,src/'measured.json')
        require(evidence['status']=='PROPOSED','NO_UNIQUE_INTRA_DRAWING_PROOF')
        return [x['operation'] for x in evidence['candidates']],[x['proof'] for x in evidence['candidates']]
    if mode=='duplicate':return duplicate_ops(dxf),[]
    if mode=='approved':return baseline_ops(dxf,src/'previous.dxf'),[]
    require(mode in ('model','inferred'),'MODE')
    return plan_model(src/'model.step',dxf,src/'measured.json',src/'contract.json' if mode=='model' else None,src/'registration.json' if mode=='inferred' else None)

def initialize(root,native,**attachments):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)
        for k in ['readback.dxf','measured.json','sheet.pdf','sheet.dwg']:shutil.copyfile(Path(native)/k,f/k)
        names={'contract':'contract.json','step':'model.step','registration':'registration.json','reference':'previous.dxf','plot':'plot.json'}
        for n,v in attachments.items():shutil.copyfile(v,f/names[n])
        return cp.init(root,f)
def preview(root,mode):
    s=cp.status(root);source=cp.current(root)
    try:
        ops,refs=proposal(source,mode)
        require(0<len(ops)<=8,'NO_UNIQUE_BOUNDED_EDIT')
        return dict(approved=False,status='PROPOSED',revision=s['revision'],mode=mode,internal_evidence=refs if mode=='internal' else None,
            token=digest([s['revision'],mode,ops]),changes=[dict({k:v for k,v in x.items() if k!='points'},vertices=len(x.get('points',[]))) for x in ops])
    except Exception as ex:return dict(status='HOLD',approved=False,reason=str(ex)[:155])
def apply(root,mode,revision,token,dll):
    def build(src,stage):
        ops,views=proposal(src,mode)
        require(0<len(ops)<=8 and digest([revision,mode,ops])==token,'STALE_PLAN')
        cfg=read(src/'contract.json') if mode=='model' else {}
        plan=read(src/'plot.json') if (src/'plot.json').exists() else dict(scale=cfg['scale']/cfg['mm_per_unit'],paper=cfg['paper'])
        require(set(plan)<=set('paper scale plotOrigin181 census180 probe181'.split()),'PLOT_ONLY')
        plan.update(census180=True,probe181=True,changes180=ops,managedLayers181=sorted({x['layer'] for x in ops}))
        with tempfile.TemporaryDirectory() as tmp:
            n=Path(tmp)/'copy';backend(src/'sheet.dwg',n,plan,dll,recheck=True)
            count=unchanged(src/'readback.dxf',n/'readback.dxf',ops)
            for f in src.iterdir():shutil.copyfile(n/f.name if (n/f.name).exists() else f,stage/f.name)
            if mode in ('model','inferred'):
                from .run import capture
                if mode=='model':
                    summary=capture(stage,Path(tmp)/'full',step=stage/'model.step',contract=stage/'contract.json')
                    require(summary['status']=='REVIEW','RECHECK_'+str(summary['flags'][:4]+summary['unknown'][:3]))
                    count+=summary['checks']
                else:
                    import geom190
                    changed=[v for v in views if any(op['layer'] in [v['layer'],v.get('hidden_layer')] for op in ops)]
                    require(len(changed)==1,'UNKNOWN_PLACEMENT')
                    report=geom190.review(stage/'model.step',stage/'readback.dxf',changed)
                    require(report['status']=='REVIEW' and not diff(stage/'model.step',stage/'readback.dxf',changed),'INFERRED_RECHECK')
                    count+=len(report['rows'])
            if mode=='internal':
                from .recover182 import infer
                require(not infer(stage/'readback.dxf',stage/'measured.json')['candidates'],'AMBIGUOUS_AFTER_REOPEN')
            if mode=='approved':
                require(not baseline_ops(stage/'readback.dxf',stage/'previous.dxf'),'BASELINE_DIFFERENCE')
            if mode=='duplicate':require(not duplicate_ops(stage/'readback.dxf'),'DUPLICATE_REMAINS')
            write(stage/'scope181.json',dict(checks=count,mode=mode,scope='LOCAL_EDIT_ONLY',approved=False))
        return dict(status='REOPENED',approved=False)
    def verify(stage):
        def sha(f):return file_hash(stage/f)
        d,x=base_doc(stage/'readback.dxf')
        rows=[o['id'] for o in read(stage/'measured.json') if o['kind']=='CENSUS']
        require(Counter(rows)==Counter(x.keys()) and (stage/'sheet.pdf').read_bytes().startswith(b'%PDF-'),'INCOMPLETE_REOPEN')
        return dict(status='REVIEW',approved=False,evidence=dict(dwg=sha('sheet.dwg'),pdf=sha('sheet.pdf'),readback=sha('readback.dxf'),
              measured=sha('measured.json'),checks=read(stage/'scope181.json')['checks']))
    return cp.transact(root,revision,'review181 '+mode,build,verify)
