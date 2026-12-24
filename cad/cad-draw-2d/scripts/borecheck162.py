"""Native observer for the location sheets. Never use plan.json as geometric truth."""
from collections import defaultdict
import re
import numpy as np
import ezdxf
from native14 import read,digest
from draft_sources import require
from audit156 import poly,on
from draft_check import pair_paths,check_page
from draft_sheet import ratio
from legibility157 import analyze
from intent_marks import dims
from sizecheck157 import verify_table,_limits
from oracle156 import _solid
from verify159 import reference
from stationcheck160 import basis
from inspect161 import main_ink
import ownership162
from coverage163 import legacy_guard

ABC='XYZ'


def signed(a):
    return ('-' if a.sum()<0 else '+')+ABC[np.argmax(abs(a))]


def signature(k,v,coord):
    return (k,signed(v)[1],round(float(coord),6))


def key_for(row,k,v):
    return signature(k,v,row[np.argmax(abs(v))])


def trust(page):
    ck=read(page/'checks.json')
    for name,token in [('sheet.dwg','dwg_hash'),('readback.dxf','readback_hash'),('sheet.pdf','pdf_hash')]:
        require(digest(page/'native'/name)==ck[token],'EDITED_'+token)


def catalogue(step,master,register,base):
    book=read(register)
    census=legacy_guard(step,book)
    low,raw=basis(step,book)
    shaft=read(master/'route.json')
    u,n=[np.eye(3)[ABC.index(k)] for k in shaft['axes']]
    v=np.cross(n,u)
    identities={};physical={};sets=defaultdict(list)
    for (axis,name,role),z in raw.items():
        if role not in ('I','SA','SB'):continue
        title=name if role=='I' else name+role[-1]
        require(title not in identities,'REPEAT_STAGE')
        a=ABC.index(axis);pt=low.copy()
        pt[np.arange(3)!=a]+=z[:2]
        identities[title]=(axis,pt,z)
        for q in np.delete(np.eye(3),a,0):
            sig=key_for(pt,axis,q)
            value=float(pt@q)
            sets[sig].append(value)
        physical[(axis,tuple(pt.round(6)))]=pt
    require(identities,'EMPTY_REGISTER')
    for key,entries in sets.items():
        require(np.ptp(entries)<.0000001,'AMBIGUOUS_STATION')
        for other in sets:
            if key[:2]==other[:2] and key!=other:require(abs(key[2]-other[2])>.00001,'CLOSE_STATIONS')
    owners={};prior=[]
    if base is not None:
        layout=read(base/'layout.json');p=base/'1'
        trust(p)
        doc=ezdxf.readfile(p/'native/readback.dxf')
        observed=main_ink(step,master,layout,doc,book,layout['requested'])
        require(read(base/'audit.json')['status']=='REVIEW' and layout['source']==digest(step),'BASE_REVISION')
        by_id={g['id']:g for g in book['features']}
        for j,direction in enumerate((u,v)):
            row=layout['chains'][j];N=signed(n)[1]
            used={end for d in observed['chains'][j]['observed'] for end in (d['i'],d['j'])}
            # Only accept a base owner if a verified native dimension actually reaches it.
            require(used==set(range(len(row['ids']))),'BASE_DISCONNECTED')
            for point in row['witnesses'][1:-1]:
                xyz=np.array([u,v]).T@point
                sig=key_for(xyz,N,direction)
                require(sig in sets and sig not in owners,'BASE_FEATURE')
                owners[sig]='B'
            for name in row['deferred_stations']:
                feat=by_id[name]
                require(feat['kind']=='chain' and feat['axis']==N,'NOT_AXIAL')
                pt=low.copy();pt[np.arange(3)!=ABC.index(N)]+=feat['uv']
                sig=key_for(pt,N,direction)
                require(sig in sets and sig not in owners,'PRIOR_STATION')
                prior.append(dict(id=name,axis=sig[1],key=sig))
    require(len(prior)==len({t['key'] for t in prior}),'PRIOR_DUPLICATE')
    return dict(low=low,limits=_limits(_solid(str(step))),source=digest(step),identities=identities,face_scope=census,
        expected=set(sets),count=len(physical),inherited=owners,prior=prior,profile=read(master/'status.json')['profile'])


