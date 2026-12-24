"""Independent physical and in-memory fault controls. Never alter a delivery document."""
from pathlib import Path
import json,sys,os,argparse,math
import ezdxf,numpy as np,shapely as sh
from sabotage156 import print_delta
from audit157 import geometry,assembly,need,sizecheck157,surface157,digest,read,poly

REASONS={'turn':('ROUTE_CHANGED',),'phantom':('EXTRA_INK',),'rear':('MISSING_REAR',),'curve':('MISSING_VIEW','EXTRA_VIEW'),
         'display':('STALE_DIMENSION_TEXT','DECIMAL_SEPARATOR','DIMENSION_TEXT','DISPLAY_CHANGED'),'body':('BODY_PLACEMENT',),'size':('OVERRIDE_OR_NONLINEAR_DIMENSION','STALE_DIMENSION_TEXT','DIMENSION_COUNT'),
         'point':('READBACK_NUMBERS','TRIMMED_FACE_DISTANCE'),'station':('LOCATION','STATION'),'cylinder':('CYLINDER','COLUMN')}
def test_wrong(step,folder,basis,profile,angle,fault):
    t=read(fault/'mutation.json')
    typ=t['kind'];page=folder/str(t['page']);source=page/'native';loc=fault/'native'
    need(digest(step)==t['source_sha256'] and digest(source/'sheet.dwg')==t['original_dwg'] and
         digest(loc/'sheet.dwg')==t['faulty_dwg'] and digest(loc/'readback.dxf')==t['faulty_readback'],'ARTIFACT_MISMATCH')
    try:delta=print_delta(page,fault)
    except ValueError as exc:
        if not (typ=='size' and str(exc).startswith('No visible change')):raise
        # A real DIMENSION override can survive the save while the cached display stays old.
        good=ezdxf.readfile(source/'readback.dxf')
        bad=ezdxf.readfile(loc/'readback.dxf')
        a,b=[next(iter(m.modelspace().query('DIMENSION'))) for m in (good,bad)]
        from display import block_texts
        need(a.dxf.text!=b.dxf.text and block_texts(a)==block_texts(b) and abs(a.get_measurement()-b.get_measurement())<1e-7,'NO_MUTATION')
        delta=dict(dpi=254,added=0,removed=0,unchanged_display=True,old=a.dxf.text,override=b.dxf.text,cached=block_texts(b))
    try:
        if typ=='point':surface157.check(step,profile,[fault])
        elif typ=='body':assembly(step,profile,[fault])
        elif typ in ('size','station','cylinder','display'):
            folder_list=[folder/str(i['page']) for i in read(folder/'build.json')['pages'] if i['mode']=='FEATURE DIMENSIONS']
            sizecheck157.check(step,profile,[fault if p==page else p for p in folder_list])
        else:geometry(step,loc,profile,angle,basis)
        state='MISS';reason='no rejection'
    except ValueError as e:
        reason=str(e);state='BLOCKED' if any(t in reason for t in REASONS[typ]) else 'OTHER'
    return dict(**t,outcome=state,reason=reason,print_delta=delta)

def controls(step,folder,route,profile,angle):
    loc=folder/'1/native'
    def accept(d):return geometry(step,loc,profile,angle,route,d)
    doc=ezdxf.readfile(loc/'readback.dxf')
    trial=accept(doc);targets=[]
    # Benign symmetric controls: reverse the contours and split one straight segment.
    for layer in ['V01','V02','V03','V04-CUT']:
        candidates=[e for e in doc.modelspace() if e.dxf.layer==layer]
        e=max(candidates,key=lambda x:sh.LineString(poly(x)).length)
        p=poly(e)[::-1]
        if e.dxftype()=='LINE':e.dxf.start,e.dxf.end=p[0],p[1]
        else:e.set_points(p,format='xy')
    accept(doc)
    space=doc.modelspace();longest=max((e for e in space if e.dxf.layer=='V04-CUT'),key=lambda e:sh.LineString(poly(e)).length)
    p=poly(longest);mid=np.argmax(np.linalg.norm(np.diff(p,axis=0),axis=1));pt=(p[mid]+p[mid+1])/2
    left=np.vstack([p[:mid+1],pt]);right=np.vstack([pt,p[mid+1:]])
    space.delete_entity(longest)
    for part in (left,right):space.add_lwpolyline(part,dxfattribs={'layer':'V04-CUT'})
    accept(doc)
    d=ezdxf.readfile(loc/'readback.dxf')
    for name in ('V01','V02','V03','V04-CUT'):
        block=d.modelspace()
        edge=max((e for e in block if e.dxf.layer==name),key=lambda x:sh.LineString(poly(x)).length)
        saved=edge.copy();block.delete_entity(edge)
        reason='MISS'
        try:accept(d)
        except ValueError as exc:reason=str(exc)
        targets.append(dict(variant='delete '+name,reason=reason))
        block.add_entity(saved)
    # Same-count curvature fault: change one span without changing the number of paths.
    curves=[e for e in d.modelspace().query('LWPOLYLINE') if e.dxf.layer in ('V01','V02','V03','V04-CUT','V04-BACK')
            and len(poly(e))>5 and sh.LineString(poly(e)).length>.5]
    if curves:
        q=max(curves,key=lambda x:len(poly(x)));p=poly(q)
        delta=np.zeros_like(p);t=np.linspace(0,math.pi,len(p))
        delta[:,1]=np.sin(t)**4*.8*d.header['$LTSCALE']
        q.set_points(p+delta,format='xy');reason='MISS'
        try:accept(d)
        except ValueError as exc:reason=str(exc)
        targets.append(dict(variant='equal count bend '+q.dxf.layer,reason=reason))
    return dict(positive=['native','reversed','split'],negative=targets)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step',type=Path);cli.add_argument('folder',type=Path);cli.add_argument('route',type=Path)
    cli.add_argument('--bad',type=Path);cli.add_argument('--profile',required=True);cli.add_argument('--projection',choices=['first','third'],required=True)
    a=cli.parse_args();basis=read(a.route)
    t=test_wrong(a.step,a.folder,basis,a.profile,a.projection,a.bad) if a.bad else controls(a.step,a.folder,basis,a.profile,a.projection)
    print(json.dumps(t,ensure_ascii=False,indent=1))
    sys.exit(0 if (t['outcome']=='BLOCKED' if a.bad else all(x['reason']!='MISS' for x in t['negative'])) else 1)
if __name__=='__main__':main()
