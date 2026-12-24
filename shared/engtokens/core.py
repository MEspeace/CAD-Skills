"""Shared, strictly typed JSON records. No implicit rounding, trusted approval or hidden geometry."""
from pathlib import Path
import json,hashlib,re,math
from .impact import impact

def require(ok,key):
    if not ok:raise ValueError(key)
def canon(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))
def digest(value):
    return hashlib.sha256(canon(value).encode('utf8')).hexdigest()
def file_hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def _unique(rows):
    result={}
    for k,v in rows:
        require(k not in result,'duplicate key: '+k)
        result[k]=v
    return result
def parse(text):
    obj=json.loads(text,object_pairs_hook=_unique,parse_constant=lambda s:require(False,'nonfinite'))
    canon(obj)
    return obj
def read(path):return parse(Path(path).read_text('utf-8-sig'))
def write(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    s=canon(value)
    with p.open('x',encoding='utf8',newline='\n') as f:f.write(s)
TEMPLATE=read(Path(__file__).with_name('template.json'))
def node(kind,data,deps=()):
    return dict(kind=kind,data=data,deps=list(deps))
def new(domain,project,policy,files):
    return dict(header=dict(schema=TEMPLATE['schema'],template=digest(TEMPLATE),domain=domain,project=project),
            files=dict(files),nodes={'policy':node('policy',dict(template=TEMPLATE,requirements=policy))})
def add(doc,key,kind,data,*deps):
    require(key not in doc['nodes'],'id conflict')
    doc['nodes'][key]=node(kind,data,tuple(deps) or ('policy',));return key
def validate(doc):
    require(type(doc)==dict and set(doc)=={'header','files','nodes'},'bad snapshot')
    h=doc['header'];nodes=doc['nodes']
    require(set(h)=={'schema','template','domain','project'} and h['schema']==TEMPLATE['schema'] and
        h['template']==digest(TEMPLATE) and type(h['project'])==str and h['project'].strip() and
        h['domain'] in ('step','cad','solidworks','review'),'bad header')
    require(type(doc['files'])==dict and doc['files'] and all(type(k)==str and k and type(v)==str and
        re.fullmatch('[0-9a-f]{64}',v) for k,v in doc['files'].items()),'source required')
    require(len(nodes)>1 and nodes.get('policy',{}).get('kind')=='policy' and
            nodes['policy']['data']['template']==TEMPLATE and not nodes['policy']['deps'],'policy missing')
    for key,q in nodes.items():
        require(type(key)==str and key and re.fullmatch('[a-z][a-z0-9_]*',q['kind']) and
                type(q['data'])==dict and (key=='policy' or q['deps']),'unbound record')
        if q['kind']=='occurrence':
            ref=q['data']['ref']
            require(ref in q['deps'] and nodes.get(ref,{}).get('kind') in ['definition','assembly'],'bad part reference')
            pose=q['data']['pose']
            require(len(pose)==12 and all(type(x) in (float,int,str) and math.isfinite(float(x)) for x in pose),'bad pose')
        if q['kind']=='quantity':
            from .units import verify_quantity
            verify_quantity(q['data'])
    impact({},nodes)
    return True
def change(before,after):
    validate(before);validate(after)
    require(before['header']==after['header'],'different project or schema')
    result=impact(before['nodes'],after['nodes'])
    result['files_changed']=before['files']!=after['files']
    result['global_review']=result['files_changed'] or bool(result['affected'])
    return result
def difference(before,after):
    from .wire import columns
    summary=change(before,after)
    ids=sorted(summary['updated']+summary['added'])
    return {'op':'et-delta/1','base':digest(before),'target':digest(after),'files':after['files'],
        'drop':summary['deleted'],'put':columns({i:after['nodes'][i] for i in ids}),
        'scope':digest(summary)}
def apply_delta(before,patch):
    from .wire import uncolumns
    require(type(patch)==dict and set(patch)=={'op','base','target','files','drop','put','scope'}
        and patch['op']=='et-delta/1' and patch['base']==digest(before),'stale or malformed patch')
    require(type(patch['drop'])==list and len(set(patch['drop']))==len(patch['drop']),'duplicate removal')
    nodes=dict(before['nodes']);put=uncolumns(patch['put'])
    for key in patch['drop']:
        require(key in nodes and key not in put,'ambiguous removal')
        del nodes[key]
    for key,v in put.items():
        require(key not in nodes or canon(nodes[key])!=canon(v),'redundant update')
        nodes[key]=v
    out=dict(header=before['header'],files=patch['files'],nodes=nodes)
    summary=change(before,out)
    require(digest(out)==patch['target'] and digest(summary)==patch['scope'],'bad result or impact')
    return parse(canon(out)),summary
