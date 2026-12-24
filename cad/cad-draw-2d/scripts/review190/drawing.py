"""Unordered native inventory, printed dimensions, geometry signatures, revision deltas."""
import math,re,hashlib
from collections import Counter,defaultdict
import numpy as np
import ezdxf
from ezdxf import bbox
from engtokens.units import quantity
from .ledger import read,plain,digest,require
FAC={1:25.4,2:304.8,4:1.,5:10.,6:1000.}
CODE={1:'in',2:'ft',4:'mm',5:'cm',6:'m'}
def shape(e):
    """Path geometry for signatures. Never use the display mesh as a CAD editing primitive."""
    t=e.dxftype();a=e.dxf;coords=None
    if t=='LINE':coords=[list(a.start),list(a.end)]
    if t=='LWPOLYLINE' and not e.closed and not e.has_arc and not e.has_width:
        coords=[[*p,float(a.elevation)] for p in e.get_points('xy')]
    if not coords:return None
    line=tuple(tuple(round(float(x),8) for x in p) for p in coords)
    return min(line,line[::-1])
def style(e):
    d=e.dxf
    return [d.layer,d.get('color',256),d.get('linetype','BYLAYER').upper(),d.get('lineweight',-1),d.get('invisible',0)]
def signature(e):
    t=e.dxftype();d=e.dxf;pts=shape(e)
    if pts is not None:return digest([t,style(e),pts])
    try:
        from ezdxf.lldxf.tagwriter import TagCollector
        tags=TagCollector.dxftags(e)
        data=[(code,round(v,8) if type(v)==float else str(v)) for code,v in tags if code not in (5,330,360)]
    except Exception:data=sorted((k,str(v)) for k,v in d.all_existing_dxf_attribs().items() if k not in ('handle','owner'))
    if t=='DIMENSION' and re.fullmatch(r'\*D\d+',d.get('geometry','')):
        # A DWG save renumbers anonymous blocks. Compare their actual children.
        children=[signature(obj) for obj in e.virtual_entities() if obj.dxftype()!='DIMENSION']
        if children:data=[z for z in data if z[0]!=2]+[('display',children)]
    return digest([t,data])
def graphics(e):
    try:
        return [x.plain_text() for x in e.virtual_entities() if x.dxftype()=='MTEXT']
    except Exception:return []
def canon_text(s):return ' '.join(str(s).split())

def diameter_text(text):
    # Native AutoCAD uses U+2205. Its PDF text layer can use U+00D8 instead.
    return canon_text(text).replace('∅','Ø').replace('⌀','Ø')

def diameter_words(near,words,box,axis):
    """Join a rotated dimension split by Poppler, in physical reading order.

    Never select a subset to fit the expected number. Ambiguous runs stay split.
    """
    if not 2<=len(near)<=12:return None
    lo,bot,hi,top=box
    norm=math.hypot(*axis)
    if norm<1e-6:return None
    dx,dy=axis/norm
    if dx<0 or (dx==0 and dy<0):dx,dy=-dx,-dy
    row=[]
    for _,i,text in near:
        x,y,_=words[i]
        if not (lo<=x<=hi and bot<=y<=top and re.fullmatch(r'[Ø⌀∅×0-9.,]+',text)):return None
        row.append((x*dx+y*dy,y*dx-x*dy,i,text))
    row.sort()
    if np.ptp([p[1] for p in row])>1.3:return None
    if any(not .25<b[0]-a[0]<8 for a,b in zip(row,row[1:])):return None
    return ''.join(p[3] for p in row),{p[2] for p in row}
def base_doc(path):
    d=ezdxf.readfile(path)
    return d,{e.dxf.handle:e for e in d.modelspace()}
def anchor(e,f):
    d=e.dxf
    if (d.dimtype&7) not in (0,1):return None
    return [list(d.defpoint2)[:2],list(d.defpoint3)[:2]]
