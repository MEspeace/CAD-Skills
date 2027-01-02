"""Protocol and policy tests with a synthetic backend. No open files, COM or CAD session required."""
import asyncio
import os
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'
sys.path.insert(0, str(SCRIPTS))
from discover180 import Catalogue, BadInput
from mcp180 import Server, serve, encode, VERSIONS, MAX_REQUEST_BYTES


def rpc(method, **params):
    return dict(jsonrpc='2.0', id=0, method=method, params=params)


async def ask(session, tool, arguments):
    """Call a tool and keep the wire names, which SDK 1.x and 2.x expose differently."""
    result = await session.call_tool(tool, arguments)
    return SimpleNamespace(**result.model_dump(by_alias=True))


def start(server, protocol=VERSIONS[0]):
    result = server.handle(rpc('initialize', protocolVersion=protocol, clientInfo=dict(name='test', version='1'), capabilities={}))
    assert server.handle(dict(jsonrpc='2.0', method='notifications/initialized')) is None
    return result['result']


def op(name, desc='local card', aliases=None, readonly=True, **properties):
    return dict(name=name, description=desc, aliases=aliases or [], annotations=dict(readOnlyHint=readonly),
                inputSchema=dict(type='object', properties=properties, required=list(properties)))


def demo():
    return [
        op('inspect_dim', 'Inspect dimension', ['DIM', '标注实测'], count={'type': 'integer', 'minimum': 1, 'maximum': 3}),
        op('nearby', 'Render region', ['局部截图'], x={'type': 'number', 'minimum': 0}),
        op('instances', 'List assembly parts', ['装配实例'], kind={'type': 'string', 'enum': ['p', 'q']}),
        op('lookup', 'Look up a handle', key={'type': 'string', 'minLength': 1, 'maxLength': 64}),
        op('vector', 'Axis', coords={'type': 'array', 'items': {'type': 'number'}, 'minItems': 2, 'maxItems': 2}),
        op('repair_one', 'Repair geometry', ['修正'], False, confirm={'type': 'boolean'}),
    ]


