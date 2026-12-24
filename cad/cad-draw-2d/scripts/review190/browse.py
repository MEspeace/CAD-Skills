"""Read a closed review directory. Never resolve a client-provided file path."""
import base64,os,re
from .ledger import load,read,file_hash,require
from discover180 import validate
def catalog():
    def tool(name,description,props,required):
        return dict(name=name,description=description,inputSchema=dict(type='object',properties=props,
           required=required,additionalProperties=False),annotations=dict(readOnlyHint=True,destructiveHint=False))
    text=dict(type='string',minLength=1,maxLength=160)
    return [tool('ledger_index','Print pages, feature and dimension census. 动态清单',{},[]),
      tool('ledger_page','Read a complete page of obligations by kind and cursor. 特征、尺寸分页',
          dict(kind=text,cursor=dict(type='integer',minimum=0),limit=dict(type='integer',minimum=1,maximum=100)),[]),
      tool('ledger_detail','Follow an evidence identifier. 原始数值及证据',dict(id=text),['id']),
      tool('ledger_tile','One bound paper tile PNG. 真实打印分区',dict(id=dict(type='string',pattern='^P[0-9]+T[0-9]+$')),['id'])]
def dispatch(root,name,args):
    schema=next(t['inputSchema'] for t in catalog() if t['name']==name);validate(args,schema)
    report,rows=load(root);blind=os.environ.get('CAD180_BLIND')=='1'
    if name=='ledger_index':
        return dict(revision=report['revision'],counts=report['counts'],available=sorted(set(v['kind'] for v in rows.values())),
            sheets=report['info'].get('papers',[]),approved=False)
    def summary(k):
        r=rows[k];s=dict(id=k,kind=r['kind'],token=r['token'])
        if not blind:s.update(status=r['status'],reason=r['reason'])
        return s
    if name=='ledger_page':
        keys=[k for k,v in rows.items() if v['kind']==args.get('kind',v['kind'])]
        i=args.get('cursor',0);end=i+args.get('limit',30)
        require(i<=len(keys),'cursor')
        return dict(total=len(keys),items=[summary(k) for k in keys[i:end]],next=end if end<len(keys) else None)
    k=args['id']
    if name=='ledger_tile':
        require(re.fullmatch('P[0-9]+T[0-9]+',k),'tile')
        f=root/(k+'.png')
        require(f.resolve()==f and rows['TILE/'+k]['evidence']['sha256']==file_hash(f),'STALE_IMAGE')
        return dict(id=k,_image=dict(mimeType='image/png',data=base64.b64encode(f.read_bytes()).decode()))
    r=summary(k);e=rows[k]['evidence']
    if blind and isinstance(e,dict):e={field:v for field,v in e.items() if field not in ('issues','unknown','reason','status')}
    r['evidence']=e
    return r