def dim(e,native,spec,unit,words,contract,used):
    d=e.dxf;kind=d.dimtype&7
    f=FAC.get(unit);u=CODE.get(unit)
    angular=kind in (2,5);issues=[];unknown=[]
    if not f:unknown.append('UNIT_UNRESOLVED')
    try:m=float(e.get_measurement())
    except Exception:m=None;unknown.append('UNSUPPORTED_MEASURE')
    if native:
        shown=native['values'];digits=native['precision'];factor=native['linearFactor'];actual=native['measure']
        if angular:actual=math.degrees(actual)
        if m is not None and abs(m-actual)*(1 if angular else f or 1)>.00001:(issues if spec else unknown).append('NATIVE_DXF_MISMATCH')
    else:
        shown=graphics(e);digits=d.get('dimdec',None) if d.is_supported('dimdec') else None
        factor=None;unknown.append('NO_NATIVE_RECORD');actual=m
    override=d.get('text','')
    diameter=bool(spec and spec.get('diameter') is True and kind in (0,1,3))
    times=(spec.get('count') if diameter else None)
    prefix=(str(times)+'×' if times is not None else '')
    symbol=prefix+('' if kind==3 else '%%c')
    if diameter and override!=symbol+'<>':
        issues.append('DIAMETER_OVERRIDE')
    elif not diameter and override not in ('',None,'<>','(<>)'):
        (issues if spec and '<>' not in override else unknown).append('LITERAL_OVERRIDE' if '<>' not in override else 'PREFIX_SUFFIX')
    if len(shown)!=1:unknown.append('NATIVE_DISPLAY_UNRESOLVED')
    literal=canon_text(shown[0]) if len(shown)==1 else ''
    if factor is not None and not angular and abs(factor-(spec or {}).get('factor',1))>1e-9:
        (issues if spec else unknown).append('DISPLAY_FACTOR')
    if actual is not None and type(digits)==int and literal and factor is not None:
        v=literal.strip('() ').strip()
        if angular:v=v.rstrip('°')
        if diameter:
            v=diameter_text(v)
            if v.startswith(prefix+'Ø'):v=v[len(prefix)+1:]
            else:issues.append('DIAMETER_PREFIX')
        elif kind==3:v=re.sub('^[Ø⌀Φ] *','',v)
        if kind==4:v=re.sub('^R *','',v)
        if re.fullmatch(r'[-+]?(?:\d+[.,]?\d*|[.,]\d+)',v) and 0<=digits<=10:
            if abs(float(v.replace(',','.'))-actual*(1 if angular else factor))>.5*10**(-digits)+1e-7:
                (unknown if angular and not spec else issues).append('DISPLAY_ROUNDING')
        else:unknown.append('COMPOUND_DISPLAY')
    ends=anchor(e,f);mm_ends=(np.array(ends)*f).tolist() if ends and f else None
    scale=contract.get('scale',1)
    if spec and actual is not None and f:
        if not angular and abs(actual*f-spec['mm'])>1e-4:issues.append('DIM_VALUE')
        if 'p1_mm' in spec:
            if not mm_ends:issues.append('DIM_TYPE')
            else:
                want=[spec['p1_mm'],spec['p2_mm']]
                if not any(np.allclose(mm_ends,q,atol=1.e-5,rtol=0) for q in (want,want[::-1])):issues.append('WITNESS_POINTS')
        if 'axis_deg' in spec and abs((d.angle-spec['axis_deg']+90)%180-90)>1.e-5:issues.append('AXIS')
    elif not spec:unknown.append('NO_DESIGN_TARGET')
    y=None;printed=None;clearance=None
    if native and mm_ends and len(native.get('boxes',[]))==1 and kind==0 and f:
        left,bottom,right,top=np.array(native['boxes'][0])*f/scale
        theta=math.radians(d.angle);axis=np.array([math.cos(theta),math.sin(theta)])
        ext=sorted(np.asarray(mm_ends)@axis/scale)
        bounds=[np.dot(axis,[x,y0]) for x in [left,right] for y0 in [bottom,top]]
        lo,hi=min(bounds),max(bounds)
        clearance=min((lo-p if p<=lo else p-hi if p>=hi else -min(p-lo,hi-p)) for p in ext)
        # Verify the actual extension strokes, so a suppressed witness is not counted.
        if clearance<.25 and spec:
            import shapely as sh
            rect=sh.box(left,bottom,right,top)
            for g in e.virtual_entities():
                if g.dxftype()!='LINE':continue
                xy=np.asarray([tuple(g.dxf.start)[:2],tuple(g.dxf.end)[:2]])*f/scale
                if abs(np.dot(xy[1]-xy[0],axis))<1e-6 and sh.LineString(xy).distance(rect)<.15:
                    issues.append('WITNESS_OVER_TEXT');break
    if native and f and 'paper' in contract and len(native.get('boxes',[]))==1 and words is not None:
        left,bottom,right,top=np.array(native['boxes'][0])*f/scale
        x=(left+right)/2;y=(top+bottom)/2
        near=sorted((math.hypot(px-x,py-y),i,w) for i,(px,py,w) in enumerate(words)
          if left-1.8<=px<=right+1.8 and bottom-1.8<=py<=top+1.8 and i not in used)
        if near:
            run=None
            if kind==3 and len(near)>1:
                axis=np.subtract(list(d.defpoint4)[:2],list(d.defpoint)[:2])
                run=diameter_words(near,words,(left,bottom,right,top),axis)
            if run:
                printed,ids=run;used.update(ids)
            else:
                _,i,printed=near[0];used.add(i)
                if diameter and len(near)>1:unknown.append('AMBIGUOUS_DIAMETER_TEXT')
            normal=diameter_text if diameter or kind==3 else canon_text
            if normal(printed)!=normal(literal):
                (issues if spec else unknown).append('PDF_DISPLAY_MISMATCH')
        else:unknown.append('PDF_GLYPHS_NOT_LOCATED')
    elif native:unknown.append('NO_PRINT_MAPPING')
    value=quantity(str(actual),'deg' if angular else u) if actual is not None and u else None
    data=dict(handle=d.handle,dimension_type=kind,unit='deg' if angular else u,original=value,display=shown,
        override=override,places=digits,factor=factor,paper_text=printed,anchors_mm=mm_ends,
        measured_mm=actual*f if actual is not None and f and not angular else None,
        extension_clearance_paper_mm=clearance,expected_mm=spec.get('mm') if spec else None,design_id=spec.get('id') if spec else None,
        page_xy=[round(x,3),round(y,3)] if y is not None else None)
    return data,issues,unknown