def get_context(step,master,doc):
    labels=[e.dxf.text for e in doc.modelspace().query('TEXT') if on(doc,e) and '/   RIGHT ' in e.dxf.text]
    require(len(labels)==1 and labels[0].split()[0] in ['FRONT','TOP','RIGHT'],'VIEW')
    idx=['FRONT','TOP','RIGHT'].index(labels[0].split()[0])
    return reference(step,master,dict(parent=idx,source=digest(step)))


def dimension_clearance(doc,measures):
    """The strokes in dimension blocks are not ordinary modelspace LINE entities."""
    import shapely as sh
    sc=float(doc.header['$LTSCALE'])
    lines=[(e.dxf.handle,sh.LineString(poly(t)/sc))
           for e in doc.modelspace().query('DIMENSION')
           for t in e.get_geometry_block() if t.dxftype()=='LINE']
    for row in measures:
        if row['kind'] not in ('DIM','TEXT'):continue
        for rect in row.get('boxes',[row['box']]):
            text=sh.box(*(np.array(rect)/sc)).buffer(.14)
            require(not any(tag!=row['id'] and text.intersects(g) for tag,g in lines),'DIMENSION_STROKE_TEXT')


def parse_row(doc,measures,ctx,cat,page):
    unit=ctx['f'];model=doc.modelspace();idx=ctx['parent']
    sc=doc.header['$LTSCALE']*unit
    require(doc.units==(1 if unit>1 else 4) and sc>0,'UNITS')
    letters=[e for e in model.query('TEXT') if on(doc,e)]
    words=[e.dxf.text for e in letters]
    require('REV   1.6.2' in words and cat['profile']+'   /   '+page in words and
            any(t.startswith('SOURCE   '+cat['source'][:12].upper()) and t.endswith('/     '+ratio(round(sc,9))) for t in words),'REVISION')
    u,w,v=ctx['frame']
    a,b,n=[(u,v,-w),(u,w,v),(w,v,u)][idx]
    k=signed(n)[1];name=['FRONT','TOP','RIGHT'][idx]
    require(name+'   /   RIGHT '+signed(a)+'   UP '+signed(b) in words and 'BORE AXIS   '+k in words,'HANDEDNESS')
    require('AXIAL LIMITS   /   '+k+' MIN   /   '+('IN' if unit>1 else 'MM') in words,'AXIAL_DATUM')
    tables=[r['rows'] for r in measures if r['kind']=='TABLE']
    require(len(tables)==1,'SCHEDULE')
    table=tables[0];verify_table(doc,table)
    require(table[1]==['ID','SEG','D/W',k+'0',k+'1','H','V'],'COLUMN_HEADER')
    raw=ctx['ink']
    pts=np.vstack([np.array(t.coords) for t in raw['FACE']])
    org=np.array([144.,151.])*sc-(pts.max(0)+pts.min(0))/2
    for role,layer in [('FACE','V01'),('HID','V01-HID')]:
        found=[poly(e)*unit-org for e in model if e.dxf.layer==layer and on(doc,e)]
        pair_paths([np.array(t.coords) for t in raw.get(role,[])],found,'BORE_'+role)
    require(all(e.dxf.layer in ('V01','V01-HID') for e in model if e.dxf.layer.startswith('V')),'UNEXPECTED_PROJECTION')
    anchors={};features=[];pointers={};seen=set()
    for row in table[2:]:
        tag,stage,D,L,H,x,y=row
        require(re.fullmatch('[0-9]{2}',tag) and stage in cat['identities'] and stage not in seen,'STAGE')
        seen.add(stage)
        axis,pt,known=cat['identities'][stage]
        require(axis==k,'FEATURE_AXIS')
        for val,wanted in zip((D,L,H),known[2:5]):
            require(re.fullmatch(r'-?[0-9]+(?:[.,][0-9]{1,5})?',val) and
                    ('.' if cat['profile']=='DE-M' else ',') not in val,'FORMAT')
            require(abs(float(val.replace(',','.'))*unit-wanted)<unit*.0000051+.000002,'SEGMENT_VALUE')
        if tag in anchors:
            require(np.max(abs(anchors[tag]-pt))<.000001 and pointers[tag]==[x,y],'COAXIAL_STAGES')
        anchors[tag]=pt;pointers[tag]=[x,y]
        features.append(dict(tag=tag,stage=stage,axis=k,dia=float(known[2]),start=float(known[3]),end=float(known[4])))
    require(bool(anchors),'EMPTY_PAGE')
    labels=[e for e in letters if re.fullmatch('[0-9]{2}',e.dxf.text)]
    require(len(labels)==len(anchors) and {t.dxf.text for t in labels}==set(anchors),'LABEL_COUNT')
    text={e.dxf.text:np.array(e.dxf.insert)[:2]*unit/sc+[2.8,1.5] for e in labels}
    leaders=[poly(e)*unit/sc for e in model.query('LINE') if e.dxf.layer=='fine' and on(doc,e)]
    axes=[poly(e)*unit/sc for e in model.query('LINE') if e.dxf.layer in ('center','short_axis') and on(doc,e)]
    points={};index=[];lookup={};matrix=np.array([a,b])
    for tag,pt in anchors.items():
        z=matrix@pt+org;points[tag]=z
        links=[e for e in leaders if np.linalg.norm(e[0]-z/sc)<.0001]
        require(len(links)==1,'LEADER_ORIGIN')
        tip=links[0][1];L=text[tag]-z/sc;run=tip-z/sc
        require(np.linalg.norm(text[tag]-tip)<7 and np.linalg.norm(run)>1 and
                np.linalg.norm(run)<np.linalg.norm(L) and L@run>0 and
                abs(L[0]*run[1]-L[1]*run[0])<.0002,'INDEX_MOVED')
        lines=[p for p in axes if np.linalg.norm(p.mean(0)-z/sc)<.0001]
        require(len(lines)==2 and all(abs(np.linalg.norm(p[1]-p[0])-3.6)<.0001 for p in lines) and
                abs((lines[0][1]-lines[0][0])@(lines[1][1]-lines[1][0]))<.0001,'CENTRE')
        refs=[]
        for vec,code in zip((a,b),pointers[tag]):
            key=key_for(pt,k,vec);require(key in cat['expected'],'UNKNOWN_LOCATION')
            require(key not in lookup or lookup[key]==code,'AMBIGUOUS_LINK');lookup[key]=code
            refs.append(dict(axis=key[1],offset=float((pt-cat['low'])[ABC.index(key[1])]),owner=code))
        index.append(dict(tag=tag,point=(z/sc).tolist(),screen=text[tag].tolist(),locations=refs))
    require(len(axes)==len(points)*2,'EXTRA_CENTRE')
    observed=[];spans=[]
    require(all(on(doc,e) for e in model.query('DIMENSION')),'HIDDEN_DIM')
    for d in dims(doc,unit):
        j=d['axis'];vec=matrix[j];ix=int(np.argmax(abs(vec)))
        a1,a2=d['a'],d['b']
        ends=[(tag,goal,other) for goal,other in ((a1,a2),(a2,a1)) for tag,z in points.items()
              if np.linalg.norm(goal-z)<.00001]
        require(len(ends)==1,'WITNESS_NOT_CENTRE')
        tag,here,there=ends[0]
        pos=anchors[tag];key=key_for(pos,k,vec)
        require(np.min(np.linalg.norm(pts-(there-org),axis=1))<.0011,'EDGE_NOT_REAL')
        start=float((there[j]-org[j])*vec[ix]);stop=float(pos[ix])
        require(min(abs(cat['limits'][:,ix]-start))<.00001 and abs(abs(start-stop)-d['amount'])<.00001,'WRONG_ENDPOINT')
        spans.append(dict(id=page+'-'+d['handle'],page=page,view=name,body=cat['source'],feature='row-'+k,
                          axis=key[1],a=start,b=stop,role='location',stage='nominal',mm=d['amount']))
        observed.append(dict(key=key,tag=tag,axis=key[1],page=page,mm=d['amount'],value=d['shown'],
                points=[(here/sc).tolist(),(there/sc).tolist()],line=float(d['base'][1-j]/sc),screen_axis=j))
    return dict(page=page,view=name,axis=k,right=signed(matrix[0]),up=signed(matrix[1]),locations=observed,
                centres=index,stages=features,links=list(lookup.items()),spans=spans)


