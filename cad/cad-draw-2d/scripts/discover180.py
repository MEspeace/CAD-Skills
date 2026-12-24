"""Small, in-process CAD catalogue. The same restricted index serves discovery and invocation."""

from collections import Counter
from copy import deepcopy
import math
import re
import unicodedata


class BadInput(ValueError):
    """A public, bounded error intended to help a client correct a tool call."""


def require(ok, message):
    if not ok:
        raise BadInput(message)


def _fold(s):
    return unicodedata.normalize('NFKC', s).casefold().replace('_', ' ').replace('-', ' ').strip()


def _words(s):
    for term in re.findall('[a-z0-9]+|[\u3400-\u9fff]+', _fold(s)):
        if term.isascii():
            yield term
        else:
            yield from term
            yield from (term[i:i+2] for i in range(len(term)-1))


# CAD command names are search vocabulary only. They never go to an interpreter.
_VOCAB = (
    ('view', '视图', '投影'), ('section', '剖视', '剖面', '断面'),
    ('crop', 'region', '局部', 'zoom', '放大'), ('image', 'render', 'screenshot', '截图'),
    ('layer', '图层'), ('dimension', 'dim', '尺寸', '标注'), ('hidden', '隐线', '虚线'),
    ('entity', 'entities', '图元', '实体'), ('handle', '句柄'),
    ('model', 'step', '三维', '模型'), ('token', 'tokens', '令牌'),
    ('compare', 'diff', '差异', '对比'), ('check', 'review', 'audit', '审图', '检查', '校核'),
    ('repair', 'fix', '修正', '修复'), ('rollback', 'undo', '撤销', '回滚'),
    ('title', '标题栏', '图签'), ('parts', 'bom', '明细表'), ('assembly', '装配'),
    ('coverage', '漏项', '覆盖率'), ('duplicate', '重描', '重复线'), ('missing', '漏线', '缺线'),
    ('feature', '特征'), ('detail', '详图'), ('units', 'unit', '单位'),
    ('revision', '版次'), ('snapshot', '快照'), ('checkpoint', '检查点'),
)
# Domain synonyms supplement backend labels. Search never creates operations.
_TERMS = {
    'plan_startup': ('regions', 'profile', '地区', '标准', '启动', '字体清单', '字库', '冻结要求'),
    'plan_style': ('font', 'lineweight', 'linetype', '样式', '图层', '字号', '字高', '字形'),
    'plan_sheet': ('frame', 'title block', '图框', '标题栏', '图签', '比例', '图号', '图名', '零件名称'),
    'plan_chain': ('datum', 'dimension chain', '基准', '尺寸顺序', '参考尺寸', '尺寸布置'),
    'plan_parts': ('parts list', '零件清单', '序号', '编号', '材料表'),
    'draw_pair': ('generate drawings', '出图', '画图', '绘图', '输出图纸', '双图', '建模'),
    'draft_progress': ('progress', 'diff', '进度', '过程', '重开对比', '重开差异', '草稿对照'),
    'draft_print': ('png', 'pdf', '打印', '图纸预览', '截图', '放大', '看图', '角落'),
    'draft_status': ('handoff', '交付', '检查图纸', '核验', '验收', '状态', '出图检查'),
    'plan_contract': ('startup', 'preflight', 'requirements', 'constraints', '设计任务', '任务书',
                      '启动配置', '图纸要求', '图幅', '规划', '比例'),
    'plan_views': ('view layout', 'projection', '排版', '投影方式', '第一角', '第三角'),
    'draft_inventory': ('draft', '原图', '绘图观察', '草图', '出图前', '绘制前', '绘制中', '重开'),
    'layer_stats': ('图层统计', '图层清点', '统计图层'),
    'drawing_overview': ('drawing info', '图纸信息', '绘图单位', '版本号', '实体统计'),
    'review_matrix': ('全图校核', '全项审图', '漏项', '全部', '批量复核', 'engineering tokens'),
    'review_scope': ('missing lines', 'extra lines', 'duplicate', 'gap', '漏线', '缺线', '多画线',
                     '重合线', '重复线', '虚线', '隐线', '丢失', '缺边', '丢线', '断线', '线丢', '边丢',
                     '残差', '局部误差',
                     'evidence', 'supports', 'edge', 'edges', 'visible', 'residual'),
    'program_findings': ('findings', 'checker', 'flag', 'flags', '异常清单', '自动检查', '差错', '复核', '自动审图'),
    'view_crop': ('plot', 'pdf', '截图', '打印预览', '放大图', '查看视图'),
    'window_crop': ('窗口截图', '框选', '矩形', '局部放大', '区域截图', 'box', 'custom area'),
    'cut_schedule': ('hatch', 'section view', '剖视图', '剖切线', '剖面线', '剖切路径', '剖面图'),
    'model_summary': ('body', 'solid', 'part', 'assembly', '零件', '部件', '装配体', '实体数量'),
    'topology_get': ('face', '面编号', '模型面', '拓扑'),
    'feature_groups': ('faces', '曲面', '特征识别'),
    'entity_page': ('list entities', 'iterate', 'records', '列出', '图元清单', '实体分页', '下一页'),
    'entity_detail': ('entity info', 'single', '图元详情', '对象句柄'),
    'dim_observe': ('dimensions', 'dim', '尺寸', '标注', '标注覆盖', '尺寸文字', '英寸', '精度'),
    'text_search': ('title block', '标题栏', '图签', '版次', '图名', '技术要求', '注释', '备注'),
    'history_status': ('history', 'available', '检查点', '版次历史', '退回', '能否恢复'),
    'repair_preview': ('改图', '修复建议', '预览修复', '修复方案', '待确认', '修正方案', 'edits', 'proposal'),
    'repair_apply': ('apply fix', '自动修复', '执行修复'),
    'repair_rollback': ('undo', '撤销修复', '回滚', '恢复上一版'),
}
_NAME = re.compile(r'[A-Za-z0-9._-]{1,128}')
_HINTS = {'title', 'readOnlyHint', 'destructiveHint', 'idempotentHint', 'openWorldHint'}
_BLOCKED = {'path', 'file', 'folder', 'filename', 'filepath', 'directory', 'workspace',
            'script', 'shell', 'command', 'cmd', 'lisp', 'url', 'code', 'eval', 'exec'}
