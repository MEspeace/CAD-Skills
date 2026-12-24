"""Read the actual saved AutoCAD coordinates, not the CAD job description."""
from collections import defaultdict
from pathlib import Path
import re
import numpy as np, shapely as sh,ezdxf
from native14 import digest,read
from sizecheck157 import _limits,_source,verify_table
from sizecheck159 import _register
from oracle156 import _solid
from audit156 import on,poly
from verify159 import reference
from draft_check import check_page
from legibility157 import analyze


def valid(test,msg):
    if not test:raise ValueError('STATION160_'+msg)


def basis(step,book):
    """The STEP provides the authoritative set and absolute placement of stages."""
    valid(book['sha256']==digest(step),'SOURCE')
    _register(step,book)
    low=_limits(_solid(str(step)))[0];_,_,raw,_=_source(step)
    stages={}
    left=set(range(len(raw)))
    for q in book['features']:
        k=q['axis'];name=q['id']
        if q['kind']=='chain':
            for j,item in enumerate(q['segments'],1):
                entries=[i for i in left if raw[i][0]==k+q['role'] and
                    np.max(np.abs(raw[i][1][:5]-[*q['uv'],item['dia'],item['start'],item['end']]))<.000005]
                valid(len(entries)==1,'AMBIGUOUS_'+name)
                i=entries[0];left.remove(i)
                stages[k,name+'-'+str(j),q['role']]=raw[i][1]
        if q['kind']=='slot':
            idx='XYZ'.index(k)
            for letter,centre in zip('AB',q['centres']):
                v=np.array(centre)-np.delete(low,idx)
                stages[k,name,'S'+letter]=np.array([*v,q['values'][0],q['start']-low[idx],q['end']-low[idx],q['end']-q['start']])
    valid(not left,'UNMAPPED_CYLINDERS')
    return low,stages


def match_rows(rows,known,unit,locale,key,seen):
    tags=defaultdict(list);axis='XYZ'.index(key)
    for row in rows:
        valid(len(row)==9 and re.fullmatch('[0-9]{2}',row[0]),'FIELDS')
        tag,name,role=row[:3]
        iid=(key,name,role)
        valid(iid in known,'INVENTED_'+name)
        valid(iid not in seen,'DUPLICATE_'+name)
        seen.add(iid)
        data=[]
        for v in row[3:]:
            valid(re.fullmatch(r'-?[0-9]+(?:[.,][0-9]{1,5})?',v) and ('.' if locale=='DE-M' else ',') not in v,'FORMAT')
            data.append(float(v.replace(',','.'))*unit)
        error=np.abs(known[iid]-data)
        valid(max(error)<unit*.0000051+.000002,'COORD_'+name+'_'+str(int(error.argmax())))
        valid(abs(data[4]-data[3]-data[5])<=unit*.0000151,'CHAIN_'+name)
        tags[tag].append(known[iid][:2])
    valid(sorted(tags)==[str(i+1).zfill(2) for i in range(len(tags))],'TAG_ORDER')
    for tag,pts in tags.items():
        valid(np.max(np.ptp(np.array(pts),axis=0))<.000004,'TAG_GROUP_'+tag)
    return tags