def proxy(name, **args):
    return rpc('tools/call', name='call_tool', arguments=dict(name=name, arguments=args))


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.cat = Catalogue(demo())

    def test_default(self):
        self.assertEqual([t['name'] for t in self.cat.public()], ['search_tools', 'describe_tool', 'call_tool'])
        self.assertTrue(all(t['annotations']['readOnlyHint'] for t in self.cat.public()))

    def test_alias(self):
        for query in ('dim', 'ＤＩＭ', 'Inspect Dim', '标注实测', '尺寸'):
            self.assertEqual(self.cat.search(query)['matches'][0]['name'], 'inspect_dim')

    def test_chinese(self):
        self.assertEqual(self.cat.search('画面局部截图')['matches'][0]['name'], 'nearby')
        self.assertEqual(self.cat.search('三维装配实例')['matches'][0]['name'], 'instances')

    def test_search_limit_is_explicit(self):
        answer = self.cat.search('*', 1)
        self.assertEqual((answer['returned'], answer['total'], answer['truncated']), (1, 5, True))
        self.assertNotIn('inputSchema', answer['matches'][0])

    def test_zero(self):
        self.assertEqual(self.cat.search('gibberishxyz')['matches'], [])

    def test_write_hidden_on_all_surfaces(self):
        for eager in [False, True]:
            cat = Catalogue(demo(), eager=eager)
            self.assertNotIn('repair_one', cat.tools)
            self.assertNotIn('repair_one', encode(cat.public()))
            self.assertNotIn('repair_one', encode(cat.search('repair')))

    def test_no_hints_or_contradictory(self):
        for hints in ({}, {'readOnlyHint': True, 'destructiveHint': True}):
            card = op('contradictory')
            card['annotations'] = hints
            self.assertFalse(Catalogue([card]).tools)

    def test_permission_and_annotations(self):
        cat = Catalogue(demo(), allow_repair=True)
        self.assertTrue(cat.front['call_tool']['annotations']['destructiveHint'])
        self.assertFalse(cat.tools['repair_one']['annotations']['readOnlyHint'])
        self.assertTrue(cat.front['describe_tool']['annotations']['readOnlyHint'])

    def test_blind_filter(self):
        tools = demo() + [dict(op('privileged'), hiddenForBlind=True)]
        for eager in (True, False):
            normal = Catalogue(tools, eager=eager)
            self.assertNotIn('hiddenForBlind', encode(normal.tools))
            blind = Catalogue(tools, eager=eager, blind=True)
            self.assertNotIn('privileged', blind.tools)
            self.assertNotIn('privileged', encode(blind.search('*')))
            with self.assertRaises(BadInput):
                Catalogue(tools, eager=eager, blind=True, allow_repair=True)

    def test_invalid_catalogue(self):
        for table in ([op('search_tools')], [op('abc'),op('abc')], [op('call_tool')],
                      [op('x', path={'type':'string'})], [op('x', args={'type':'string', 'unknown':True})],
                      [dict(op('x'), annotations={'openWorldHint':True})], [op('x', shell={'type':'string'})]):
            with self.subTest(table=table), self.assertRaises(BadInput):
                Catalogue(table)

    def test_bilingual_review_routes(self):
        # Calibration set, not an estimate of general relevance. No specialist dispatch.
        import engine180
        from unittest.mock import patch
        with patch.dict(os.environ, {'CAD180_BLIND':'0'}):
            cat = Catalogue(engine180.catalog(), allow_repair=True)
        pairs = {
            'review_matrix': ('通用工程令牌全表', 'Review all scopes',
                             '全部12项证据快照', 'compare all ET facts'),
            'review_scope': ('漏画了轮廓边', 'Investigate a missing line',
                             '右视图有条边丢了', 'what evidence supports the front view'),
            'view_crop': ('显示整个PDF', 'show the plotted sheet',
                             '我想看下剖面截图', 'render full-page image'),
            'window_crop': ('纸面矩形截图', 'show custom paper rectangle',
                             '按纸面坐标切一块看', 'zoom into a custom box'),
            'drawing_overview': ('图纸实体统计', 'drawing unit and version',
                             '这张图是什么版本', 'summarize the current drawing'),
            'plan_contract': ('型号与冻结任务书', 'what are the drawing constraints',
                             '锁定的设计输入', 'retrieve frozen task'),
            'plan_views': ('主视图布置', 'projection layout',
                             '哪个位置留给俯视图', 'which angle projection is used'),
            'model_summary': ('三维模型有几个实体', 'count assembly solids',
                             'STEP里一共有多少零件', 'show my solids'),
            'feature_groups': ('几何面分组', 'feature group counts',
                             '有哪些组的圆柱面', 'how many faces in each feature family'),
            'topology_get': ('查看单个模型面的细节', 'inspect topology by node ID',
                             '能否调出三维拓扑节点', 'read STEP details by reference'),
            'layer_stats': ('图层统计', 'count each layer',
                             '按层数一下', 'layer-wise counts'),
            'entity_page': ('列出图元', 'list drawing entities',
                             '筛选某个图层里的图元', 'iterate geometry records in a layer'),
            'entity_detail': ('按句柄查看图元', 'look up one handle',
                             '实体句柄已知，查几何', 'single native entity data'),
            'dim_observe': ('标注值与测量值是否一致', 'verify dimension overrides',
                             '核查尺寸文字是否被改写', 'measurement precision'),
            'text_search': ('查找技术说明文字', 'find note text',
                             '备注里的字查一下', 'search title notes'),
            'cut_schedule': ('断面的填充证据', 'show hatching and section schedule',
                             '台阶剖视是怎么切的', 'look at hatch positions'),
            'draft_inventory': ('查绘制前的图纸', 'inventory before drawing',
                             '绘图途中统计DXF', 'inspect the DXF in progress'),
            'program_findings': ('独立程序检查结果', 'what did the checker flag',
                             '程序查出来什么问题', 'show deterministic warnings'),
            'history_status': ('能否退回上个版本', 'prior snapshot status',
                             '还可以回退吗', 'is rollback available'),
            'repair_preview': ('查看改图方案', 'preview proposed corrections',
                             '提供一个待确认的修正方案', 'inspect possible edits'),
            'repair_apply': ('修正缺陷副本', 'apply the approved repair plan',
                             '在副本上执行修正', 'commit a verified fix'),
            'repair_rollback': ('撤销刚才的改动', 'restore previous revision',
                             '恢复前一份图', 'undo change'),
        }
        for target, queries in pairs.items():
            for q in queries:
                with self.subTest(query=q):
                    self.assertEqual(cat.search(q,1)['matches'][0]['name'],target)


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.s = Server(SCRIPTS, demo(), self.dispatch)
        start(self.s)

    def dispatch(self, folder, name, params):
        self.calls.append((folder,name,params))
        return {'ok':True}

    def test_init_versions(self):
        for v in VERSIONS + ('future',):
            s = Server(SCRIPTS, demo(), self.dispatch)
            self.assertEqual(start(s,v)['protocolVersion'], v if v in VERSIONS else VERSIONS[0])
            out = s.handle(proxy('lookup',key='AA'))['result']
            self.assertEqual('structuredContent' in out, v!='2025-03-26')

    def test_before_initialization(self):
        s = Server(SCRIPTS, demo(), self.dispatch)
        self.assertEqual(s.handle(rpc('ping'))['result'], {})
        self.assertIn('error',s.handle(proxy('lookup',key='AA')))
        s.handle(rpc('initialize', protocolVersion=VERSIONS[0]))
        self.assertIn('error',s.handle(proxy('lookup',key='AA')))
        self.assertFalse(self.calls)

    def test_describe(self):
        out = self.s.handle(rpc('tools/call', name='describe_tool',arguments={'name':'inspect_dim'}))['result']
        d = out['structuredContent']
        self.assertNotIn('aliases', d)
        self.assertEqual(json.loads(out['content'][0]['text']), d)
        self.assertEqual(d['inputSchema']['properties']['count']['maximum'], 3)

    def test_good_dispatch(self):
        for name, payload in (('inspect_dim',dict(count=1)),('nearby',dict(x=0)),('vector',dict(coords=[1,-.2]))):
            out=self.s.handle(proxy(name,**payload))['result']
            self.assertFalse(out['isError'])
            self.assertEqual(self.calls[-1],(SCRIPTS.resolve(),name,payload))

    def test_no_reentry_or_hidden(self):
        for n in ['search_tools','call_tool','describe_tool','repair_one','unknown']:
            self.assertTrue(self.s.handle(proxy(n))['result']['isError'])
            m = rpc('tools/call', name='describe_tool',arguments={'name':n})
            self.assertTrue(self.s.handle(m)['result']['isError'])
        self.assertFalse(self.calls)

    def test_eager_mode(self):
        m = rpc('tools/call',name='inspect_dim',arguments={'count':1})
        self.assertEqual(self.s.handle(m)['error']['code'],-32602)
        s = Server(SCRIPTS,demo(),self.dispatch,eager=True)
        start(s)
        self.assertFalse(s.handle(m)['result']['isError'])
        self.assertIn('error',s.handle(proxy('lookup',key='A')))
        self.assertTrue(s.handle(rpc('tools/call',name='inspect_dim',arguments={'count':False}))['result']['isError'])

    def test_repair_optin(self):
        s = Server(SCRIPTS,demo(),self.dispatch,allow_repair=True)
        start(s)
        self.assertFalse(s.handle(proxy('repair_one',confirm=True))['result']['isError'])
        self.assertEqual(self.calls[-1][1],'repair_one')

    def test_bad_arguments_never_dispatched(self):
        cases = [proxy('inspect_dim',count=v) for v in (None,0,False,'1',1.5,4,True)]
        cases += [proxy('inspect_dim'),proxy('inspect_dim',count=2,other=True),
                  proxy('instances',kind='no'),proxy('vector',coords=[1]),proxy('vector',coords=[1,True]),
                  proxy('nearby',x=float('inf')),proxy('nearby',x=float('nan'))]
        cases += [proxy('lookup',key=v) for v in ['', 'a'*65, 'c:\\tmp\\file', '/tmp/p', 'a/../b','xyz\nx','https://example.test/']]
        for test in cases:
            with self.subTest(test=test):
                self.assertTrue(self.s.handle(test)['result']['isError'])
        self.assertFalse(self.calls)

    def test_no_backend_path_disclosure(self):
        def fail(*a):
            raise ValueError('sensitive document path')
        self.s.dispatch = fail
        out = self.s.handle(proxy('lookup',key='A'))['result']
        self.assertTrue(out['isError'])
        self.assertNotIn('sensitive', encode(out))

    def test_business_hold_preserved(self):
        answer = dict(status='HOLD', approved=False, flags=['SIZE'])
        self.s.dispatch = lambda *a: answer
        out = self.s.handle(proxy('lookup', key='A'))['result']
        self.assertFalse(out['isError'])
        self.assertEqual(out['structuredContent'], answer)

    def test_object_array_restrictions(self):
        coords = dict(type='object', properties={'x':{'type':'number'},'y':{'type':'number'}}, required=['x','y'])
        tools = [op('merge', points=dict(type='array',items=coords,minItems=2,uniqueItems=True))]
        s = Server(SCRIPTS,tools,self.dispatch)
        start(s)
        for p in [{'y':2,'x':1.0},{'x':1,'y':False},{'x':1,'y':2,'z':1}]:
            out = s.handle(proxy('merge', points=[{'x':1,'y':2},p]))['result']
            self.assertTrue(out['isError'])
        self.assertFalse(self.calls)

    def test_image_channel(self):
        b = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIW2P4//8/AwAI/AL+XhWYVQAAAABJRU5ErkJggg=='
        self.s.dispatch = lambda *a: dict(title='局部',_image=dict(mimeType='image/png',data=b))
        out = self.s.handle(proxy('nearby',x=4))['result']
        self.assertEqual(out['content'][1]['data'],b)
        self.assertNotIn(b,encode(out['structuredContent']))
        self.assertEqual(out['structuredContent'],{'title':'局部'})

    def test_bad_image(self):
        self.s.dispatch = lambda *a: dict(_image=dict(mimeType='image/png',data='xyz'))
        self.assertTrue(self.s.handle(proxy('nearby',x=4))['result']['isError'])

    def test_protocol_recovery(self):
        for wrong in [b'{"id":0,"id":1}',b'{',b'\xff',b'{"p":NaN}',b'{"p":1e5000}',b'{"p":"\\ud800"}']:
            self.assertEqual(self.s.line(wrong)['error']['code'],-32700)
        self.assertEqual(self.s.line(b'[]')['error']['code'],-32600)
        self.assertEqual(self.s.handle(rpc('resources/list'))['error']['code'],-32601)
        self.assertIsNone(self.s.handle(dict(jsonrpc='2.0',method='notifications/cancelled',params={})))
        self.assertEqual(self.s.handle(rpc('ping'))['result'],{})

    def test_bounded_lines(self):
        buf = io.BytesIO(b'X'*(MAX_REQUEST_BYTES+80)+b'\n'+encode(rpc('ping')).encode()+b'\n')
        out=io.BytesIO()
        serve(self.s,buf,out)
        self.assertEqual(len(out.getvalue().splitlines()),2)
        self.assertEqual(json.loads(out.getvalue().splitlines()[1])['result'],{})


