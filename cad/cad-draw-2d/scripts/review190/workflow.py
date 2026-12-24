"""Separate machine findings, AI evidence and an optional human checklist."""
from pathlib import Path
from .ledger import load,read,write,require
from .join import reconcile

def answer(folder,response):
    """Join a local host's observations against the complete, bound task set."""
    from .visual import packets
    info,groups=packets(folder)
    require(type(response)==dict and response.get('revision')==info['revision'],'STALE_AI_REPLY')
    tasks=[{k:t[k] for k in ('id','kind','token')} for g in groups for t in g]
    checked=reconcile(tasks,response.get('answers'))
    return dict(revision=info['revision'],approved=False,source='host',ai=checked,
                answers=response.get('answers'),program=info['status'],
                status='REVIEW' if checked['status']==info['status']=='REVIEW' else 'HOLD')

def checklist(folder,info,ai):
    lines=['# 人工复核清单 / Human review checklist','',
           'Revision  '+info['revision'],'','Scope  '+info['scope'],
           '',f"Program  {info['status']}  ·  AI  {ai}",'',
           '- [ ] 对照原始需求、单位和版次 / Compare the brief, units and revision.',
           '- [ ] 查看图形、尺寸和打印效果 / Inspect geometry, dimensions and printed output.']
    for key in ('flags','unknown'):
        if info[key]:
            lines+=['','## '+key.upper(),'']
            lines.extend('- [ ] '+x.replace('\n',' ').replace('\r',' ') for x in info[key])
    lines+=['','- [ ] 核对本版 AI 记录 / Check AI findings for this revision.',
            '','## 意见 / Notes','']
    with (folder/'human-review.md').open('x',encoding='utf8') as f:f.write('\n'.join(lines))

def finish(folder,info,*,human_review=False,claude=None):
    """Route review to the calling AI by default. A delegated run needs an explicit client."""
    folder=Path(folder)
    result=dict(info,human_review='REQUESTED' if human_review else 'NOT_REQUESTED')
    packet=read(folder/'visual.json')
    if packet['tasks']:
        result['ai']='PENDING'
        if claude is not None:
            from .visual import collect
            try:
                report=collect(folder,folder/'ai-session',Path(claude).resolve(strict=True))
                result.update(ai=report['ai']['status'],status=report['status'])
            except Exception as exc:
                result.update(ai='INCOMPLETE',status='HOLD',ai_error=type(exc).__name__)
                write(folder/'ai-failure.json',dict(revision=info['revision'],reason=type(exc).__name__,approved=False))
    if human_review:checklist(folder,info,result['ai'])
    return result
