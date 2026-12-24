"""Reopen the saved DWG in a fresh Core Console process without rebuilding from the writer."""
from native14 import backend
from startup171 import read,sha,write,require
from pathlib import Path
import subprocess

def copy_readback(source,dest,dll,s):
    doc=source/'native/sheet.dwg'
    snap=read(source/'sealed.json')
    require(snap['sheet.dwg']==sha(doc),'DWG_CHANGED')
    dest.mkdir(exist_ok=False,parents=True)
    n=dest/'native'
    backend(doc,n,dict(scale=s['paper_factor'],paper=s['paper_mm']),dll,recheck=True)
    require(sha(n/'sheet.dwg')==snap['sheet.dwg']==sha(doc),'RECHECK_WRITE')
    write(dest/'sealed.json',{k:sha(n/k) for k in ('sheet.dwg','readback.dxf','measured.json','sheet.pdf')})
    subprocess.run(['pdftoppm','-singlefile','-scale-to','2580','-png',n/'sheet.pdf',n/'sheet'],
                   check=True,capture_output=True,timeout=120)
