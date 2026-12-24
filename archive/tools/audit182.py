"""Score closed snapshots against the withheld source. This module is never imported by the engine."""
from review190.ledger import read,write,require,file_hash
from review190.drawing import base_doc,FAC,style,signature
from pathlib import Path
from collections import Counter
from PIL import Image
import itertools,sys,subprocess,numpy as np,math,tempfile
import geom190

def raster(pdf,w):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'check'
        subprocess.run(['pdftoppm','-singlefile','-scale-to',str(w),'-gray','-png',str(pdf),str(path)],check=True,capture_output=True)
        with Image.open(path.with_suffix('.png')) as im:return np.asarray(im.convert('L')).copy()

def discrepancy(A,B):
    require(A.shape==B.shape,'PAGE_CHANGED')
    diff=np.abs(A.astype('i2')-B)
    def isolated(a,b):
        y,x=np.where((a<128)&(b>=128))
        return int(sum(np.all(b[max(j-1,0):j+2,max(i-1,0):i+2]>=128) for j,i in zip(y,x)))
    return dict(ink_missing_outside_1px=isolated(A,B),ink_added_outside_1px=isolated(B,A),changed=int((diff>0).sum()),peak=int(diff.max()),ink128=int(((A<128)!=(B<128)).sum()))

def corrected(h):
    totals=Counter();details=[]
    for path in sorted((h/'acad-final').glob('*/comparison.json')):
        tag=path.parent.name;src=h/'final551'/tag;d=path.parent
        roll=read(path);cases=read(src/'cases.json');proof=read(src/'curve-review.json')
        require(roll['status']==proof['status']=='REVIEW' and roll['sha256']==file_hash(d/'sheet.dwg'),'DRIFT')
        totals.update(v['category'] for v in cases.values())
        require(all(v['after']!='UNRESOLVED' for v in cases.values()),'UNRESOLVED')
        _,entities=base_doc(d/'readback.dxf');ink=raster(d/'sheet.pdf',4800)
        strokes=[]
        for change in proof['changes']:
            e=entities[change['handle']];require(e.dxftype()=='ELLIPSE','READBACK_TYPE')
            points=np.asarray([tuple(v)[:2] for v in e.flattening(.001,segments=32)])
            pts=np.vstack([np.linspace(a,b,max(2,math.ceil(math.dist(a,b)/.09)+1)) for a,b in zip(points,points[1:])])
            u=np.rint(pts[:,0]/420*ink.shape[1]).astype(int);v=np.rint((1-pts[:,1]/297)*ink.shape[0]).astype(int)
            require(u.min()>=3 and v.min()>=3 and u.max()<ink.shape[1]-3 and v.max()<ink.shape[0]-3,'OUTSIDE_PRINT')
            visible=np.logical_or.reduce([ink[v+j,u+i]<180 for i in range(-3,4) for j in range(-3,4)])
            strokes.append(dict(id=e.dxf.handle,layer=e.dxf.layer,probes=len(visible),hits=int(visible.sum())))
        details.append(dict(tag=tag,curves=roll['checked'],original=len(cases),strokes=strokes))
        print(tag,len(strokes),sum(x['hits'] for x in strokes),sum(x['probes'] for x in strokes),[(s['id'],s['layer'],s['hits'],s['probes']) for s in strokes if s['hits']<s['probes']][:5])
    require(len(details)==6 and sum(totals.values())==551,'POPULATION')
    return dict(counts=totals,documents=details)

