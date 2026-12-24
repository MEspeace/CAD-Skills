"""Required preflight. No model or CAD engine is imported at module load."""
from pathlib import Path
import argparse,json,hashlib,math,os,re

REF=Path(__file__).resolve().parents[1]/'references'
def read(p):return json.loads(Path(p).read_text('utf-8-sig'),object_pairs_hook=unique)
def unique(items):
    out={}
    for k,v in items:
        require(k not in out,'DUPLICATE_KEY '+k)
        out[k]=v
    return out
def require(q,why):
    if not q:raise ValueError('START171_'+why)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False).encode('utf8')
def hashval(x):return hashlib.sha256(canonical(x)).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):
    with Path(p).open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,indent=1,allow_nan=False)
def literal(s,blank=False):
    require(type(s)==str and (blank or bool(s)) and s==s.strip() and (not s or s.isprintable())
            and not any(a in s for a in ('%%','%<','\\','{','}')),'TEXT '+str(s)[:28])
    return s
def positive(x):return type(x) in (float,int) and math.isfinite(x) and x>0

def font_check(names,values,folder):
    from fontTools.ttLib import TTFont
    result={}
    for name in set(names):
        require(Path(name).name==name,'FONT_NAME')
        file=folder/name
        require(file.is_file(),'FONT_UNAVAILABLE '+name)
        font=TTFont(str(file),fontNumber=0)
        try:
            cmap=font.getBestCmap()
            missing=sorted({x for s in values[name] for x in s if ord(x) not in cmap})
            require(not missing,'MISSING_GLYPH '+''.join(missing))
            result[name]=sha(file)
        finally:font.close()
    return result

def styles(cfg,preset):
    heavy,thin=preset['weights']
    out={}
    for layer,(weight,lt) in cfg['layers'].items():
        pattern=[x*thin/100 for x in cfg['patterns_in_thin_widths'][lt]]
        out[layer]=dict(color=7,lineweight=heavy if weight=='thick' else thin,linetype=lt,pattern=pattern)
    return out

def fields(task,role):
    s=task[role];a=task['projection']
    return dict(NAME=literal(s['name']),NUMBER=literal(s['number']),REV=literal(task['revision']),
        SCALE=s['scale'],UNIT=task['unit'].upper(),FORMAT=s['paper'],PROFILE=task['profile'],VIEW=a.upper(),
        MATERIAL=literal(s.get('material',''),True),MASS=literal(s.get('mass',''),True),
        ORG=literal(task['organization']),PAGE='1/1',STATUS='REVIEW',TYPE=role.upper(),
        DESIGNED='',CHECKED='',APPROVED='',DATE='')

def resolve_sheet(cfg,task,role,reg,texts):
    """Same sheet, units, styles and identity decisions for standalone and paired requests."""
    template=cfg['templates'][role];s=task[role];unit=task['unit']
    keys={'paper','orientation','name','number','scale','template'}
    if role=='assembly':keys.add('bom')
    require(keys<=set(s)<=keys|{'mass','material'},'SHEET_KEYS '+role)
    require(s['template']==template['title'],'TEMPLATE_ROLE')
    fmt=s['paper'];portrait=s['orientation']=='portrait'
    require(fmt in cfg['sizes_mm'] and s['orientation'] in ('portrait','landscape'),'PAPER')
    w,h=cfg['sizes_mm'][fmt]
    if portrait:w,h=h,w
    big=fmt in ('A0','A1');preset=cfg['presets']['large' if big else 'small']
    if task['binding']=='left':
        side=(5 if fmt in ('A3','A4') else 10) if reg['margin_policy']=='CN' else 10
        margin=[25 if reg['margin_policy']=='CN' else 20,side,side,side]
    else:margin=[20 if big else 10]*4
    require(isinstance(s['scale'],str) and re.fullmatch(r'[1-9]\d{0,2}:[1-9]\d{0,2}',s['scale']),'SCALE')
    a,b=map(int,s['scale'].split(':'));u=25.4 if unit=='in' else 1.
    info=fields(task,role)
    require(set(info)==set(template['fields']+template['signatures']),'TITLE_FIELDS')
    texts[reg['font']].extend(info.values())
    return dict(role=role,paper_mm=[w,h],margin=margin,title=info,preset=preset,template=template,
        styles=styles(cfg,preset),factor=u,ratio=a/b,paper_factor=b/(a*u),precision=cfg['dimensions']['decimal_places'][unit])