def coverage(cat,pages):
    owners=dict(cat['inherited']);stages=set();centres=set();native=[];count=0
    for p in pages:
        native.extend(p['spans'])
        for x in p['locations']:
            require(x['key'] not in owners,'DUPLICATE_LOCATION')
            owners[x['key']]=x['page']
        for row in p['stages']:
            require(row['stage'] not in stages,'STAGE_REPEATED');stages.add(row['stage'])
        for entry in p['centres']:
            require(entry['tag'] not in centres,'ID_REPEATED')
            centres.add(entry['tag'])
    require(set(cat['identities'])==stages and len(centres)==cat['count'],'INCOMPLETE_INVENTORY')
    require(set(owners)==cat['expected'],'MISSING_LOCATION')
    for p in pages:
        for key,link in p['links']:
            require(owners[key]==link,'WRONG_SHEET_LINK')
        count+=2*len(p['centres'])
    checked=ownership162.check(native) if native else dict(status='NO_NEW_SPANS')
    closed=[]
    for r in cat['prior']:
        require(owners[r['key']]!='B','UNSOLVED')
        closed.append(dict(r,owner=owners[r['key']]))
    return dict(centres=len(centres),stages=len(stages),inherited=len(cat['inherited']),new=len(native),
                links=count-len(native),ownership=checked,previous=closed)


