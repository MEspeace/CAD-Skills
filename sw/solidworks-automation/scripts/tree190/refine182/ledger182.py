"""Bind each native sketch and its actual ET values to a calibrated source contour."""
from pathlib import Path
import sys,json,math
from collections import Counter
from verify182 import constrain,read,sha,check
from et190 import dimensions,expected,inspect,poses

def additions(profile,raw):
    wanted={}
    for k,loop in enumerate([profile['outline'],*profile['openings']]):
        owner='BlankSketch' if k==0 else 'Slot'+str(k)+'Sketch'
        if len(loop)==1 and loop[0]['kind']=='circle':continue
        allowed=[(abs(z['start'][0]),abs(z['start'][1])) for z in loop]
        ordered=[key for key in raw if key.endswith('@'+owner) and key.startswith('CornerX')]
        check(len(ordered)==len(allowed),'missing contour point')
        # Pair absolute local dimensions by vertex. Equal magnitudes do not prove sign.
        # Signed endpoint locations are checked separately against the STEP using two cuts.
        for tag in ordered:
            other=tag.replace('CornerX','CornerY',1)
            q=(raw[tag],raw[other]);gap,index=min((math.dist(q,v),i) for i,v in enumerate(allowed))
            check(gap<1.e-5,'contour vertex mismatch')
            wanted[tag],wanted[other]=allowed.pop(index)
        radii=[c['diameter']/2 for c in loop if c['kind']=='arc']
        for i,r in enumerate(radii,1):wanted['CornerR%02d@%s'%(i,owner)]=r
    return wanted

def make(folder,et,p):
    key=p['id'];doc=inspect(folder,et,key,'SLDPRT');raw=read(folder/(key+'-constraints.json'))
    native=constrain(raw);values={'@'.join(n.split('@')[:2]):x*1000 for n,x in native.items()}
    check(len(native)==len(values),'reused driver')
    expected_values=expected(p)
    if p['kind']=='profile':expected_values.update(additions(p['profile'],values))
    records=dimensions(doc,expected_values)
    check(all(row['status']=='OK' for row in records),'dimension mismatch '+str([x for x in records if x['status']!='OK'][:2]))
    actual={v['id']:v['observed_mm'] for v in records}
    check(all(x in actual and abs(y-actual[x])<1.e-5 for x,y in values.items()),'native dimension drift')
    features=[]
    for item in raw['rows']:
        name=item['sketch']
        item_rows=[r for r in records if r['id'].split('@')[1]==name]
        check(len(item_rows)==len(item['drivers']),'untraced driver')
        features.append(dict(name=name,type='ProfileFeature',constraint=item['status'],error=item['error'],warn=item['warn'],
             relation_counts=dict(Counter(item['relations'])),drivers=item_rows))
    check({x['name'] for x in features}=={f['name'] for f in doc['tree']['data']['features'] if f['type']=='ProfileFeature'},'sketch coverage')
    return dict(status='REVIEW',approved=False,under=0,sketchCount=len(features),features=features,dimensions=records,
                source=sha(folder/(key+'.SLDPRT')),raw_et=sha(et/'raw'/(key+'.json')),step=sha(folder/(key+'.step')))
def run(folder,et,plan):
    collection={p['id']:make(folder,et,p) for p in plan['parts']}
    place=poses(folder,et,plan) if len(plan['parts'])>1 else []
    check(all(x['status']=='OK' for x in place),'occurrence drift')
    for key,result in collection.items():
        with (folder/(key+'-tree.json')).open('x',encoding='utf8') as g:json.dump(result,g,ensure_ascii=False,allow_nan=False,indent=1)
    return dict(status='REVIEW',approved=False,poses=place,drivers=sum(len(r['dimensions']) for r in collection.values()),
                sketches=sum(r['sketchCount'] for r in collection.values()),documents=sorted(collection))

if __name__=='__main__':
    root,old=map(Path,sys.argv[1:3])
    for name,src in [('GVC210','GVC210'),('GVC307','GVC307fine'),('PairFinal','Pair'),('AnchorFinal','Anchor')]:
        folder=root/name
        if (folder/'et-check.json').exists():continue
        proof=run(folder,root/'et',read(old/(src+'.json')))
        with (folder/'et-check.json').open('x',encoding='utf8') as g:json.dump(proof,g,ensure_ascii=False,allow_nan=False,indent=1)
        print(name,proof['drivers'],proof['sketches'],len(proof['poses']))
