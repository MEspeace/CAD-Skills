"""Portable CAD project preflight. Uses only the Python standard library."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import argparse, json, re, sys
BASE=Path(__file__).resolve().parent.parent
CARDS=json.loads((BASE/'references/profiles.json').read_text('utf8'))
MM={u:Decimal(v) for u,v in {'mm':'1','cm':'10','m':'1000','in':'25.4','ft':'304.8'}.items()}
def unique_pairs(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError('duplicate JSON key '+k)
        obj[k]=v
    return obj
def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'),object_pairs_hook=unique_pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError('invalid number '+x)))
def decimal(raw,sep='.'):
    if sep not in ('.',',') or not re.fullmatch(r'[+-]?\d+(?:'+re.escape(sep)+r'\d+)?',str(raw)):
        raise ValueError('invalid numeric field')
    return Decimal(str(raw).replace(sep,'.'))
def empty(v):
    return not isinstance(v,str) or v.strip().casefold() in ('','?','unknown','tbd','待定','待核','未提供','待确认')
def inspect(p,job=None):
    if not isinstance(p,dict):raise ValueError('expected project object')
    code=p.get('profile','UNSET')
    if not isinstance(code,str) or code not in (*CARDS,'CUSTOM','UNSET'):
        raise ValueError('unknown profile, choose a listed code, CUSTOM or UNSET')
    spec=CARDS.get(code,{})
    errors=[];todo=[]
    unit=p.get('unit')
    out=p.get('output_unit',unit)
    if not isinstance(unit,str) or unit not in MM:errors.append('INPUT_UNIT')
    if not isinstance(out,str) or out not in MM:errors.append('OUTPUT_UNIT')
    scale=p.get('scale')
    cn=None
    if code=='CN-M':
        from cn_mechanical import ratio,rule_check,job_check
        if not ratio(scale):errors.append('SCALE')
    elif not isinstance(scale,str) or not re.fullmatch('[1-9][0-9]{0,5}:[1-9][0-9]{0,5}',scale):
        errors.append('SCALE')
    if code=='UNSET':todo.append('SELECT_BASIS')
    required=['purpose']+(['basis'] if code=='CUSTOM' else (['template']+spec.get('fields',[]) if spec else []))
    for key in required:
        if empty(p.get(key)):todo.append('MISSING:'+key)
    if spec.get('hold'):todo.append('REVIEW_EDITION:'+spec['hold'])
    declared=p.get('standards',[])
    if not isinstance(declared,list) or any(empty(a) for a in declared):
        errors.append('STANDARD_LIST');declared=[]
    if spec and code!='CN-M':
        for a in spec['standards']:
            if a not in declared:todo.append('CHECK_SOURCE:'+a)
        for a in declared:
            if a not in spec['standards']:todo.append('VERIFY_EDITION:'+a)
    domain=spec.get('discipline')
    if domain=='M':
        if p.get('view_scope','multi') not in ('multi','single'):errors.append('VIEW_SCOPE')
        if p.get('view_scope')!='single' or 'projection' in p or 'left_view' in p:
            proj=p.get('projection')
            if proj is None and 'left_view' not in p:todo.append('CONFIRM_PROJECTION')
            elif proj not in ('first','third') or ('left_view' in p and p['left_view']!=('right' if proj=='first' else 'left')):
                errors.append('PROJECTION')
            elif p.get('view_scope')!='single' and 'left_view' not in p:todo.append('CHECK_LEFT_VIEW_IF_PRESENT')
        if 'grid' in p or 'storey' in p:errors.append('MIXED_DISCIPLINE')
    if domain=='A':
        if any(k in p for k in ('projection','left_view','bore','pcd')):errors.append('MIXED_DISCIPLINE')
        if isinstance(p.get('grid'),str):
            axes=[a.strip().casefold() for a in p['grid'].split(',')]
            if not all(axes) or len(axes)!=len(set(axes)):errors.append('GRID')
    if code=='CN-M':
        try:
            cn=rule_check(p,declared,spec['standards'],errors,todo)
            if job is not None and not errors:
                job_check(job,dict(cn=cn,errors=errors,review=todo),float(MM[unit]))
        except (KeyError,TypeError,ValueError,ArithmeticError) as ex:
            errors.append(str(ex) if str(ex).startswith('CN_') else 'CN_INPUT:'+str(ex))
    if p.get('decimal_mark','.') not in ('.',','):errors.append('DECIMAL_MARK')
    if 'dimension_text' in p:
        try:
            if decimal(p['dimension_text'],p.get('decimal_mark','.'))!=decimal(p.get('measured')):
                errors.append('DIMENSION_MISMATCH')
        except (ValueError,InvalidOperation):errors.append('DIMENSION_FORMAT')
    if 'elevation_value' in p or 'elevation_mm' in p:
        try:
            if decimal(p['elevation_value'])*MM[p['elevation_unit']]!=decimal(p['elevation_mm']):
                errors.append('ELEVATION_MISMATCH')
        except (ValueError,KeyError,TypeError,InvalidOperation):errors.append('ELEVATION_INPUT')
    if any(k in p for k in ('plugin','legacy_gb','model')):todo.append('UNUSED_LEGACY_FIELDS')
    if not isinstance(p.get('unresolved',[]),list):errors.append('UNRESOLVED_LIST')
    else:
        for v in p.get('unresolved',[]):todo.append('OPEN:'+str(v))
    result=dict(profile=code,unit=unit,output_unit=out,scale=scale,errors=errors,review=todo,
                status='BLOCKED' if errors else 'REVIEW' if todo else 'PRECHECK_ONLY',
                scope='input fields and specified drawing constraints' if cn and job is not None else 'input fields only',certified=False)
    if cn:result['cn']=cn
    return result
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('input',nargs='?',help='project/job JSON path or profile code')
    ap.add_argument('--lang',choices=['zh','en'],default='zh',help='Language for a profile lookup / 规则卡语言')
    a=ap.parse_args()
    if not a.input:data={'profiles':list(CARDS),'other':['CUSTOM','UNSET']}
    elif a.input in CARDS:
        code=a.input
        data=dict(CARDS[code])
        if a.lang=='en':
            for field in ('title','hold','reference'):data[field]=data[field+'_en']
            data['instructions']='Review '+data['reference']+' against the approved project basis. Resolve open items before issue.'
        data['language']=a.lang
    else:
        doc=load(a.input)
        if not isinstance(doc,dict):raise ValueError('object required')
        data=inspect(doc.get('project',doc),doc if 'entities' in doc else None)
        if a.lang=='en':
            hold=CARDS.get(data.get('profile'),{}).get('hold_en')
            if hold:
                data['review']=['REVIEW_EDITION:'+hold if v.startswith('REVIEW_EDITION:') else v for v in data['review']]
    print(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False))
    return 1 if data.get('errors') else 2 if data.get('review') else 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError) as exc:sys.exit(str(exc))