class Pipe(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project=Path(tmp.name)
        for f in ['mcp180.py','discover180.py']:
            shutil.copyfile(SCRIPTS/f,self.project/f)
        (self.project/'engine180.py').write_text(
            "import os\nprint('diagnostic during import', os.getenv('CAD180_BLIND'))\n"
            "def catalog():return "+repr(demo()+[dict(op('privileged'), hiddenForBlind=True)])+"\n"
            "def dispatch(path,op,args):\n print('backend diagnostic')\n return {'op':op,'echo':args}\n",
            encoding='utf8')
        self.args=['-B',str(self.project/'mcp180.py'),'--workspace',str(self.project)]

    def test_blind_cli(self):
        jobs=[rpc('initialize',protocolVersion=VERSIONS[0]),dict(jsonrpc='2.0',method='notifications/initialized'),
              proxy('privileged'),proxy('repair_one',confirm=True),proxy('lookup',key='A')]
        for flags,env in [(['--blind'],{}),([],{'CAD180_BLIND':'1'})]:
            r=subprocess.run([sys.executable,*self.args,*flags],input=('\n'.join(map(encode,jobs))+'\n').encode(),
                             capture_output=True,env={**os.environ,**env},check=True,timeout=20)
            self.assertIn(b'diagnostic during import 1',r.stderr)
            self.assertEqual([json.loads(t)['result']['isError'] for t in r.stdout.splitlines()[1:]],
                             [True, True, False])
            r=subprocess.run([sys.executable,*self.args,*flags,'--allow-repair'],input=b'',
                             capture_output=True,env={**os.environ,**env},timeout=20)
            self.assertEqual(r.returncode,2)
            self.assertNotIn(b'diagnostic during import',r.stderr)

    def test_drafting_mode_isolation(self):
        cards=[op('drawing_plan'),op('draw_review',readonly=False)]
        (self.project/'drafting180.py').write_text(
            "print('drawing tools')\n"
            "def catalog():return "+repr(cards)+"\n"
            "def dispatch(path,op,args):return {'mode':'drawing','operation':op}\n",encoding='utf8')
        init=[rpc('initialize',protocolVersion=VERSIONS[0]),dict(jsonrpc='2.0',method='notifications/initialized')]
        for flags in [[],['--allow-draw']]:
            jobs=init+[proxy('drawing_plan'),proxy('draw_review'),proxy('lookup',key='A'),proxy('repair_one',confirm=True)]
            r=subprocess.run([sys.executable,*self.args,'--drafting',*flags],capture_output=True,timeout=20,
                             input=('\n'.join(map(encode,jobs))+'\n').encode(),check=True)
            self.assertNotIn(b'diagnostic during import',r.stderr)
            replies=[json.loads(line)['result'] for line in r.stdout.splitlines()[1:]]
            self.assertEqual([x['isError'] for x in replies],[False, not flags, True, True])
            self.assertEqual(replies[0]['structuredContent']['mode'],'drawing')
        for flags in [['--allow-draw'],['--drafting','--allow-repair'],['--drafting','--blind'],
                      ['--drafting','--allow-draw','--allow-repair'],['--drafting','--allow-draw','--blind'],
                      ['--allow-draw','--allow-repair'],['--allow-draw','--blind'],['--allow-r']]:
            with self.subTest(flags=flags):
                r=subprocess.run([sys.executable,*self.args,*flags],input=b'',capture_output=True,timeout=20)
                self.assertEqual(r.returncode,2)
                self.assertNotIn(b'diagnostic during import',r.stderr)
                self.assertNotIn(b'drawing tools',r.stderr)

    def test_only_json_on_stdout(self):
        jobs=[rpc('initialize',protocolVersion=VERSIONS[0]),dict(jsonrpc='2.0',method='notifications/initialized'),
              rpc('tools/list'),proxy('lookup',key='叶轮')]
        r=subprocess.run([sys.executable,*self.args],input=('\n'.join(map(encode,jobs))+'\n').encode(),
                         capture_output=True,check=True,timeout=20)
        self.assertEqual(len(r.stdout.splitlines()),3)
        self.assertIn(b'backend diagnostic',r.stderr)
        self.assertEqual(json.loads(r.stdout.splitlines()[-1])['result']['structuredContent']['echo']['key'],'叶轮')

    @unittest.skipUnless(importlib.util.find_spec('mcp'), 'Optional official MCP Python client')
    def test_official_client(self):
        import mcp
        from mcp.client.stdio import stdio_client
        async def check():
            params=mcp.StdioServerParameters(command=sys.executable,args=self.args)
            async with stdio_client(params) as (rx,tx):
                async with mcp.ClientSession(rx,tx) as s:
                    await s.initialize()
                    await s.send_ping()
                    tools=await s.list_tools()
                    self.assertEqual(len(tools.tools),3)
                    hit=await ask(s, 'search_tools', {'query':'局部截图','limit':1})
                    self.assertEqual(hit.structuredContent['matches'][0]['name'],'nearby')
                    val=await ask(s, 'call_tool', {'name':'nearby','arguments':{'x':4}})
                    self.assertEqual(val.structuredContent,dict(op='nearby',echo={'x':4}))
                    err=await ask(s, 'call_tool', {'name':'nearby','arguments':{'x':False}})
                    self.assertTrue(err.isError)
        asyncio.run(asyncio.wait_for(check(),timeout=25))


@unittest.skipUnless(os.getenv('MCP180_LIVE') and importlib.util.find_spec('mcp'),
                     'Optional read-only SDK test on a prepared A3 review workspace with >50 entities')
class Live(unittest.TestCase):
    def test_workspace(self):
        import base64
        import mcp
        from mcp.client.stdio import stdio_client
        from PIL import Image
        import checkpoint180 as cp
        ws = Path(os.environ['MCP180_LIVE']).resolve(strict=True)
        folder = cp.current(ws)
        expected = json.loads((folder/'drawing.json').read_text('utf-8-sig'))['L3']
        native = json.loads((folder/'measured.json').read_text('utf-8-sig'))
        self.assertEqual(set(expected), {x['id'] for x in native if x['kind']=='CENSUS'})
        self.assertGreater(len(expected), 50)
        sentinel = list(expected)[-1]

        async def run(*flags):
            args = ['-B', str(SCRIPTS/'mcp180.py'), '--workspace', str(ws), *flags]
            env = {k:os.environ[k] for k in ('PYTHONPATH','PYTHONUTF8','PATH') if k in os.environ}
            params = mcp.StdioServerParameters(command=sys.executable, args=args, env=env)
            async with stdio_client(params) as (rx,tx):
                async with mcp.ClientSession(rx,tx) as s:
                    await s.initialize()
                    await s.send_ping()
                    names = {c.name for c in (await s.list_tools()).tools}
                    if '--eager' in flags:
                        self.assertIn('entity_page', names)
                        self.assertNotIn('call_tool', names)
                        self.assertNotIn('repair_apply', names)
                        self.assertNotIn('program_findings', names)
                        final = await ask(s, 'entity_page', {'cursor':len(expected)-1})
                        self.assertEqual(final.structuredContent['items'][0]['handle'], sentinel)
                        return
                    self.assertEqual(names, {'search_tools','describe_tool','call_tool'})
                    desc = await ask(s, 'describe_tool', {'name':'program_findings'})
                    self.assertEqual(desc.isError,'--blind' in flags)
                    for query,first in [('漏线','review_scope'),('尺寸','dim_observe'),
                                        ('标题栏','text_search'),('剖视图','cut_schedule'),
                                        ('启动配置','plan_contract'),('局部截图','view_crop')]:
                        found = await ask(s, 'search_tools', {'query':query,'limit':1})
                        self.assertEqual(found.structuredContent['matches'][0]['name'],first)

                    async def call(name, **kwargs):
                        result = await ask(s, 'call_tool', {'name':name,'arguments':kwargs})
                        self.assertFalse(result.isError,(name,kwargs,result.structuredContent))
                        return result.structuredContent

                    async def pages(layer=None):
                        found = []
                        wanted = [k for k,v in expected.items() if not layer or v['layer']==layer]
                        while True:
                            args = {'layer':layer} if layer else {}
                            page = await call('entity_page',cursor=len(found),limit=50,**args)
                            self.assertEqual(page['total'],len(wanted))
                            self.assertEqual(page['returned'],len(page['items']))
                            found.extend(x['handle'] for x in page['items'])
                            self.assertEqual(page['truncated'],len(found)<len(wanted))
                            if not page['truncated']:
                                self.assertIsNone(page['next'])
                                break
                            self.assertGreater(page['returned'],0)
                            self.assertEqual(page['next'],len(found))
                        self.assertEqual(found,wanted)

                    overview = await call('drawing_overview')
                    self.assertEqual(overview['counts']['native'], len(expected))
                    matrix = await call('review_matrix')
                    self.assertEqual(len(matrix['rows']),12)
                    self.assertEqual(matrix['batch'],overview['revision'])
                    await pages()
                    await pages(expected[sentinel]['layer'])
                    self.assertEqual((await call('entity_detail',handle=sentinel))['native']['id'],sentinel)
                    self.assertEqual((await call('entity_page',cursor=len(expected)))['items'],[])
                    invalid = await ask(s, 'call_tool', {'name':'entity_page','arguments':{'cursor':len(expected)+1}})
                    self.assertTrue(invalid.isError)
                    if '--blind' in flags:
                        return
                    for name in ('layer_stats','plan_contract','plan_views','model_summary','dim_observe',
                                 'text_search','cut_schedule','history_status','program_findings'):
                        self.assertTrue(await call(name))
                    node = (await call('feature_groups'))['items'][0]['sample'][0]
                    self.assertEqual((await call('topology_get',node=node))['id'],node)
                    self.assertEqual((await call('review_scope',scope='FRONT'))['scope'],'FRONT')
                    for name,args in [('view_crop',{'view':'SECTION'}),
                                      ('window_crop',dict(x=20,y=4,width=396,height=31))]:
                        result = await ask(s, 'call_tool', {'name':name,'arguments':args})
                        self.assertFalse(result.isError)
                        self.assertEqual(len(result.content),2)
                        self.assertNotIn('_image',result.structuredContent)
                        img = result.content[1]
                        self.assertEqual(img['mimeType'],'image/png')
                        with Image.open(io.BytesIO(base64.b64decode(img['data'],validate=True))) as im:
                            im.load()
                            self.assertEqual(im.format,'PNG')
                            lo,hi = im.convert('L').getextrema()
                            self.assertLess(lo,hi)
        for flags in [(),('--blind',),('--blind','--eager')]:
            with self.subTest(flags=flags):
                asyncio.run(asyncio.wait_for(run(*flags),timeout=90))
        self.assertEqual(cp.current(ws),folder)


@unittest.skipUnless(os.getenv('MCP180_DRAFT') and importlib.util.find_spec('mcp'),
                     'Optional read-only SDK test on the prepared CN and old drafting folders')
class LiveDraft(unittest.TestCase):
    def test_readback(self):
        import base64
        import mcp
        from mcp.client.stdio import stdio_client
        from PIL import Image

        async def check(folder):
            args = ['-B', str(SCRIPTS/'mcp180.py'), '--workspace',str(folder),'--drafting']
            env = {k:os.environ[k] for k in ('PYTHONPATH','PYTHONUTF8','PATH') if k in os.environ}
            params = mcp.StdioServerParameters(command=sys.executable,args=args,env=env)
            async with stdio_client(params) as (rx,tx):
                async with mcp.ClientSession(rx,tx) as session:
                    await session.initialize()
                    async def call(name, **args):
                        out = await ask(session, 'call_tool', {'name':name,'arguments':args})
                        self.assertFalse(out.isError,(name,args,out.structuredContent))
                        return out.structuredContent
                    hits = await ask(session, 'search_tools', {'query':'*','limit':32})
                    self.assertTrue(all(x['readOnly'] for x in hits.structuredContent['matches']))
                    if folder.name == 'old':
                        info = await call('draft_inventory')
                        self.assertEqual(info['summary']['mm_per_unit'],25.4)
                        self.assertTrue(info['delta']['bytes_changed'])
                        self.assertGreater(info['delta']['changed_groups'],0)
                        return
                    task = json.loads((folder/'task.json').read_text('utf-8-sig'))
                    startup = await call('plan_startup')
                    self.assertEqual(task['profile'],startup['profile'])
                    self.assertIn('region',await call('plan_style'))
                    self.assertEqual((await call('plan_chain'))['spans'],task['spans'])
                    self.assertEqual((await call('plan_parts'))['rows'],task['assembly']['bom'])
                    result = await call('draft_status')
                    self.assertFalse(result['approved'])
                    self.assertEqual(result['binding'],startup['binding'])
                    self.assertEqual(len(result['tokens']),4)
                    for role in ('part','assembly'):
                        sheet = await call('plan_sheet',role=role)
                        self.assertEqual(sheet['title']['FORMAT'],task[role]['paper'])
                        self.assertEqual(sheet['title']['NAME'],task[role]['name'])
                        progress = await call('draft_progress',role=role)
                        self.assertFalse(progress['final']['approved'])
                        self.assertEqual(progress['final']['delta']['sha256_before'],progress['draft']['sha256'])
                        images = set()
                        for region in ('sheet','upper-left','lower-left','upper-right','lower-right'):
                            out = await ask(session, 'call_tool', {'name':'draft_print',
                                                       'arguments':{'role':role,'region':region}})
                            self.assertFalse(out.isError)
                            data = base64.b64decode(out.content[1]['data'],validate=True)
                            with Image.open(io.BytesIO(data)) as im:
                                im.load()
                                self.assertEqual(im.format,'PNG')
                                lo,hi = im.convert('L').getextrema()
                                self.assertLess(lo,hi)
                            images.add(data)
                        self.assertEqual(len(images),5)
        for name in ('CN','old'):
            with self.subTest(name=name):
                path = Path(os.environ['MCP180_DRAFT'])/name
                asyncio.run(asyncio.wait_for(check(path),timeout=90))
