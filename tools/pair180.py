"""Run a drafting MCP server over stdio from binding to native reopen."""
from pathlib import Path
import os,sys,json,subprocess,time
import drafting180 as d
def run(h,task,region):
    folder=h/'legacy'/region;source=task/(region.split('-')[0]+'.json')
    if not folder.exists():d.bind(folder,task=source)
    os.environ['CAD180_DLL']=str(h/'bin/CadReview14.dll')
    server=Path(d.__file__).with_name('mcp180.py')
    log=(folder/'console.log').open('w')
    client=subprocess.Popen([sys.executable,'-B',str(server),'--drafting','--allow-draw','--workspace',str(folder)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,encoding='utf8')
    seq=[]
    def send(method,params={},notify=False):
        req=dict(jsonrpc='2.0',method=method,params=params)
        if not notify:req['id']=len(seq)+1
        client.stdin.write(json.dumps(req)+'\n');client.stdin.flush()
        if not notify:
            raw=client.stdout.readline()
            resp=json.loads(raw);seq.append(method)
            if 'error' in resp:raise RuntimeError(resp)
            return resp['result']
    def call(name,**args):
        res=send('tools/call',dict(name='call_tool',arguments=dict(name=name,arguments=args)))
        if res['isError']:raise RuntimeError(str(res)[:450])
        return json.loads(res['content'][0]['text'])
    try:
        send('initialize',dict(protocolVersion='2025-06-18'));send('notifications/initialized',notify=True)
        print(region,len(send('tools/list')['tools']),flush=True)
        cfg=call('plan_startup')
        for n in ['plan_style','plan_chain','plan_parts']:call(n)
        for role in ['part','assembly']:call('plan_sheet',role=role)
        r=call('draw_pair',binding=cfg['binding'])
        assert r==call('draft_status')
        for role in ['part','assembly']:
            obs=call('draft_progress',role=role)
            assert obs['final']['status']=='REVIEW'
            call('draft_print',role=role,region='sheet')
        print(region,r['status'],len(seq),flush=True)
    finally:
        client.stdin.close();client.wait(15);log.close()
if __name__=='__main__':
    for region in sys.argv[3:]:
        try:run(Path(sys.argv[1]),Path(sys.argv[2]),region)
        except Exception:import traceback;traceback.print_exc()