def standalone(task,font_dir=None):
    """Resolve a general sheet set before choosing a geometry adapter; never assumes a fixture."""
    cfg=read(REF/'startup171.json');key=task['profile']
    allowed={'profile','revision','organization','edition_basis','sheets','source_id','projection','unit','binding'}
    require(set(task)==allowed and key in cfg['regional'],'PROJECT_FIELDS')
    literal(task['source_id']);literal(task['edition_basis'])
    require(task['unit'] in cfg['dimensions']['linear_units'] and task['projection'] in ('first','third') and
            task['binding'] in ('left','none'),'PROJECT_BASIS')
    reg=cfg['regional'][key];fontnames={reg['font'],reg['caption']}
    texts={x:['0123456789-+()/., ABCDEFGHIJKLMNOPQRSTUVWXYZ'] for x in fontnames}
    require(type(task['sheets'])==list and task['sheets'],'EMPTY_SET')
    numbers={};pages={};parts={}
    for spec in task['sheets']:
        item=dict(spec);role=item.pop('role')
        require(role in cfg['templates'],'SHEET_ROLE')
        number=literal(item['number'])
        index=item.pop('index',1);total=item.pop('total',1)
        require(type(index)==type(total)==int and 1<=index<=total<=999,'SHEET_INDEX')
        item.setdefault('template',cfg['templates'][role]['title'])
        spans=item.pop('chain_mm',None)
        if spans is not None:
            from chain171 import verify
            require(type(spans)==list and spans,'EMPTY_EXPLICIT_CHAIN')
            verify(max(x['hi'] for x in spans),spans,[dict(x,value=x['hi']-x['lo']) for x in spans])
        basis=literal(item.pop('dimension_basis'))
        if role=='assembly':
            from bom171 import _check_parts
            rows=item['bom']
            require(isinstance(rows,list) and rows,'BOM_REQUIRED')
            _check_parts(rows,sum(len(v['bodies']) for v in rows))
            for row in rows:
                texts[reg['font']].extend([row['number'],row['name'],row['material']])
                parts.setdefault(row['number'],row['name'])
                require(parts[row['number']]==row['name'] and row['number']!=number,'BOM_NAME_OR_NUMBER')
        resolved=resolve_sheet(cfg,{**task,role:item},role,reg,texts)
        resolved['title']['PAGE']=f'{index}/{total}'
        resolved.update(chain_mm=spans,dimension_basis=basis,bom=item.get('bom',[]))
        pages.setdefault(number,[])
        numbers.setdefault(number,(role,item['name'],total))
        require(numbers[number]==(role,item['name'],total),'PAGE_IDENTITY_CHANGED')
        pages[number].append(resolved)
    for number,rows in pages.items():
        role,name,total=numbers[number]
        require(name==parts.get(number,name) and sorted(p['title']['PAGE'] for p in rows)==
                sorted(f'{j+1}/{total}' for j in range(total)),'PAGE_OR_NAME_MISMATCH')
    font_dir=Path(font_dir or os.getenv('CAD171_FONTS',str(Path(os.getenv('WINDIR','C:/Windows'))/'Fonts')))
    fonts=font_check(fontnames,texts,font_dir)
    return dict(status='CONFIGURED',schema=cfg['schema'],approved=False,task_hash=hashval(task),
        source_id=task['source_id'],preset_hash=sha(REF/'startup171.json'),card_sha256=sha(REF/reg['card']),
        regional=reg,dimensions=cfg['dimensions'],sheets=pages,fonts=fonts,scope='PRE_GEOMETRY_ONLY')


