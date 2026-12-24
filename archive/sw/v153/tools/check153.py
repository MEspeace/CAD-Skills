"""Verify local archive integrity and the mapping from reports to source copies."""
from pathlib import Path
import hashlib,json
if not __debug__:raise SystemExit("Run without -O")
p=Path(__file__).resolve().parents[1]
def load(path):return json.loads(path.read_text('utf-8-sig'))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
listed=set()
for line in (p/'SHA256SUMS.txt').read_text('utf8').splitlines():
 h,name=line.split('  ',1);src=(p/name).resolve()
 assert name not in listed and src.is_relative_to(p) and h==digest(src),name
 listed.add(name)
jobs={j['name']:j for j in load(p/'series.json')}
for j in jobs.values():
 model=p/j['source'];assert digest(model)==j['model_hash'] and digest(model.with_suffix('.SLDDRW'))==j['drawing_hash']
 assert digest(model.parent/'after.json')==j['record_hash']
for case in load(p/'cycle/checked.json'):
 prev=jobs[case['id']]['model_hash']
 for i,step in enumerate(case['revisions']):
  folder=p/'cycle'/case['id']/('step'+str(i))
  assert digest(next(folder.glob('*.SLDPRT')))==step['model_hash']
  assert digest(next(folder.glob('*.SLDDRW')))==step['sheet_hash']
  assert step['previous']==prev and not step['residual']
  assert not step['visible']['missed_paths'] and not step['managed_ink']['missed_paths']
  assert sum(len(x['segments']) for x in load(folder/'after.json')['views'])==step['native_changes']
  prev=step['model_hash']
for f in (p/'loads').glob('*/status.json'):
 a=load(f)
 assert a['after']==0 and all(x['after']==0 for x in a['rounds'])
for f in (p/'curves').glob('*.json'):
 if f.name=='verified.json':
  v=load(f);assert v['native_count']==96 and v['fixed']==48 and v['native_after']<.001
print('PASS',len(listed),'files,',len(jobs),'input pairs')
