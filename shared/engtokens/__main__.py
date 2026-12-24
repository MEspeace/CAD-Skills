"""python -m engtokens {step,pack,unpack,delta,apply,impact,verify,init} ..."""
import argparse,sys
from pathlib import Path
from .core import *
from .wire import pack,unpack
from .incremental import inspect,replay

def snapshot(file):
    x=read(file)
    if x.get('op')=='et-columns/1':return unpack(x)
    validate(x)
    return x

def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['step','pack','unpack','delta','apply','impact','verify','init'])
    p.add_argument('paths',nargs='*',type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--project');a=p.parse_args(argv)
    require(len(a.paths)==(0 if a.mode=='init' else 2 if a.mode in ('apply','impact','delta') else 1),'wrong number of paths')
    if a.mode=='step':
        from .step import extract
        require(a.project,'supply a stable project ID')
        value=pack(extract(a.paths[0],a.project))
    elif a.mode=='init':
        value=new('review',a.project or 'sample',dict(revision='A',view='front'),{'source':'0'*64})
        add(value,'d1','quantity',dict(raw='0.6250',unit='in',value='15.875',base='mm'))
        add(value,'view1','view',dict(name='front',unit='mm'),'d1')
    else:
        old=snapshot(a.paths[0])
        if a.mode=='pack':value=pack(old)
        elif a.mode=='unpack':value=old
        elif a.mode=='verify':
            status=inspect(old,'et-local/1')
            value=dict(digest=digest(old),nodes=len(old['nodes']),checks=status['report']['state'],approved=False)
        elif a.mode=='apply':
            patch=read(a.paths[1]);doc,_=apply_delta(old,patch)
            value=pack(doc)
        else:
            newdoc=snapshot(a.paths[1])
            value=difference(old,newdoc) if a.mode=='delta' else change(old,newdoc)
    if a.out:write(a.out,value)
    else:print(canon(value))
    return 2 if a.mode=='verify' and value['checks']!='REVIEW' else 0
if __name__=='__main__':
    try:sys.exit(execute())
    except Exception as e:
        print(canon(dict(status='HOLD',approved=False,reason=str(e)[:230])),file=sys.stderr)
        sys.exit(1)
