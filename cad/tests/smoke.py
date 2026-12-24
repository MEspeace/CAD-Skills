"""Exercise portable commands in a clean Unicode directory. Does not launch AutoCAD."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'cad-draw-2d'; P=ROOT/'cad-plan-2d'
def run(script,*args,status=0):
    cmd=[sys.executable,'-B',str(script)]+[str(a) for a in args]
    r=subprocess.run(cmd,env={**os.environ,'PYTHONUTF8':'1'},capture_output=True)
    if r.returncode!=status:
        raise RuntimeError(f'{script.name}: {r.returncode}\n'+(r.stdout+r.stderr).decode('utf8','replace')[-1200:])
    return r.stdout
def main():
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/'双语 工程';f.mkdir()
        run(P/'scripts/project.py',P/'assets/cn-plan.json',status=2)
        out=f/'simple'
        run(D/'scripts/cad.py',D/'assets/part.json','--out',out)
        run(D/'scripts/cad.py',D/'assets/part.json','--verify',out/'drawing.dxf')
        run(D/'scripts/preview.py',out/'drawing.dxf',out/'preview.svg')
        if b'<svg' not in (out/'preview.svg').read_bytes():raise ValueError('no SVG')
        run(ROOT/'examples/generate.py',f/'fixtures')
        for mode,n in [('offset',1),('aligned',1),('assembly',2)]:
            m=f/'fixtures'/mode
            run(D/'scripts/studio.py',m.with_suffix('.step'),'--kind',mode,'--spec',m.with_suffix('.json'),
                '--base-only','--out',f/mode,status=2)
            pages=json.loads((f/mode/'review.json').read_text('utf8'))
            if len(pages)!=n or any(row['status']!='BASE_ONLY' for row in pages):raise ValueError(mode)
            for j in range(1,n+1):
                page=f/mode/f'page-{j:02d}'
                ex=json.loads((page/'expected.json').read_text('utf8'))
                if not (page/'input.dxf').is_file():raise ValueError('no base output')
                if n==1:
                    if ex['dimensions']!=[150.25,90] or len(ex['native']['frames'])!=2:raise ValueError(mode)
                else:
                    rows=ex['native']['rows']
                    if rows[1][3]!='CONFIG' or len(rows)!=[21,6][j-1]:raise ValueError('BOM pagination')
                    source=json.loads(m.with_suffix('.json').read_text('utf8'))['bom'][(j-1)*19:19*j]
                    if rows[2:]!=[[r['item'],str(r['level']),r['part'],r['configuration'],r['description'],str(r['qty'])] for r in source]:raise ValueError('source cell mismatch')
                    if j==1 and (rows[4][3],rows[8][3])!=('Default','Rev-B'):raise ValueError('BOM config')
            print('OK',mode,n)
if __name__=='__main__':main()