def inspect(j,path,measure,contract,words,baseline=None):
    d,objects=base_doc(path);f=FAC.get(d.units)
    native=read(measure) if measure else []
    counts=Counter(r['id'] for r in native if r['kind']=='CENSUS')
    seen={r['id']:r for r in native if r['kind']=='CENSUS'}
    dims={r['id']:r for r in native if r['kind']=='DIM'}
    handles=[h for h,e in objects.items() if e.dxftype()=='DIMENSION']
    if sum(r['kind']=='DIM' for r in native)!=len(dims):j.issue('REPEATED_NATIVE_DIM',state='FLAG')
    if measure and set(dims)!=set(handles):j.issue('NATIVE_DIM_SET',sorted(set(handles)^set(dims)),'FLAG')
    if counts and counts!=Counter(objects.keys()):j.issue('CENSUS_MISMATCH',sorted(set(counts)^set(objects)),'FLAG')
    if not f:j.issue('UNSPECIFIED_UNIT')
    if contract.get('unit') and contract['unit']!=CODE.get(d.units):j.issue('WRONG_DRAWING_UNIT',state='FLAG')
    j.meta['drawing']=dict(entities=len(objects),native=len(counts),units=CODE.get(d.units),dimensions=len(handles),
                         layers=len(list(d.layers)),kinds=dict(Counter(e.dxftype() for e in objects.values())))
    if not objects:j.issue('EMPTY_MODELSPACE')
    j.expect('ENTITY',objects);j.expect('DIMENSION',handles)
    signatures=defaultdict(list);texts=Counter();plot_layers={};names=set()
    expect={a['handle']:a for a in contract.get('dimensions',[])}
    require(len(expect)==len(contract.get('dimensions',[])),'DUPLICATE_EXPECTED_HANDLE')
    used=set();actual_dims=set()
    for h,e in objects.items():
        t=e.dxftype();name=e.dxf.layer;names.add(name)
        layer=d.layers.get(name) if name in d.layers else None
        ok=bool(layer and layer.is_on() and not layer.is_frozen() and layer.dxf.plot and not e.dxf.get('invisible',0))
        sig=signature(e);shape_key=shape(e)
        if shape_key is not None:signatures[sig].append(h)
        if t in ('TEXT','MTEXT'):texts[canon_text(e.plain_text())]+=1
        mismatch=h in seen and (seen[h]['entity']!=t or not seen[h]['visible'] or seen[h]['layer']!=name)
        j.put('ENTITY',h,'FLAG' if mismatch or not ok else 'OK',dict(layer=name,type=t,signature=sig,visible=ok),'native identity / layer visibility')
        if t=='DIMENSION':
            data,issues,unknown=dim(e,dims.get(h),expect.get(h),d.units,words,contract,used)
            if expect and h not in expect:issues.append('UNPLANNED_DIM')
            row=j.put('DIMENSION',h,'FLAG' if issues else 'UNKNOWN' if unknown else 'OK',
                 dict(**data,issues=issues,unknown=unknown),','.join(issues+unknown) or 'anchors, display and measure',['ENTITY/'+h])
            j.dims.append(dict(id='D'+h,kind='dim',token=row['token'],data=data))
            actual_dims.add(h)
    for h in expect.keys()-actual_dims:j.put('MISSING_DIM',h,'FLAG',expect[h],'MISSING_DIMENSION')
    for key,lst in signatures.items():
        if len(lst)>1:j.put('DUPLICATE',key[:16],'FLAG',dict(handles=lst,layer=objects[lst[0]].dxf.layer),'exact path including style')
    for i,w in enumerate(contract.get('texts',[])):
        x=canon_text(w);n=texts[x];texts[x]-=1
        j.put('REQUIRED_TEXT',i,'OK' if n>0 else 'FLAG',dict(expected=x,found=n>0),'native string occurrence')
    if baseline:
        before,entities=base_doc(baseline);a=Counter(map(signature,entities.values()));b=Counter(map(signature,objects.values()))
        if before.units!=d.units:j.issue('UNIT_CHANGED',state='FLAG')
        for k in (a-b).keys()|(b-a).keys():
            j.put('DELTA',k,'FLAG',dict(expected=a[k],found=b[k]),'approved reference difference')
    from draftguard180 import observe
    diag=observe(path,phase='draft',limit=100)
    j.meta['inventory']={k:diag.get(k) for k in ['status','risk_counts','risk_groups','risks']}
    if diag['status']=='HOLD':j.issue('UNSAFE_OR_INCOMPLETE_DXF')
    unresolved=[r for r in diag.get('risks',[]) if r['level']=='UNKNOWN']
    codes={r['code'] for r in unresolved}
    attrs=[objects[h].override().dimstyle_attribs for h in handles if objects[h].has_xdata('ACAD')]
    xdata_ok='DIM_XDATA_REVIEW' not in codes or (attrs and all(v=={'dimtmove':2} for v in attrs) and
        all(j.rows['DIMENSION/'+h]['evidence']['paper_text'] for h in handles))
    if unresolved and codes<={'DIM_PRECISION_NOT_EXPLICIT','DIM_XDATA_REVIEW'} and xdata_ok and dims and set(handles)==set(dims) and all(type(t['precision'])==int and t['values'] for t in dims.values()):
        j.meta['precision_evidence']='native precision, placed text and print; no DXF default'
    elif unresolved or diag.get('risk_counts',{}).get('UNKNOWN'):j.issue('UNRESOLVED_OBJECTS')
    if not contract.get('dimensions') and not baseline:j.issue('NO_INDEPENDENT_DIMENSION_SET')
    if not measure:j.issue('DXF_ONLY')
    return objects
