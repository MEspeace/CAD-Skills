"""Copy only portable skills to the selected host. Existing skills are never overwritten."""
import argparse,shutil,sys
from pathlib import Path
if __name__=='__main__' and not sys.stdout.isatty():
    sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parents[1]
PACKS={'plan':'cad-plan-2d','draw':'cad-draw-2d'}
def install(host,folder,mode):
    parent=folder/('.agents' if host=='codex' else '.claude')/'skills'
    names=list(PACKS.values()) if mode=='both' else [PACKS[mode]]
    for name in names:
        dest=parent/name
        if dest.exists() or dest.is_symlink():raise FileExistsError('Already installed / 已存在 '+str(dest))
        if not (ROOT/name/'SKILL.md').is_file():raise FileNotFoundError(name)
    for name in names:
        source=ROOT/name;dest=parent/name
        for sub in ['assets','native','references','scripts']:
            if not (source/sub).exists():continue
            if any(f.is_symlink() for f in (source/sub).rglob('*')):raise ValueError('unexpected symlink')
        dest.mkdir(parents=True,exist_ok=False)
        for f in source.rglob('*'):
            rel=f.relative_to(source)
            if not f.is_file() or f.is_symlink() or set(rel.parts)&{'build','__pycache__'}:continue
            if len(rel.parts)==1:
                if rel.name not in ('SKILL.md','LICENSE.txt'):continue
            elif rel.parts[0] not in ('assets','native','references','scripts') or f.suffix not in ('.md','.py','.ps1','.cs','.json'):continue
            (dest/rel).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,dest/rel)
        print('Installed / 已安装',dest)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('host',choices=['codex','claude'])
    scope=cli.add_mutually_exclusive_group(required=True)
    scope.add_argument('--project',type=Path)
    scope.add_argument('--user',action='store_true')
    cli.add_argument('--skill',choices=['plan','draw','both'],default='both')
    a=cli.parse_args()
    try:install(a.host,Path.home() if a.user else a.project.resolve(strict=True),a.skill)
    except (OSError,ValueError) as error:sys.exit(str(error))