def read_map(step,src,ctx,mapdoc,tab,known,low,seen):
    f=ctx['f'];sc=mapdoc.header['$LTSCALE']*f
    valid(mapdoc.units==(1 if f>1 else 4),'UNITS')
    visible=[e for e in mapdoc.modelspace() if on(mapdoc,e)]
    labels=[e for e in visible if e.dxftype()=='TEXT']
    words=[e.dxf.text for e in labels]
    valid('REV   1.6.0' in words and any(t.startswith('SOURCE   '+ctx['sha'][:12].upper()) for t in words),'REVISION')
    keys=[v[5] for v in words if v.startswith('AXIS ')]
    valid(len(keys)==1 and keys[0] in 'XYZ','AXIS')
    k=keys[0];idx='XYZ'.index(k)
    names=[v for v in 'XYZ' if v!=k]
    valid(tab[1]==['NO','REF','K',*names,'D/W',k+'0',k+'1','SPAN'],'HEADER')
    tags=match_rows(tab[2:],known,f,ctx['profile'],k,seen)
    u,w,v=ctx['frame']
    X,Y,N=[(u,v,-w),(u,w,v),(w,v,u)][ctx['parent']]
    orient=lambda a:('+' if a.sum()>0 else '-')+'XYZ'[np.argmax(abs(a))]
    label=['FRONT','TOP','RIGHT'][ctx['parent']]
    valid(abs(N[idx])>.999 and label+'    /    RIGHT '+orient(X)+'    UP '+orient(Y) in words,'SCREEN')
    master=ctx['ink']
    points=np.vstack([np.array(p.coords) for p in master['FACE']])
    org=np.array([112.,163.])*sc-(points.min(0)+points.max(0))/2
    for name,role in [('V01','FACE'),('V01-HID','HID')]:
        obs=[sh.LineString(poly(e)*f-org) for e in visible if e.dxf.layer==name]
        # A full station panel is a translation of a complete view, not a
        # crop. Compare individual paths one-to-one to retain multiplicity.
        from draft_check import pair_paths
        pair_paths([np.array(x.coords) for x in master.get(role,[])],
                   [np.array(x.coords) for x in obs],'COORD_MAP_'+role)
    txt={e.dxf.text:np.array(e.dxf.insert)[:2]*f/sc+[2.8,1.5] for e in labels if re.fullmatch('[0-9]{2}',e.dxf.text)}
    valid(set(txt)==set(tags),'LABELS')
    led=[poly(e)*f/sc for e in visible if e.dxftype()=='LINE' and e.dxf.layer=='fine']
    axes=[poly(e)*f/sc for e in visible if e.dxftype()=='LINE' and e.dxf.layer in ('center','short_axis')]
    spans=[]
    for tag,pts in tags.items():
        xyz=low.copy()
        xyz[[i for i in range(3) if i!=idx]]+=pts[0]
        point=(np.array([X@xyz,Y@xyz])+org)/sc
        hits=[p for p in led if np.linalg.norm(p[0]-point)<.00015]
        valid(len(hits)==1,'LEADER_'+tag)
        end=hits[0][1];seg=sh.LineString([point,txt[tag]])
        valid(seg.distance(sh.Point(end))<.0002 and np.linalg.norm(end-txt[tag])<7.,'LETTER_'+tag)
        valid(not any(seg.intersects(other) for other in spans),'LEADER_CROSS')
        spans.append(seg)
        marks=[p for p in axes if np.linalg.norm(p.mean(0)-point)<.00015]
        valid(len(marks)==2 and np.abs(np.cross(np.r_[marks[0][1]-marks[0][0],0],np.r_[marks[1][1]-marks[1][0],0])[2])>10.,'CENTRE_'+tag)
    return len(tags)


def check(step,src,reg,folders):
    low,known=basis(step,read(reg));seen=set();notes=[]
    for page in folders:
        n=page/'native';ck=read(page/'checks.json')
        for suffix,file in [('dwg','sheet.dwg'),('readback','readback.dxf'),('pdf','sheet.pdf')]:
            valid(digest(n/file)==ck[suffix+'_hash'],'EDITED')
        doc=ezdxf.readfile(n/'readback.dxf')
        all_words=[e.dxf.text.split(' ')[0] for e in doc.modelspace().query('TEXT') if '    /    RIGHT ' in e.dxf.text]
        valid(len(all_words)==1,'VIEW')
        ctx=reference(step,src,dict(parent=['FRONT','TOP','RIGHT'].index(all_words[0]),source=digest(step)))
        tab=[q['rows'] for q in read(n/'measured.json') if q['kind']=='TABLE']
        valid(len(tab)==1,'TABLE')
        verify_table(doc,tab[0])
        count=read_map(step,src,ctx,doc,tab[0],known,low,seen)
        check_page(n,read(page/'proof.json'),True)
        valid(not analyze(page)['flags'],'PAPER')
        notes.append(dict(centres=count,stations=len(tab[0])-2))
    valid(set(known)==seen,'MISSING_'+str(sorted(set(known)-seen))[:160])
    return dict(status='REVIEW',approved=False,pages=notes,stations=len(seen),centres=sum(t['centres'] for t in notes))