def check(step,master,register,out,base=None):
    from audit157 import geometry
    cat=catalogue(step,master,register,base)
    # Reconstruct face scope from STEP even for archives lacking a stored census.
    if (out/'face-scope.json').is_file():
        require(read(out/'face-scope.json')==cat['face_scope'],'COVERAGE163_SCOPE_CHANGED')
    st=read(master/'status.json')
    require(st['status']=='NATIVE_REVIEW' and not st['approved'] and st['solids']==1,'MASTER_STATUS')
    trust(master/'1')
    geometry(step,master/'1/native',st['profile'],st['projection'],read(master/'route.json'))
    pages=[];printed=0;contexts={}
    dirs=sorted((p for p in out.iterdir() if p.name.isdigit() and p.is_dir()),key=lambda p:int(p.name))
    for i,folder in enumerate(dirs,1):
        require(str(i)==folder.name,'SEQUENCE')
        n=folder/'native';d=ezdxf.readfile(n/'readback.dxf')
        label=next(e.dxf.text for e in d.modelspace().query('TEXT') if '/   RIGHT ' in e.dxf.text)
        if label not in contexts:contexts[label]=get_context(step,master,d)
        row=parse_row(d,read(n/'measured.json'),contexts[label],cat,str(i).zfill(2))
        dimension_clearance(d,read(n/'measured.json'))
        trust(folder);report=check_page(n,read(folder/'proof.json'),True)
        require(not analyze(folder)['flags'],'PAPER')
        printed+=report['plot']['visible_samples']
        pages.append(row)
    summary=coverage(cat,pages)
    return dict(status='REVIEW',approved=False,profile=cat['profile'],source=cat['source'],
                printed=printed,pages=pages,summary=summary)
