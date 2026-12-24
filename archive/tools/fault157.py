"""Create isolated, deliberately wrong native DWGs. Only readbacks, never mutated plans, go to QA."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,sys,json,copy,shutil,math,time
import ezdxf,numpy as np,shapely as sh
from sabotage156 import points,print_delta,need
from native14 import backend,read,write,digest

def shifted(value,amount):
    num=float(value.replace(',','.'))+amount
    return ('%.5f'%num).rstrip('0').rstrip('.').replace('.',',' if ',' in value else '.')
def choose_sheet(root,kind):
    if kind in ('rear','phantom','turn','curve'):return root/'1'
    label='SURFACE SAMPLES' if kind=='point' else ('BODY REGISTER' if kind=='body' else 'FEATURE DIMENSIONS')
    pages=sorted([p for p in root.iterdir() if p.is_dir() and p.name.isdecimal() and (p/'proof.json').exists() and read(p/'proof.json')['mode']==label],key=lambda p:int(p.name))
    need(pages,'no '+label)
    return pages[-1]
def alter(doc,plan,job,kind):
    space=doc.modelspace();s=plan['scale'];factor=25.4 if job['profile']=='US-M' else 1.
    if kind in ('rear','curve'):
        candidates=[]
        for e in space:
            if kind=='rear' and e.dxf.layer!='V04-BACK':continue
            if kind=='curve' and e.dxf.layer not in ('V01','V02','V03'):continue
            pts=points(e)
            g=sh.LineString(pts)
            if kind=='curve' and (len(pts)<5 or g.hausdorff_distance(sh.LineString([pts[0],pts[-1]]))<.04/factor):continue
            candidates.append((g.length,e))
        need(candidates,'no segment')
        length,e=max(candidates,key=lambda pair:pair[0]);layer=e.dxf.layer
        if kind=='rear':
            space.delete_entity(e);return dict(layer=layer,removed_mm=length*factor)
        n=points(e);before=n.copy();j=len(n)//2
        n[j,1]+=.68*s
        e.set_points(n,format='xy')
        return dict(layer=layer,same_count=True,shift_mm=float(np.linalg.norm(n[j]-before[j])*factor))
    if kind in ('turn','phantom'):
        route=list(space.query('LWPOLYLINE[layer=="center"]'))[0];p=points(route)
        if kind=='turn':
            delta=.79*s
            p[2:4,1]+=delta;route.set_points(p,format='xy')
            before=plan['rows'][3][3]
            plan['rows'][3][3]=shifted(before,delta)
            return dict(leg=2,shift_mm=delta*factor,table_before=before,table_after=plan['rows'][3][3])
        strokes=[sh.LineString(points(e)) for e in space if e.dxf.layer in ('V04-CUT','V04-BACK')]
        bundle=sh.union_all(strokes)
        origin=(np.array(job['views'][3]['origin'])-job['views'][0]['origin'])/factor
        choices=[]
        for x in p[1:-1:2,0]+origin[0]:
            a,b=bundle.bounds[1],bundle.bounds[3]
            ray=sh.LineString([[x,a],[x,b]])
            choices.append((ray.difference(bundle.buffer(.06/factor)).length,ray))
        gap,seg=max(choices,key=lambda pair:pair[0]);need(gap>.2/factor,'no seam')
        space.add_line(*list(seg.coords),dxfattribs={'layer':'V04-CUT'})
        return dict(extra_mm=gap*factor,same_turn=True)
    if kind=='display':
        e=next(iter(space.query('DIMENSION')))
        block=e.get_geometry_block()
        text=next(o for o in block if o.dxftype()=='MTEXT')
        old=text.dxf.text
        wrong=('%%c' if old.lower().startswith('%%c') else '')+f'{e.get_measurement()+1.28/factor:.4f}'
        text.dxf.text=wrong
        return dict(old=old,new=wrong,measured_mm=e.get_measurement()*factor)
    if kind=='size':
        for e in space.query('DIMENSION'):
            val=e.get_measurement();new=val+2.45/factor
            e.dxf.text=f'{new:.4f}'
            return dict(original_mm=val*factor,override_mm=new*factor)
        raise ValueError('dimension missing')
    row=plan['rows'][2];col={'body':1,'point':3,'station':1,'cylinder':4}[kind]
    before=row[col];row[col]=shifted(before,.65/factor)
    return dict(original=before,changed=row[col],column=col)
def make(root,kind,out,dll):
    page=choose_sheet(root,kind);target=out/root.name/kind
    if (target/'mutation.json').exists():return read(target/'mutation.json')
    before=read(page/'proof.json');plan=copy.deepcopy(before['native'])
    src=page/'draft.dxf';stamp=digest(src)
    doc=ezdxf.readfile(src)
    change=alter(doc,plan,before,kind)
    target.mkdir(exist_ok=False,parents=True)
    doc.saveas(target/'wrong.dxf')
    native=target/'native'
    backend(target/'wrong.dxf',native,plan,dll)
    need(stamp==digest(src),'source changed')
    if kind=='point':
        shutil.copyfile(page/'surface-points.json',target/'surface-points.json')
    event=dict(case=root.name,kind=kind,page=int(page.name),original_dwg=digest(page/'native/sheet.dwg'),
        original_pdf=digest(page/'native/sheet.pdf'),faulty_dwg=digest(native/'sheet.dwg'),faulty_pdf=digest(native/'sheet.pdf'),
        faulty_readback=digest(native/'readback.dxf'),change=change,source_sha256=before['source'],rel=root.name+'/'+kind)
    write(target/'mutation.json',event)
    return event
def jobs(root):
    b=read(root/'build.json')
    need(b['status']=='PENDING_AUDIT','not complete '+root.name)
    kinds=['rear','phantom','turn','size' if b['kind']=='part' else 'body']
    if any(t['mode']=='SURFACE SAMPLES' for t in b['pages']):kinds+=['point']
    return kinds
def run(page_root,dll,dest,cases,workers=2):
    dest.mkdir(exist_ok=True,parents=True)
    tasks=[]
    for k in cases:
        root=page_root/k
        for t in jobs(root):tasks.append((root,t))
    def go(task):
        root,kind=task
        try:
            row=make(root,kind,dest,dll)
            print(root.name,kind,'built',flush=True)
        except Exception as exc:print(root.name,kind,'FAIL',str(exc)[:180],flush=True)
    with ThreadPoolExecutor(workers) as pool:list(pool.map(go,tasks))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('samples',type=Path);a.add_argument('dll',type=Path);a.add_argument('out',type=Path);a.add_argument('ids',nargs='+')
    a.add_argument('--workers',type=int,choices=[1,2],default=2)
    b=a.parse_args();run(b.samples,b.dll,b.out,b.ids,b.workers)
