"""Decimal dimensions created by this kit only. Never strip arbitrary MTEXT."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re

def block_texts(dimension):
    block=dimension.get_geometry_block()
    if block is None:return []
    return [e.dxf.text for e in block if e.dxftype() in ('TEXT','MTEXT')]

def matches(values, measure, precision, separator='.', prefix='', diameter=False, suppress_leading=False):
    """Only one displayed number, with its exact expected prefix, unit and precision."""
    if not isinstance(values,list) or len(values)!=1 or not isinstance(values[0],str):return False
    if separator not in ('.',',') or type(precision)!=int or not 0<=precision<=8:return False
    if type(measure) not in (int,float) or not math.isfinite(measure) or measure<0:return False
    text=values[0].strip()
    if not text.startswith(prefix):return False
    text=text[len(prefix):]
    if diameter:
        token=re.match(r'(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8)|[⌀Ø∅]',text)
        if not token:return False
        text=text[token.end():]
    # The renderer can legitimately omit 0 before the decimal mark (DIMZIN bit 4).
    if suppress_leading and text.startswith(separator):text='0'+text
    # No unsupported fields, scale commands, stacked fractions, tolerances or extra rows.
    if not re.fullmatch(r'[0-9]+(?:'+re.escape(separator)+r'[0-9]+)?',text):return False
    if separator in text and len(text.split(separator)[1])>precision:return False
    try:
        visible=Decimal(text.replace(separator,'.'))
        expected=Decimal(str(measure)).quantize(Decimal(1).scaleb(-precision),rounding=ROUND_HALF_UP)
    except InvalidOperation:return False
    return expected==visible

def check_style(dim,precision,separator='.'):
    style=dim.override()
    checks={'dimlfac':1,'dimdec':precision,'dimdsep':ord(separator),'dimlunit':2}
    return (all(style.get(k)==v for k,v in checks.items())
            and not any(style.get(k) for k in ('dimalt','dimrnd','dimtol','dimlim'))
            and style.get('dimpost') in ('','<>',None))

def _same_number(a,b):
    return type(a) in (int,float) and type(b) in (int,float) and math.isclose(a,b,rel_tol=0,abs_tol=1.e-6)

def native_dimensions(expected,src,dst,rows):
    """Bind the expected CAD2D ID to its reopened DWG handle. Never sort values."""
    wanted=expected.get('dimension_by_id')
    if wanted is None: # legacy 1.4 orders are size0=width, size1=height
        wanted={'size'+str(j):v for j,v in enumerate(expected['dimensions'])}
    prec=expected.get('project',{}).get('decimals',2)
    errors=[];index={}
    for r in rows:
        key=r['id'].upper()
        if key in index:errors.append('DUPLICATE_DIM_HANDLE:'+key)
        index[key]=r
    if set(wanted)!={name for name,e in src.items() if e.dxftype()=='DIMENSION'}:errors.append('DIM_BASELINE')
    for key,nominal in wanted.items():
        dim=dst.get(key)
        if dim is None or dim.dxftype()!='DIMENSION':
            errors.append('DIM_MISSING:'+key);continue
        r=index.pop(dim.dxf.handle.upper(),None)
        if not r:
            errors.append('DIM_BINDING:'+key);continue
        if not _same_number(nominal,r.get('measure')) or not _same_number(nominal,float(dim.get_measurement())):
            errors.append('DIM_VALUE:'+key)
        if not check_style(dim,prec):errors.append('DISPLAY_STYLE:'+key)
        drop=bool((dim.override().get('dimzin') or 0)&4)
        if len(r.get('boxes',[]))!=1 or not matches(r.get('values'),nominal,prec,suppress_leading=drop):
            errors.append('DIM_TEXT:'+key)
        if not matches(block_texts(dim),nominal,prec,suppress_leading=drop):
            errors.append('DIM_BLOCK_TEXT:'+key)
    if index:errors.append('UNBOUND_DIMENSION')
    return errors
