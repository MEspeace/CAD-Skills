"""The NVC225 A3 machining reference retains revision 1.6.0 on every page."""
from pathlib import Path
import sys
from pack161 import get,sha,put
from pypdf import PdfWriter,PdfReader
import shutil

def run(h,out):
    loc=h/'chain/pilot/NVC225';file=out/'cases/NVC225'
    assert get(loc/'status.json')['status']=='NATIVE_REVIEW'
    assert get(h/'location/audit.json')['centres']==get(h/'sizes/audit.json')['printed']==16
    files=[loc/str(i) for i in [1,2,3]]+[h/'location/1',h/'location/2',h/'sizes/1']
    pdf=PdfWriter();record=[]
    for i,page in enumerate(files,1):
        n=page/'native';ck=get(page/'checks.json');q=get(page/'proof.json')
        assert q['source']==get(loc/'status.json')['source_sha256']
        assert sha(n/'sheet.dwg')==ck['dwg_hash'] and sha(n/'readback.dxf')==ck['readback_hash']
        assert sha(n/'sheet.pdf')==ck['pdf_hash'] and not ck['native']['plot']['failures']
        pdf.append(str(n/'sheet.pdf'),outline_item=str(i)+' / '+q['mode'])
        shutil.copyfile(n/'sheet.dwg',file/('master-'+str(i)+'.dwg'))
        record.append([q['mode'],ck['dwg_hash']])
    saved=file/'NVC225-reference.pdf'
    with saved.open('wb') as f:pdf.write(f)
    pdf.close()
    result=PdfReader(saved)
    assert len(result.pages)==6
    for p,folder in zip(result.pages,files):
        assert p.get_contents().get_data()==PdfReader(folder/'native/sheet.pdf').pages[0].get_contents().get_data()
    put(file/'reference.json',dict(revision='1.6.0',approval=False,records=record,
        stations=get(h/'location/audit.json'),features=get(h/'sizes/audit.json')))
    print(len(files),'sheets verified')

if __name__=='__main__':run(*map(Path,sys.argv[1:3]))
