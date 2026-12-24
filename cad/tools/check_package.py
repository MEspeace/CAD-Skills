"""Check both entry points, shared data, links and files intended for distribution."""
from pathlib import Path
import json, re, sys, subprocess
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'cad-plan-2d';D=ROOT/'cad-draw-2d'
EXCLUDE={'build','dist','__pycache__','.git','.venv','.idea','.vscode','.claude','.codex','.agents','artifacts'}
def check():
    errors=[]
    for root in (P,D,ROOT/'cad-automation',ROOT/'cad-designer'):
        if not (root/'review.py').is_file():errors.append('missing engine entry '+root.name)
    for root in (P,D):
        content=(root/'SKILL.md').read_text('utf-8-sig')
        header=content.split('---',2)[1] if content.startswith('---\n') else ''
        if not re.search('^name: '+root.name+'$',header,re.M) or not re.search('^description: .+',header,re.M) or '1.8.3-preview' not in header:
            errors.append(str(root.name)+' frontmatter')
        if (root/'LICENSE.txt').read_text('utf-8-sig')!=(ROOT/'LICENSE').read_text('utf-8-sig'):
            errors.append('license '+root.name)
        if len(json.loads((root/'references/profiles.json').read_text('utf-8-sig')))!=14:errors.append('profiles')
    for rel in ['references/review181.md','references/mcp180.md','scripts/draftguard180.py','scripts/cn_mechanical.py','scripts/project.py','scripts/library.py','references/profiles.json','references/catalog.json','references/cn-catalog.json','references/guide.en.md','references/review182.md','references/review156.md','references/size157.md','references/oracle157.md','references/offset157.md','references/expression161.md','references/chain161.md','references/brief161.md','references/requirements161.md','references/bore162.md','references/ownership162.md','references/process162.md','references/inclined163.md','references/shape163.md','references/coverage163.md','references/triangle170.md','references/projection170.md','references/intent170.md','references/startup171.json','references/startup171.md','references/project171.json','references/pair171.json','scripts/startup171.py','scripts/chain171.py','scripts/bom171.py']:
        if (D/rel).read_bytes()!=(P/rel).read_bytes():errors.append('inconsistent '+rel)
    for f in ROOT.rglob('*'):
        rel=f.relative_to(ROOT)
        if not f.is_file() or set(rel.parts)&EXCLUDE:continue
        if f.is_symlink():errors.append('symlink '+str(rel))
        if f.suffix.lower() in ('.ifc','.ifczip','.stp','.dwg','.dxf','.dll','.step','.sldprt','.sldasm','.pdf','.zip','.env','.key','.log','.pfx'):
            errors.append('keep private or generated files outside the source tree '+str(rel))
        if f.suffix=='.json':json.loads(f.read_text('utf-8-sig'))
        if f.suffix=='.md':
            for path in re.findall(r'\]\(([^)#\n]+)\)',f.read_text('utf-8-sig')):
                if path.startswith('https://'):continue
                target=(f.parent/path).resolve()
                if not target.is_relative_to(ROOT) or not target.is_file():errors.append(f'{rel} -> {path}')
        if f.suffix=='.py':compile(f.read_text('utf-8-sig'),str(rel),'exec')
    if errors:sys.exit('\n'.join(errors))
    print('PASS / 通过 · two skills, 14 profiles, licenses, shared rules, syntax and local links')
if __name__=='__main__':check()
