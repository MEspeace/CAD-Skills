"""Managed skill entries. Atomic same-volume renames with a recoverable journal."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid
from contextlib import contextmanager

CLIENTS={'codex':'.agents','claude':'.claude','legacy':'.codex'}
SKILLS={'cad-plan-2d':'cad','cad-draw-2d':'cad','cad-designer':'cad','cad-automation':'cad',
        'sw-designer':'sw','solidworks-automation':'sw'}
EMPTY={'head':None,'hosts':{}}

class ExistingSkill(ValueError):
    pass

def require(ok,msg):
    if not ok:raise ValueError(msg)

def read(file):
    return json.loads(file.read_text('utf8'))

def ident(value):
    require(isinstance(value,str) and re.fullmatch('[0-9a-f]{16}',value),'Malformed install ID')
    return value

def linked(path):
    try:
        info=path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info,'st_file_attributes',0)&0x400)

def guard(path,root):
    require(path.is_relative_to(root),'Path outside install scope')
    cur=root
    for name in path.relative_to(root).parts:
        require(name not in ('.','..'),'Invalid path')
        cur=cur/name
        require(not linked(cur),f'Symlink or junction in managed path: {cur}')
    return path

def atomic(path,obj):
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('x',encoding='utf8',newline='\n') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2);f.write('\n')
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def content_hash(entries):
    digest=hashlib.sha256()
    for name,content in sorted(entries):
        digest.update(name.encode('utf8')+b'\0'+hashlib.sha256(content).digest())
    return digest.hexdigest()

def fingerprint(path):
    if linked(path):raise ValueError('Linked skill entry: '+str(path))
    if not path.exists():return None
    require(path.is_dir(),f'Expected skill directory: {path}')
    def failed(err):raise err
    def items():
        for root,dirs,files in os.walk(path,onerror=failed):
            parent=Path(root)
            for part in dirs+files:
                f=parent/part
                require(not linked(f),'Linked item in existing skill: '+str(f))
                if part in files:
                    yield f.relative_to(path).as_posix(),f.read_bytes()
    return content_hash(items())

def wrapper(version,name):
    suite=version/'suite';source=suite/SKILLS[name]/name/'SKILL.md'
    full=source.read_text('utf-8-sig')
    front=full.split('---',2)
    require(len(front)==3 and not front[0].strip() and f'name: {name}\n' in front[1],str(source))
    cfg=read(version/'config.json')
    guide=source.as_posix()
    path=suite.as_posix()
    def ps_quote(text):return "'"+text.replace("'","''")+"'"

    python=Path(cfg['python']).as_posix()
    text=f"""---{front[1]}---

# {name} · CAD Skills {cfg['version']}

先读完整技能 [{name}](<{guide}>)。文中的相对路径以原技能目录为准。先核对输入和单位，普通出图默认执行程序校核与 AI 复审，人工清单按需开启。保留原件。外传文件和写入修复副本须分别授权。

Read the full skill at `{guide}` before working. Resolve relative files from that skill directory. Run program checks and AI review by default. Human checklists are optional. Keep originals intact and authorize external transfers and edits separately.

Suite: {path}

```powershell
& {ps_quote(python)} -B {ps_quote(path+"/setup183/launch.py")} status
& {ps_quote(python)} -B {ps_quote(path+"/setup183/launch.py")} review --help
```

Commands: plan, draw, preview, review, mcp, studio, tree, refine, sample, manual, python. Use a fresh output path in the user's job directory.
"""
    entry="""from pathlib import Path
import subprocess,sys
if __name__=='__main__':
    raise SystemExit(subprocess.call([%r,'-B',%r,'review',*sys.argv[1:]]))
