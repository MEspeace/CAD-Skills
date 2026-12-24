"""Read-only catalogue of the project's legacy folders. Never follows junctions or moves CAD files."""
from pathlib import Path
import os,hashlib,json,re,datetime,stat
from requirements155 import ROOT
workspace=ROOT.parent
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def overview(folder):
    n=0;size=0;flagged=0
    for base,dirs,files in os.walk(folder,followlinks=False):
        path=Path(base)
        def linked(x):
            return x.is_symlink() or bool(getattr(x.lstat(),'st_file_attributes',0)&0x400)
        dirs[:]=[d for d in dirs if not linked(path/d) and d!='.git']
        for f in files:
            p=path/f
            try:
                if linked(p):continue
                size+=p.stat().st_size;n+=1
            except OSError:flagged+=1
    return dict(folder=folder.name,files=n,bytes=size,unreadable=flagged)
def installed():
    rows=[]
    for skill in ('cad-plan-2d','cad-draw-2d','solidworks-automation','sw-designer','cad-automation','cad-designer'):
        for client,base in [('Codex','.agents' if skill.startswith('cad-') and skill.endswith('-2d') else '.codex'),('Claude','.claude')]:
            p=Path.home()/base/'skills'/skill/'SKILL.md'
            if p.exists():
                text=p.read_text('utf-8-sig')
                f=re.search(r'(?m)^\s*version:\s*["\x27]?([A-Za-z0-9_.-]+)',text)
                rows.append(dict(client=client,skill=skill,entry_sha256=digest(p),version=f.group(1) if f else 'unmarked'))
    return rows
def catalogue():
    groups={}
    for p in sorted(workspace.iterdir()):
        if not p.is_dir() or not re.fullmatch(r'(?:CAD1\d{1,2}|CAD-CNM|CADPortable|SW(?:1\d\d|Five|Gear|GearSkills2?|GearV2|Native|Review14)|TokenCheck[23]?)',p.name):continue
        area='二维制图' if p.name.startswith('CAD') else '原生建模' if p.name.startswith('SW') else '图模校核'
        groups.setdefault(area,[]).append(overview(p))
    files=[]
    for f in sorted((workspace/'outputs').glob('*.zip')):
        if not f.name.lower().startswith(('cad','sw','tokencheck','mechanical-')):continue
        files.append(dict(name=f.name,size=f.stat().st_size,sha256=digest(f)))
    return dict(date=datetime.date.today().isoformat(),entries=installed(),groups=groups,archives=files)
if __name__=='__main__':
    data=catalogue()
    dst=ROOT/'local';dst.mkdir(exist_ok=True)
    (dst/'inventory.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    print(len(data['entries']),len(data['archives']),[(k,len(v),sum(i['files'] for i in v),round(sum(i['bytes'] for i in v)/2**30,3),sum(i['unreadable'] for i in v)) for k,v in data['groups'].items()])