_TYPES = {'string': str, 'boolean': bool, 'integer': int, 'number': (int, float),
          'object': dict, 'array': list, 'null': type(None)}
_FIELDS = {'type', '$schema', 'title', 'description', 'default', 'examples', 'properties', 'required',
           'additionalProperties', 'minProperties', 'maxProperties', 'items', 'minItems', 'maxItems',
           'uniqueItems', 'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum', 'enum', 'const',
           'pattern', 'minLength', 'maxLength'}


def _check_schema(schema):
    """The engine publishes a bounded JSON Schema subset. Never silently ignore new constraints."""
    require(type(schema) is dict and set(schema) <= _FIELDS, 'Unsupported tool schema')
    kind = schema.get('type')
    require(kind in _TYPES, 'Missing or unsupported tool argument type')
    if kind == 'object':
        props = schema.get('properties', {})
        require(type(props) is dict and not schema.get('additionalProperties', False),
                'Tool inputs must use a closed object schema')
        schema['additionalProperties'] = False
        require(set(schema.get('required', ())) <= props.keys(), 'Required property not declared')
        for name, sub in props.items():
            require(not _BLOCKED.intersection(_words(name)), 'Path or command input forbidden')
            _check_schema(sub)
    if kind == 'array':
        _check_schema(schema.get('items'))
    if 'pattern' in schema:
        re.compile(schema['pattern'])


def _value_key(value):
    """Schema equality ignores object order. Booleans and numbers remain distinct."""
    if type(value) is dict:
        return (dict, tuple((k, _value_key(v)) for k, v in sorted(value.items())))
    if type(value) is list:
        return (list, tuple(map(_value_key, value)))
    return ('number' if type(value) in (int, float) else type(value), value)


def validate(value, schema, at='arguments'):
    """No implicit type coercion. Validate a dynamic call a second time against its target."""
    kind = schema['type']
    types = _TYPES[kind]
    require(type(value) in (types if kind == 'number' else (types,)), f'{at}: expected {kind}')
    if 'enum' in schema:
        require(any(_value_key(value) == _value_key(v) for v in schema['enum']), f'{at}: outside enum')
    if 'const' in schema:
        require(_value_key(value) == _value_key(schema['const']), f'{at}: wrong constant')
    if kind == 'object':
        props = schema.get('properties', {})
        require(not (set(schema.get('required', [])) - value.keys()), f'{at}: missing required field')
        require(schema.get('minProperties', 0) <= len(value) <= schema.get('maxProperties', 128),
                f'{at}: property count')
        for key, item in value.items():
            if key in props:
                validate(item, props[key], at+'.'+key)
            else:
                require(schema.get('additionalProperties') is True, f'{at}: unexpected field')
    elif kind == 'array':
        require(schema.get('minItems', 0) <= len(value) <= min(10000, schema.get('maxItems', 10000)),
                f'{at}: array size')
        for i, item in enumerate(value):
            validate(item, schema['items'], f'{at}[{i}]')
        if schema.get('uniqueItems'):
            seen = set()
            for item in value:
                key = _value_key(item)
                require(key not in seen, f'{at}: duplicate entry')
                seen.add(key)
    elif kind == 'string':
        require(schema.get('minLength', 0) <= len(value) <= min(4096, schema.get('maxLength', 4096)),
                f'{at}: text length')
        require(not any(ord(c) < 32 or 0xd800 <= ord(c) <= 0xdfff for c in value),
                f'{at}: invalid character')
        if 'pattern' in schema:
            require(re.search(schema['pattern'], value) is not None, f'{at}: invalid format')
    elif kind in ('integer', 'number'):
        require(type(value) is int or math.isfinite(value), f'{at}: non-finite number')
        require(schema.get('minimum', -math.inf) <= value <= schema.get('maximum', math.inf)
                and schema.get('exclusiveMinimum', -math.inf) < value < schema.get('exclusiveMaximum', math.inf),
                f'{at}: number out of range')


