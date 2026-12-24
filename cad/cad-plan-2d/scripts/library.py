"""Search the bundled edition catalog offline. Optional user-provided document library."""
import argparse,hashlib,sys,json,re
from pathlib import Path
from project import BASE,load
def normalize(q):
    return re.sub(r'[^a-zA-Z0-9\u3400-\u9fff]','',q).lower()
def inventory(root):
    if root is None:return {}
    root=root.resolve(strict=True)
    index=load(root/'local.json')
    results={}
    for row in index:
        key=row['edition'];relative=Path(row['pdf'])
        if relative.is_absolute() or relative.drive or '..' in relative.parts or relative.suffix.lower()!='.pdf':
            raise ValueError('library requires a local relative PDF filename')
        if key in results:raise ValueError('duplicate edition '+key)
        pdf=(root/relative).resolve()
        if not pdf.is_relative_to(root):raise ValueError('file outside library')
        state='MISSING'
        if pdf.is_file():
            content=pdf.read_bytes()
            state='BAD_PDF'
            if content.startswith(b'%PDF-') and b'%%EOF' in content[-4096:]:
                state='HASH_MATCH' if hashlib.sha256(content).hexdigest()==row.get('sha256') else 'HASH_MISMATCH'
        results[key]=dict(pdf=str(relative),integrity=state,document_kind=row.get('document_kind','unverified'))
    return results
def search(q,root=None):
    docs=inventory(root)
    index=load(BASE/'references/catalog.json')
    index.update(load(BASE/'references/cn-catalog.json'))
    for key in docs:
        if key not in index:index[key]=dict(topic='外部资料，仅校验文件',profiles=[],link='')
    for key,row in index.items():
        if q and q.upper() not in row['profiles'] and normalize(q) not in normalize(key+' '+row['topic']):continue
        yield dict(edition=key,**row,file=docs.get(key,'NOT_BUNDLED'))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('query',nargs='?',default='')
    p.add_argument('--local',type=Path)
    a=p.parse_args()
    try:
        rows=list(search(a.query,a.local))
        print(json.dumps(rows,ensure_ascii=False,indent=2))
        if not rows:sys.exit(2)
        if any(isinstance(r['file'],dict) and r['file']['integrity']!='HASH_MATCH' for r in rows):sys.exit(3)
    except (ValueError,OSError,TypeError,KeyError) as e:sys.exit(str(e))
