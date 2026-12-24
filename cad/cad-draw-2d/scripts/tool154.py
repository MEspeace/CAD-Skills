"""Filter a supplied axial tool list against final geometry. No feeds, speeds or machine control."""
from pathlib import Path
import argparse,math,itertools
import numpy as np
from native14 import digest,read
from draft_sources import require
from draft153 import save
from derive14 import load
from route154 import process
from probe153 import gauge

def validate(lib):
    require(lib.get('unit')=='mm' and lib.get('source') and lib.get('tools'),'TOOL_LIST')
    require(len(set(t['id'] for t in lib['tools']))==len(lib['tools']),'AMBIGUOUS_TOOL_ID')
    for t in lib['tools']:
        require(all(type(t[k]) in (int,float) and math.isfinite(t[k]) and t[k]>0 for k in
            ('diameter','cut_length','stickout','shank_d','holder_d','holder_length','clearance')),'TOOL_DIMENSIONS')
        require(t['stickout']>=t['cut_length'] and t['holder_d']>=t['shank_d'] and t['actions'],'INVALID_HOLDER')

def obstruction(body,k,c,d,point,sign,bound):
    if (point-bound)*sign>=0:return None
    a,b=sorted((float(point),float(bound)))
    if b-a<=1.e-6:return None
    s=gauge(body,k,c,d,a,b)
    return s if s['obstructions_mm'] else None

def evaluate(job,c,t,side,body,ext):
    k='XYZ'.index(job['axis']);sign=1 if side[-1]=='+' else -1
    point=job['lo_mm'] if sign>0 else job['hi_mm']
    bound=ext[1,k]+.5 if sign>0 else ext[0,k]-.5
    why=[]
    if side not in job['entry']:why.append('BLOCKED')
    if abs(t['diameter']-job['d_mm'])>.00001:why.append('DIAMETER')
    if t['cut_length']+1.e-6<job['hi_mm']-job['lo_mm']:why.append('CUT LENGTH')
    if job['action'] not in t['actions'] or job['action'] in ['INTERRUPTED','HOLD','NO AXIAL']:why.append('OPERATION')
    if not job['sequence']:why.append('PREDECESSOR')
    collisions={}
    if not why:
        for name,off,diam in [('SHANK',t['cut_length'],t['shank_d']),('HOLDER',t['stickout'],t['holder_d'])]:
            if name=='SHANK' and t['stickout']==t['cut_length']:continue
            hit=obstruction(body,k,c,diam+2*t['clearance'],point+sign*off,sign,bound)
            if hit:collisions[name]=hit;why.append(name)
    return dict(tool=t['id'],side=side,rejected=why,collisions=collisions)

def screen(r,lib,body,ext):
    validate(lib)
    centre={g['key']:g['centre'] for g in r['gauges']}
    records=[]
    for t in r['process']['jobs']:
        options=[evaluate(t,centre[t['group']],c,side,body,ext) for c in lib['tools'] for side in t['entry']
                 if abs(c['diameter']-t['d_mm'])<.00001]
        eligible=[o for o in options if not o['rejected']]
        records.append(dict(id=t['id'],trials=options,candidates=eligible,
            state='REVIEW CANDIDATE' if eligible else 'NO ACCESS' if not t['entry'] else 'NO LISTED SIZE' if not options else 'HOLD',release=False))
    return dict(source=lib['source'],basis='finished solid; stock, cutting tip, fixtures, dynamics and machine limits not checked',
            decisions=records,approved=False)

def run(part,directory,library,out):
    source=read(directory/'source.json')
    r=read(directory/'register.json')
    require(source['sha256']==digest(part) and r['kind']=='part','SOURCE_REVISION')
    lib=read(library)
    from witness151 import section_evidence
    from probe153 import axial
    from draft_sources import machine
    _,meta=machine(part)
    from machining151 import register
    from process152 import classify
    source_plan=r['process']
    r=register(part,meta);body,parts=load(part)
    seal=dict(segments=section_evidence(part,r))
    r['forms']=classify(body,r,seal['segments'])
    r['gauges']=axial(part,r,meta)
    r['process']=process(r,seal)
    require(r['process']==source_plan,'PLAN_CHANGED')
    result=screen(r,lib,parts[0],np.array(meta['box']))
    result.update(source_sha256=digest(part),library_sha256=digest(library))
    save(out,result)
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ['part','directory','library','out']:cli.add_argument(key,type=Path)
    a=cli.parse_args();run(a.part,a.directory,a.library,a.out)
