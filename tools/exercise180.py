"""Drive the same restricted calls as an MCP client. Frozen inputs and blind AI folders are never written."""
import sys,os,json,shutil,traceback
from pathlib import Path
import checkpoint180 as cp,engine180 as e
from native14 import read,write,digest
from mcp180 import Server
h=Path(sys.argv[1]);os.environ['CAD180_DLL']=str(h/'bin/CadReview14.dll')
def run(k):
    work=h/'patch'/k
    work.mkdir(parents=True,exist_ok=True)
    if not (work/'.history180/HEAD').exists():assert cp.init(work,h/'verified'/k)['status']=='READY'
    server=Server(work,e.catalog(),e.dispatch,allow_repair=True)
    call=lambda n,**kw:server.call('call_tool',dict(name=n,arguments=kw))
    before=call('history_status');proposal=call('repair_preview')
    print(k,proposal.get('reason'),proposal.get('status'),flush=True)
    if proposal['status']=='PROPOSED':
        receipt=call('repair_apply',revision=proposal['revision'],plan=proposal['plan'])
    else:receipt=proposal
    print(k,receipt['status'],receipt.get('reason'),flush=True)
    result=dict(before=before,proposal=proposal,receipt=receipt)
    if receipt['status']=='REVIEW':
        result['after']=call('program_findings')
        shutil.copytree(cp.current(work),h/'repaired'/k)
        result['rollback']=call('repair_rollback',revision=receipt['revision'])
        assert result['rollback']['status']=='ROLLED_BACK' and result['rollback']['snapshot']==before['snapshot']
        result['stale']=call('repair_apply',revision=proposal['revision'],plan=proposal['plan'])
        assert result['stale']['status']=='HOLD'
    assert digest(cp.current(work)/'sheet.dwg')==digest(h/'verified'/k/'sheet.dwg')
    d=h/'receipts';d.mkdir(exist_ok=True)
    p=d/(k+'.json')
    if p.exists():p.rename(p.with_suffix('.'+str(len(list(d.glob(k+'*'))))+'.old'))
    write(p,result)
for k in sys.argv[2:]:
    try:run(k)
    except Exception:traceback.print_exc()
