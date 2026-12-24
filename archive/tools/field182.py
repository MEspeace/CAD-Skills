"""Public DWG benchmark. Frozen author versions. Keep all work local."""
from pathlib import Path
import json,sys,urllib.request as net,urllib.parse as url,hashlib,os
from concurrent.futures import ThreadPoolExecutor
h=Path(sys.argv[1]);dst=h/'field';dst.mkdir(exist_ok=True)
repos=['danielvillar1016-debug/robotic-gripper-cad','david1203d/EngineeringCADDrawings','arushi-kri/2D-Mechanical-Drawings','MrRogueKnight/MechanicalBlueprints','Az008393/Mechanical-CAD-Portfolio']
def get(u):return net.urlopen(net.Request(u,headers={'User-Agent':'MechanicalStudio-read'}),timeout=20).read()
def inspect(repo):
    try:
        p=dst/(repo.split('/')[-1]+'.json')
        if p.exists():s=json.loads(p.read_text())
        else:
            d=json.loads(get('https://api.github.com/repos/'+repo+'/git/trees/HEAD?recursive=1'))
            s=dict(repo=repo,sha=d['sha'],files=[v for v in d['tree'] if v['path'].lower().endswith('.dwg')])
            p.write_text(json.dumps(s))
        print(repo,len(s['files']),[(i,v['path'][-42:],v.get('size')) for i,v in enumerate(s['files'][:10])],flush=True)
    except Exception as e:print(repo,e,flush=True)
def grab(pair):
    i,j=map(int,pair.split('-'));repo=repos[i]
    try:
        m=json.loads((dst/(repo.split('/')[-1]+'.json')).read_text());f=m['files'][j]
        assert f['size']<18000000
        u='https://raw.githubusercontent.com/'+repo+'/'+m['sha']+'/'+url.quote(f['path'])
        buf=get(u);assert len(buf)==f['size'] and buf.startswith(b'AC10')
        if hashlib.sha256(buf).hexdigest() in seen:return
        base=dst/('W'+str(i)+str(j).zfill(3));base.mkdir(exist_ok=True)
        (base/'source.dwg').write_bytes(buf)
        (base/'source.json').write_text(json.dumps(dict(repo=repo,file=f['path'],url=u,commit=m['sha'],sha256=hashlib.sha256(buf).hexdigest())))
        print(base.name,f['path'][:70],flush=True)
    except Exception as e:print(pair,e,flush=True)
if __name__=='__main__':
    if len(sys.argv)==2:
        with ThreadPoolExecutor(5) as pool:list(pool.map(inspect,repos))
    else:
        targets={f['size'] for p in dst.glob('*.json') for f in json.loads(p.read_text())['files']};seen=set()
        for path,dirs,files in os.walk(Path.cwd()):
            dirs[:]=[d for d in dirs if d not in ('node_modules','.git','env','.venv','field')]
            for name in files:
                if name.lower().endswith('.dwg') and (Path(path)/name).stat().st_size in targets:seen.add(hashlib.sha256((Path(path)/name).read_bytes()).hexdigest())
        with ThreadPoolExecutor(5) as pool:list(pool.map(grab,sys.argv[2:]))