def _card(name, description, params, required, readonly=True):
    return {'name': name, 'description': description,
            'inputSchema': {'type': 'object', 'properties': params, 'required': required,
                            'additionalProperties': False},
            'annotations': {'readOnlyHint': readonly, 'destructiveHint': not readonly,
                            'openWorldHint': False}}


def _front(readonly):
    name = {'type': 'string', 'minLength': 1, 'maxLength': 128}
    return [
        _card('search_tools', 'Find CAD operations by English, Chinese or alias. Query * for catalogue summary.',
              {'query': {'type': 'string', 'minLength': 1, 'maxLength': 240},
               'limit': {'type': 'integer', 'minimum': 1, 'maximum': 32, 'default': 5}}, ['query']),
        _card('describe_tool', 'Get a CAD operation schema and risk hints before calling.',
              {'name': name}, ['name']),
        _card('call_tool', 'Invoke a discovered CAD operation using its exact name and typed arguments.',
              {'name': name, 'arguments': {'type': 'object', 'additionalProperties': True}},
              ['name', 'arguments'], readonly),
    ]


class Catalogue:
    def __init__(self, tools, *, allow_repair=False, eager=False, blind=False):
        require(not (blind and allow_repair), 'Blind review is read only')
        self.eager = eager
        self.tools = {}
        self.index = {}
        self.df = Counter()
        front = _front(not allow_repair)
        self.front = {t['name']: t for t in front}
        seen = set(self.front)
        for record in tools:
            tool = deepcopy(record)
            name = tool['name']
            require(_NAME.fullmatch(name) and name not in seen, 'Invalid or duplicate tool name')
            seen.add(name)
            hidden = tool.pop('hiddenForBlind', False)
            require(type(hidden) is bool, 'Invalid blind review policy')
            if blind and hidden:
                continue
            hints = tool.setdefault('annotations', {})
            require(type(hints) is dict and set(hints) <= _HINTS and
                    all(type(v) is bool for k, v in hints.items() if k != 'title'), 'Invalid tool hints')
            require(not hints.get('openWorldHint', False), 'External targets are unsupported')
            readonly = hints.get('readOnlyHint') is True and not hints.get('destructiveHint', False)
            if not readonly and not allow_repair:
                continue
            hints.update(readOnlyHint=readonly, destructiveHint=not readonly, openWorldHint=False)
            schema = tool['inputSchema']
            require(schema.get('type') == 'object', 'Input must be an object')
            _check_schema(schema)
            aliases = tool.pop('aliases', [])
            require(type(aliases) in (tuple, list) and all(type(a) is str for a in aliases), 'Bad aliases')
            terms = {_fold(a) for a in aliases if a.strip()}
            terms.update(_TERMS.get(name, ()))
            details = ' '.join(k+' '+v.get('description', '') for k, v in schema.get('properties', {}).items())
            body = ' '.join((name, tool.get('description', ''), details, *sorted(terms)))
            words = Counter(_words(body))
            self.index[name] = (terms, words, set(_words(name)))
            self.df.update(words.keys())
            self.tools[name] = tool

    def public(self):
        return list((self.tools if self.eager else self.front).values())

    def search(self, query, limit=5):
        q = _fold(query)
        require(q, 'query: nonempty terms required')
        terms = set(_words(q))
        extra = set()
        for group in _VOCAB:
            if any(t in terms or (not t.isascii() and t in q) for t in group):
                extra.update(_words(' '.join(group)))
        def score(name):
            aliases, bag, name_terms = self.index[name]
            if q == _fold(name):
                return 1000.
            if q in aliases:
                return 500.
            text = sum(8. if alias in q else 0. for alias in aliases if len(alias) >= 2)
            for word in sorted(terms | extra):
                if word not in bag:
                    continue
                weight = math.log1p(len(self.tools)/self.df[word])
                if len(word) == 1 and not word.isascii():
                    weight *= .2
                if word not in terms:
                    weight *= .43
                text += weight * (1 + min(bag[word], 3)/4 + 1.5*(word in name_terms))
            return text
        hits = [(1. if q == '*' else score(name), name) for name in self.index]
        matches = [self.tools[n] for value, n in sorted(hits, key=lambda p: (-p[0], p[1])) if value > 0]
        summaries = [{'name': t['name'], 'description': t.get('description', '')[:130],
                      'readOnly': t['annotations']['readOnlyHint'],
                      'required': t['inputSchema'].get('required', [])} for t in matches[:limit]]
        return {'matches': summaries, 'total': len(matches), 'returned': len(summaries),
                'truncated': len(matches) > limit}
