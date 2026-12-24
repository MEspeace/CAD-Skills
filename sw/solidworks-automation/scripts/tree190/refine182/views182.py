"""Decode native IView.GetPolylines7 into view and sheet coordinates. Not necessarily every hidden edge."""
from pathlib import Path
from collections import Counter
import json,sys,hashlib,math
def check(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def paths(v,position):
    a=v['raw'];i=0;out=[]
    check(len(a)==v['required'] and all(math.isfinite(z) for z in a),'invalid native samples')
    while i<len(a):
        k,n=a[i:i+2];i+=2;geom=a[i:i+n];i+=n
        check((k,n) in [(0,0),(1,12)],'unsupported geometry')
        color,style,font,weight,layer,override,count=a[i:i+7];i+=7
        check(count>=2 and i+3*count<=len(a),'invalid path length')
        shape=a[i:i+3*count];i+=3*count
        def point(j):return [1000*(position[t]+v['scale']*j[t]) for t in [0,1]]
        check((color,style,font,weight,layer,override) in [(0,0,-1,1,-1,0),(2,1,1,0,-1,0)],'unverified style')
        item=dict(kind='arc' if k==1 else 'polyline',hidden=style==1,style=[color,style,font,weight,layer,override],
                  points_mm=[point(shape[j:j+3]) for j in range(0,len(shape),3)])
        if geom:item.update(center_mm=point(geom),start_mm=point(geom[3:]),end_mm=point(geom[6:]),normal=geom[9:])
        out.append(item)
    check(i==len(a) and len(out)==v['polyline_count']==v['refs'],'polyline census')
    return out
def convert(f,original):
    d=read(f)
    check(sha(original/d['source'])==d['sha256'],'source')
    d['dxf_sha256']=sha(original/(f.stem+'.dxf'))
    d['step_sha256']=sha(original/(f.stem+'.step'))
    d['pdf_sha256']=sha(original/(f.stem+'.pdf'))
    d['view_readback_sha256']=sha(original/(f.stem+'-views.json'))
    d['raw_readback_sha256']=sha(f)
    rows=read(original/(f.stem+'-views.json'))['views']
    check(len(rows)==len(d['views']),'view count')
    for v,b in zip(d['views'],rows):
        check(v['name']==b['name'] and v['scale']==b['scale'] and all(abs(x-y)<1e-7 for x,y in zip(v['transform'],b['transform'])),'view drift')
        check(sha(original/v['source'])==v['model_sha256'] and not v['error'],'invalid evidence')
        v['position']=b['position'];v['polylines']=paths(v,b['position']);v.pop('raw')
    d['coverage']='Native projected edges. Missing hidden strokes may exist in DXF/PDF. Never infer completeness from this stream.'
    return d
if __name__=='__main__':
    src,old,out=map(Path,sys.argv[1:])
    out.mkdir(exist_ok=False,parents=True)
    for f in sorted(src.glob('*.json')):
        folder=next(x for x in ['GVC210','GVC307','PairFinal','AnchorFinal','PairA','AnchorA','Public210Placed','Public307Placed'] if (old/x/(f.stem+'.SLDDRW')).exists())
        data=convert(f,old/folder)
        (out/f.name).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')),'utf8')
        print(f.stem,[(len(v['polylines']),sum(p['hidden'] for p in v['polylines'])) for v in data['views']])