def prepare(task,font_dir=None):
    if 'sheets' in task:return standalone(task,font_dir)
    cfg=read(REF/'startup171.json')
    need=set(cfg['required'])|{'brief','assembly_mm','spans','edition_basis'}
    require(type(task)==dict and set(task)==need,'REQUIRED_OR_UNKNOWN_FIELDS')
    key=task['profile'];unit=task['unit']
    require(key in cfg['regional'] and task['projection'] in ('first','third'),'PROFILE_OR_PROJECTION')
    require(unit in cfg['dimensions']['linear_units'] and task['binding'] in ('left','none'),'UNIT_BINDING')
    literal(task['edition_basis']);require(isinstance(task['brief'],str) and task['brief'].strip(),'BRIEF')
    reg=cfg['regional'][key];card=REF/reg['card']
    require(card.is_file(),'CARD')
    font_dir=Path(font_dir or os.getenv('CAD171_FONTS',str(Path(os.getenv('WINDIR','C:/Windows'))/'Fonts')))
    fontnames={reg['font'],reg['caption']};texts={x:['0123456789-+()/., ABCDEFGHIJKLMNOPQRSTUVWXYZ'] for x in fontnames}
    sheets={}
    for role,template in cfg['templates'].items():
        s=task[role]
        sheets[role]=resolve_sheet(cfg,task,role,reg,texts)
    require(task['part']['number']!=task['assembly']['number'],'SAME_NUMBER')
    entries=task['assembly']['bom'];ids=[];occurrences=[]
    require(type(entries)==list and entries,'EMPTY_BOM')
    for i,line in enumerate(entries,1):
        require(set(line)=={'item','number','name','material','bodies'} and type(line['item'])==int and line['item']==i,'BOM_SCHEMA')
        ids.append(literal(line['number']))
        texts[reg['font']].extend([line['number'],literal(line['name']),literal(line['material'],True)])
        require(type(line['bodies'])==list and line['bodies'] and all(type(x)==int and x>0 for x in line['bodies']),'OCCURRENCE')
        occurrences.extend(line['bodies'])
    require(sorted(occurrences)==list(range(1,len(occurrences)+1)) and len(ids)==len(set(ids)) and task['assembly']['number'] not in ids,'OCCURRENCE_OR_ID')
    require(all(entries[0][k]==task['part'].get(k,'') for k in ['number','name','material']) and entries[0]['bodies']==[1],'BOM_PART_MISMATCH')
    am=task['assembly_mm']
    require(set(am)=={'seats','pin_d','head_d','head_height','sleeve_height','sleeve_d'} and
            all(positive(x) for k,x in am.items() if k!='seats') and am['pin_d']<am['head_d']<am['sleeve_d'],'ATTACHMENT_GEOMETRY')
    require(len(am['seats'])>0 and all(len(pair)==2 and all(positive(x) for x in pair) for pair in am['seats'])
            and len(occurrences)==1+2*len(am['seats']),'SEATS')
    spans=task['spans'];require(type(spans)==list and spans,'CHAIN_REQUIRED')
    from chain171 import verify
    verify(max(s['hi'] for s in spans),spans,[dict(s,value=s['hi']-s['lo']) for s in spans])
    fonts=font_check(fontnames,texts,font_dir)
    return dict(schema=cfg['schema'],task_hash=hashval(task),preset_hash=sha(REF/'startup171.json'),
        card_sha256=sha(card),regional=reg,fonts=fonts,dimensions=cfg['dimensions'],sheets=sheets,
        sources=dict(explicit='task.json',preset='references/startup171.json',regional=reg['card']),
        status='CONFIGURED',approved=False)

def freeze(task,folder,font_dir=None):
    cfg=prepare(task,font_dir);folder=Path(folder)
    write(folder/'task.json',task);write(folder/'startup.lock.json',cfg)
    return cfg

def check(task,folder,font_dir=None):
    cfg=prepare(task,font_dir)
    require(canonical(read(folder/'task.json'))==canonical(task),'TASK_CHANGED')
    require(canonical(read(folder/'startup.lock.json'))==canonical(cfg),'LOCK_CHANGED')
    return cfg

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('task',type=Path)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--fonts',type=Path)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    print(freeze(read(args.task),args.out,args.fonts)['status'])
