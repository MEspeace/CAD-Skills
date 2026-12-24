"""Adapters for original AutoCAD and SOLIDWORKS readbacks. Native values are retained separately."""
from pathlib import Path
from fractions import Fraction
from .core import *
from .units import quantity

def _lexical(path):
    from .core import _unique
    return json.loads(Path(path).read_text('utf-8-sig'),parse_float=str,parse_int=str,
                      object_pairs_hook=_unique,parse_constant=lambda s:require(False,'non-finite'))
def _mm(x,unit):return quantity(str(x),unit)['value']
def _xyz(values,unit):return [_mm(v,unit) for v in values]
def _strong(path):
    p=Path(path)
    require(p.is_file(),'source missing')
    return file_hash(p)
def display_match(measured,text,precision):
    require(type(precision)==int and 0<=precision<=10,'precision required')
    require(type(text)==str and len(text)<=128,'invalid display')
    s=text.strip()
    if s.startswith('(') and s.endswith(')'):s=s[1:-1]
    s=s.replace(',','.')
    require(bool(re.fullmatch(r'-?(?:\d+(?:\.\d+)?|\.\d+)',s,re.ASCII)),'unsupported dimension label')
    require('.' not in s or len(s.split('.')[1])<=precision,'display precision exceeded')
    # Half of the last displayed increment in source units, never a part tolerance.
    return abs(Fraction(str(measured))-Fraction(s))<=Fraction(1,2*10**precision)

def cad(native,project,unit,precision,context):
    import ezdxf
    native=Path(native)
    files={k:_strong(native/k) for k in ('sheet.dwg','readback.dxf','measured.json','sheet.pdf')}
    d=ezdxf.readfile(native/'readback.dxf')
    require(unit in ('mm','in') and d.units=={'mm':4,'in':1}[unit],'DWG display unit mismatch')
    snap=new('cad',project,dict(source_units=unit,display_places=precision,context=context,
                                   frame='model',role='native drawing readback'),files)
    add(snap,'styles','styles',dict(ltscale=repr(d.header['$LTSCALE']),layers=[dict(name=l.dxf.name,
        lineweight=int(l.dxf.lineweight),style=l.dxf.linetype,off=l.is_off(),frozen=l.is_frozen()) for l in d.layers]))
    entities={};measurements=_lexical(native/'measured.json')
    for e in d.modelspace():
        t=e.dxftype();obj=e.dxf;layer=obj.layer
        if t=='ACAD_TABLE':layer,=[tag.value for tag in e.xtags.subclasses[1] if tag.code==8]
        data=dict(handle=obj.handle,layer=layer,type=t)
        def point(p):return _xyz(list(p),unit)
        if t=='LINE':data.update(start_mm=point(obj.start),end_mm=point(obj.end))
        elif t in ('ARC','CIRCLE'):
            data.update(center_mm=point(obj.center),radius_mm=_mm(obj.radius,unit))
            if t=='ARC':data.update(start_deg=obj.start_angle,end_deg=obj.end_angle)
        elif t=='LWPOLYLINE':
            data.update(closed=e.closed,points=[[*(point(z[:4])),repr(float(z[4]))] for z in e.get_points()])
        elif t=='TEXT':data.update(position_mm=point(obj.insert),value=obj.text,style=obj.style,height_mm=_mm(obj.height,unit),angle_deg=obj.rotation)
        elif t=='DIMENSION':
            require((obj.dimtype&7)==0 and obj.text in ('<>','(<>)','',None),'unsupported or overridden dimension')
            data.update(p_mm=point(obj.defpoint2),q_mm=point(obj.defpoint3),override=obj.text,angle_deg=obj.angle)
        elif t=='INSERT':data.update(position_mm=point(obj.insert),block=obj.name,angle_deg=obj.rotation,scale=[obj.xscale,obj.yscale,obj.zscale])
        elif t=='HATCH':
            data.update(loops=[[[*point(p[:2]),*p[2:]] for p in path.vertices] for path in e.paths],pattern=obj.pattern_name)
        elif t!='ACAD_TABLE':raise ValueError('unsupported DXF entity '+t)
        entities[obj.handle]=e
        add(snap,'H'+obj.handle,'geometry',data,'styles')
    registered=set();dims=set()
    for j,x in enumerate(measurements):
        role=x['kind'];ref=x.get('block') if role=='ATTRIB' else x['id']
        require(ref in entities,'unknown DWG entity '+ref)
        owner='H'+ref
        if role=='CENSUS':
            require(ref not in registered and x['visible'] and x['entity']==entities[ref].dxftype(),'inconsistent census')
            registered.add(ref)
        if role=='DIM':
            require(ref not in dims and entities[ref].dxftype()=='DIMENSION' and len(x['values'])==1,'ambiguous dimension')
            dims.add(ref)
            qty=quantity(x['measure'],unit)
            v=entities[ref].get_measurement()
            require(abs(Fraction(str(v))-Fraction(x['measure']))*Fraction(_mm('1',unit))<=Fraction(1,1000000),'CAD endpoints disagree')
            require(display_match(x['measure'],x['values'][0],precision),'CAD dimension text mismatch')
            owner=add(snap,'Q'+ref,'quantity',qty,owner)
        add(snap,'M'+str(j),'measurement',dict(raw=x,unit=unit),owner)
    require(dims=={key for key,e in entities.items() if e.dxftype()=='DIMENSION'},'dimension coverage')
    if registered:require(registered==set(entities),'missing entity')
    require(all(_strong(native/k)==v for k,v in files.items()),'changed during import')
    validate(snap)
    return snap

def solidworks(path,record,project):
    path=Path(path).resolve();rec=read(record)
    require(rec['file']==path.name and rec['unit_enum'] in (0,3) and rec['load_warning'] in (0,32),'SW readback metadata')
    display='in' if rec['unit_enum']==3 else 'mm'
    snap=new('solidworks',project,dict(display_unit=display,document=path.suffix.upper(),configuration=rec['config'],
             role='SW active configuration',transform='local to assembly',measure='metres and radians'),
             dict(native=_strong(path),readback=_strong(record)))
    add(snap,'tree','tree',dict(features=rec['features'],warning=rec['load_warning']))
    for j,row in enumerate(rec['dims']):
        t=row['typecode']
        require(t in (1,2,3,4,5,6,7,8,9,11,12,13,14,15,16),'unsupported dimension type')
        if t==13:
            add(snap,'S'+str(j),'scalar',row,'tree');continue
        u='rad' if t in (3,16) else 'm'
        key=add(snap,'Q'+str(j),'quantity',quantity(row['raw'],u),'tree')
        add(snap,'M'+str(j),'measurement',dict(id=row['id'],feature=row['feature'],typecode=t,unit=u),key)
    for x in rec['components']:
        q=(path.parent/x['definition']).resolve()
        require(q.parent==path.parent and x['config'],'SW part reference')
        sig=_strong(q);info=dict(name=q.name,configuration=x['config'],file_hash=sig)
        ref='D'+digest(info)
        if ref not in snap['nodes']:add(snap,ref,'definition',info)
        v=x['transform']
        require(len(v)==16 and Fraction(v[12])==1,'non-rigid transform')
        m=[]
        for i in range(3):m.extend([v[i],v[i+3],v[i+6],_mm(v[9+i],'m')])
        add(snap,'I'+x['instance'],'occurrence',dict(name=x['instance'],ref=ref,config=x['config'],pose=m,original=v,parent=None),ref)
    require(rec['kind']!=2 or rec['components'],'missing assembly')
    validate(snap)
    return snap
