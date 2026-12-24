"""1.7.1 integration. Bind the checked DWG and its verified native readback, including fresh reopens."""
from pathlib import Path
from startup171 import check,read,require,sha
def export_pair(source,root,result,out,pages=None):
    from engtokens import pack,unpack,canon,write,digest
    from engtokens.native import cad
    from engtokens.step import extract
    require(result['status']=='REVIEW' and result['approved'] is False,'UNVERIFIED_PROJECT')
    task=read(source);cfg=check(task,root)
    require(result['source']==cfg['task_hash'],'REVISION')
    docs={};out=Path(out)
    for role in ('part','assembly'):
        paper=cfg['sheets'][role];title=paper['title']
        key=title['NUMBER'];step=root/(role+'.step')
        require(sha(step)==result['model'][role],'STEP_CHANGED')
        native=(pages or root)/role/'native'
        require(sha(root/role/'native/sheet.dwg')==result['sheets'][role]['artifacts']['sheet.dwg'],'DWG_SOURCE_CHANGED')
        for k,v in result['sheets'][role]['artifacts'].items():
            require(sha(native/k)==v,'NATIVE_CHANGED')
        model=extract(step,key)
        drawing=cad(native,key,task['unit'],paper['precision'],dict(role=role,profile=task['profile'],
              scale=title['SCALE'],name=title['NAME'],revision=title['REV'],lock=sha(root/'startup.lock.json'),
              model=digest(model),source=cfg['task_hash']))
        for kind,d in [('model',model),('sheet',drawing)]:
            msg=pack(d)
            require(canon(unpack(msg))==canon(d),'TRANSPORT_CHANGED')
            docs[role+'-'+kind]=msg
    check(task,root);out.mkdir(exist_ok=False,parents=True)
    for k,m in docs.items():write(out/(k+'.json'),m)
    info={k:v['sha256'] for k,v in docs.items()}
    write(out/'manifest.json',dict(source=cfg['task_hash'],tokens=info,approved=False))
    return info
