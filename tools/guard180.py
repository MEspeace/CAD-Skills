"""Inject an off-plan text change into an actual staged native copy."""
import os,sys
from pathlib import Path
import checkpoint180 as cp, repair180 as r
from native14 import digest,read,write
from unittest.mock import patch
def run(h):
    k='77BA42F8';ws=h/'intrusion'
    os.environ['CAD180_DLL']=str(h/'bin/CadReview14.dll')
    assert cp.init(ws,h/'verified'/k)['status']=='READY'
    original=cp.status(ws);p=cp.current(ws);sig=digest(p/'sheet.dwg')
    proposal=r.preview(p,original['revision'])
    assert proposal['status']=='PROPOSED'
    before=r.measure
    import ezdxf
    entity=next(e for e in ezdxf.readfile(p/'readback.dxf').modelspace().query('TEXT') if e.dxf.text=='CHECK FIT BEFORE RELEASE')
    def inject(dwg,out,job,dll,changes):
        bad=dict(action='text',layer='text',handle=entity.dxf.handle,oldText=entity.dxf.text,newText='NEW UNAUTHORIZED TEXT')
        before(dwg,out,job,dll,changes+[bad])
    with patch('repair180.measure',new=inject):res=r.apply(ws,original['revision'],proposal['plan'])
    print(res)
    assert res['status']=='HOLD' and res['reason'].startswith('UNEXPECTED_EDIT_')
    assert cp.status(ws)['revision']==original['revision'] and digest(cp.current(ws)/'sheet.dwg')==sig
    write(h/'intrusion.json',dict(original=original,receipt=res,sha=sig,unaltered=True))
if __name__=='__main__':run(Path(sys.argv[1]))