def from_model(h):
    result=[];sel=read(h/'draw/selection.json')['all_ids']
    for clean,key in zip(sel[::3],sel[1::3]):
        folder=next(h/g/key/'verified' for g in ['retry','repair'] if (h/g/key/'verified').exists())
        source=h/'draw/cases'/clean/'native'
        d,left=base_doc(source/'readback.dxf');d2,right=base_doc(folder/'readback.dxf')
        def visible(es):return Counter(signature(x) for x in es.values() if x.dxftype() in geom190.CURVES)
        a,b=visible(left),visible(right)
        def segments(es):
            result=Counter()
            for x in es.values():
                if x.dxftype() not in geom190.CURVES:continue
                p=geom190.drawing_points(x,FAC[d.units]).round(6)
                for u,v in zip(p,p[1:]):
                    if not np.array_equal(u,v):result[(tuple(style(x)),tuple(sorted((tuple(u),tuple(v)))))]+=1
            return result
        a1,b1=segments(left),segments(right)
        m=discrepancy(*[raster(t/'sheet.pdf',3000) for t in (source,folder)])
        # Quantization boundaries can split equivalent segments. Cross-check
        # against the unrounded coordinates in each matched path.
        partners={}
        for x in right.values():
            if x.dxftype() in geom190.CURVES:partners.setdefault(signature(x),[]).append(x)
        peak=0.
        for x in left.values():
            if x.dxftype() not in geom190.CURVES:continue
            y=partners[signature(x)].pop()
            p=geom190.drawing_points(x,FAC[d.units]);q=geom190.drawing_points(y,FAC[d2.units])
            require(p.shape==q.shape,'PATH_STRUCTURE')
            peak=max(peak,float(min(np.linalg.norm(p-w,axis=1).max() for w in (q,q[::-1]))))
        require(peak<1e-7 and a==b,'STROKE_DRIFT')
        m.update(max_path_mm=peak,id=key,missing=sum((a-b).values()),extra=sum((b-a).values()),segments=sum(a1.values()),bin_1um_minus=sum((a1-b1).values()),bin_1um_plus=sum((b1-a1).values()))
        print(m);result.append(m)
    return result

def error(x,y,f):
    if x.dxftype()!=y.dxftype() or style(x)!=style(y):return math.inf
    t=x.dxftype();a=x.dxf;b=y.dxf
    if t=='LINE':return f*min(max(math.dist(a.start,u),math.dist(a.end,v)) for u,v in [(b.start,b.end),(b.end,b.start)])
    require(t in ('CIRCLE','ARC'),'KIND')
    values=[math.dist(a.center,b.center),abs(a.radius-b.radius)]
    if t=='ARC':
        values.extend([math.dist(x.start_point,y.start_point),math.dist(x.end_point,y.end_point),
          math.radians(abs((a.end_angle-a.start_angle)%360-(b.end_angle-b.start_angle)%360))*a.radius])
    return max(values)*f

def single(h,run):
    results=[]
    for path in sorted((h/run).glob('*/review.json')):
        k=path.parent.name;entry=read(path);control=k.startswith('W');analysis=entry['analysis']
        data=dict(id=k,control=control,count=len(analysis['candidates']),restored=False)
        if control:
            require(not data['count'],'CONTROL_ALERT')
        else:
            truth=read(h/'truth'/(k+'.json'));name=truth['original'];base=h/'field'/name/'bound'
            data.update(original=name,removed=truth['removed'])
            if 'rollback' in entry:
                repair=path.parent/'recovered';damaged=h/'damaged'/k
                require(entry['rollback']['snapshot']==entry['start']['snapshot'] and file_hash(repair/'sheet.dwg')==entry['result']['evidence']['dwg'],'ROLLBACK')
                d,clean=base_doc(base/'readback.dxf');e,missing=base_doc(damaged/'readback.dxf');f,now=base_doc(repair/'readback.dxf')
                require(d.units==e.units==f.units and set(clean)-set(missing)==set(truth['removed']) and len(clean)==len(now),'POPULATION')
                require(all(signature(z)==signature(now[j]) for j,z in missing.items()),'COLLATERAL')
                new=set(now)-set(missing)
                err=min(max(error(clean[i],now[j],FAC[d.units]) for i,j in zip(truth['removed'],order)) for order in itertools.permutations(new))
                require(err<.00001,'WRONG_SOLUTION')
                pix=discrepancy(*[raster(t/'sheet.pdf',3000) for t in (base,repair)])
                data.update(restored=True,err_mm=err,plot=pix,proof=[[p['rule'] for p in item['proof']] for item in analysis['candidates']])
        print(data);results.append(data)
    require(len(results)==21,'INCOMPLETE_SAMPLE')
    return results

if __name__=='__main__':
    h=Path(sys.argv[1]);mode=sys.argv[2]
    fn={'curves':corrected,'model':from_model,'field':lambda h:single(h,sys.argv[3])}[mode]
    write(h/('audit-'+mode+('-exact' if mode=='model' else '')+'.json'),fn(h))