"""%(str(cfg['python']),str(suite/'setup183/launch.py'))
    files={'SKILL.md':text.encode(),'review.py':entry.encode(),'.gitignore':b'*\n'}
    if os.name=='nt':
        home=version.parents[2]
        py=Path(cfg['python']).relative_to(home)
        launcher=(suite/'setup183/launch.py').relative_to(home)
        # Directory names are fixed or random hex, independent of the user profile.
        prefix=r'%~dp0..\..\..'
        cmd=f'@echo off\r\n"{prefix}\\{py}" -I -B -X utf8 "{prefix}\\{launcher}" %*\r\nexit /b %errorlevel%\r\n'
        files['run.cmd']=cmd.encode('ascii')
    return files

@contextmanager
def locked(data):
    # Process locks expire automatically after interruption.
    file=guard(data/'install.lock',data)
    with file.open('a+b') as h:
        if h.tell()==0:h.write(b'0');h.flush()
        h.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(h,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as err:
            raise RuntimeError('Another installer is active.') from err
        yield

class Registry:
    def __init__(self,base,project=False):
        self.base=base.resolve()
        self.data=guard(self.base/'.cad-skills',self.base)
        self.data.mkdir(parents=True,exist_ok=True)
        self.project=project
        self.statefile=guard(self.data/'active.json',self.base)
        self.journal=guard(self.data/'pending.json',self.base)
        for name in ('versions','transactions','environments'):
            guard(self.data/name,self.base).mkdir(exist_ok=True)
        ignore=guard(self.data/'.gitignore',self.base)
        if not ignore.exists():ignore.write_text('*\n','ascii')

    def state(self):
        return read(self.statefile) if self.statefile.exists() else {'head':None,'hosts':{}}

    def version(self,key):
        return guard(self.data/'versions'/ident(key),self.base)

    def slot(self,host,name):
        require(host in CLIENTS and name in SKILLS,'Unknown registration')
        return guard(self.base/CLIENTS[host]/'skills'/name,self.base)

    def expected(self,host,name):
        # Compare to the bytes from the installing transaction, not to the
        # current release's template. A template change is a normal upgrade.
        state=self.state()
        visited=set()
        while state['head']:
            tid=ident(state['head'])
            require(tid not in visited,'Cycle in installation history')
            visited.add(tid)
            tx=read(guard(self.transaction(tid)/'transaction.json',self.base))
            for entry in tx['changes']:
                if (entry['host'],entry['name'])==(host,name):
                    return entry['new']
            state=tx['previous']
        return None

    def plan(self,hosts,migrate):
        current=self.state()['hosts']
        entries=[]
        for host in hosts:
            for name in SKILLS:
                slot=self.slot(host,name)
                old=fingerprint(slot)
                owner=current.get(host)
                known=owner and old==self.expected(host,name)
                if old and not known and not migrate:
                    raise ExistingSkill(f'Existing or edited skill / 已有同名技能: {slot}\n'
                                     'Review the location. Use -Migrate to back it up before replacement.')
                entries.append(dict(host=host,name=name,old=old))
                if host=='codex' and not self.project:
                    legacy=self.slot('legacy',name)
                    if legacy.exists():
                        if not migrate:raise ExistingSkill(f'Legacy skill / 已有旧版: {legacy}. Use -Migrate for a backup.')
                        entries.append(dict(host='legacy',name=name,old=fingerprint(legacy)))
        return entries

    def transaction(self,tid):
        return guard(self.data/'transactions'/ident(tid),self.base)

    def backup(self,tid,item,side):
        self.slot(item['host'],item['name'])
        return guard(self.transaction(tid)/side/item['host']/item['name'],self.base)

    def restore(self,tid,record):
        for item in reversed(record['changes']):
            slot=self.slot(item['host'],item['name'])
            before=self.backup(tid,item,'before')
            after=self.backup(tid,item,'after')
            value=fingerprint(slot)
            if value==item['old'] and not before.exists():continue
            if value is not None:
                require(value==item['new'] and not after.exists(),f'Changed during installation: {slot}')
                after.parent.mkdir(parents=True,exist_ok=True)
                slot.rename(after)
            if item['old'] is not None:
                require(fingerprint(before)==item['old'],f'Backup mismatch: {before}')
                before.rename(slot)
        atomic(self.statefile,record['previous'])

    def recover(self):
        if not self.journal.exists():return
        pending=read(self.journal);tid=ident(pending['id'])
        record=read(guard(self.transaction(tid)/'transaction.json',self.base))
        if pending['operation']=='undo' or self.state()['head']!=tid:
            self.restore(tid,record)
        self.journal.unlink()

    def commit(self,hosts,entries,release):
        previous=self.state();tid=uuid.uuid4().hex[:16]
        tx=self.transaction(tid);tx.mkdir()
        for item in entries:
            item['new']=None
            if item['host']=='legacy':continue
            stage=self.backup(tid,item,'after')
            stage.mkdir(parents=True)
            for name,content in wrapper(self.version(release),item['name']).items():
                (stage/name).write_bytes(content)
            item['new']=fingerprint(stage)
        record=dict(previous=previous,changes=entries)
        atomic(tx/'transaction.json',record)
        atomic(self.journal,dict(id=tid,operation='apply'))
        try:
            for item in entries:
                slot=self.slot(item['host'],item['name'])
                require(fingerprint(slot)==item['old'],f'Skill changed while building: {slot}')
                if item['old'] is not None:
                    before=self.backup(tid,item,'before')
                    before.parent.mkdir(parents=True,exist_ok=True);slot.rename(before)
                if item['new'] is not None:
                    slot.parent.mkdir(parents=True,exist_ok=True)
                    self.backup(tid,item,'after').rename(slot)
                require(fingerprint(slot)==item['new'],'Installed skill differs from staging')
            atomic(self.statefile,dict(head=tid,hosts={**previous['hosts'],**dict.fromkeys(hosts,release)}))
            self.journal.unlink()
        except BaseException:
            self.recover()
            raise
        return tid

    def rollback(self):
        tid=self.state().get('head')
        require(tid,'No managed installation to roll back.')
        record=read(guard(self.transaction(tid)/'transaction.json',self.base))
        for item in record['changes']:
            slot=self.slot(item['host'],item['name'])
            require(fingerprint(slot)==item['new'],f'Skill changed since installation: {slot}')
            require(fingerprint(self.backup(tid,item,'before'))==item['old'],'Missing or changed backup')
        atomic(self.journal,dict(operation='undo',id=tid))
        self.recover()
        return tid
