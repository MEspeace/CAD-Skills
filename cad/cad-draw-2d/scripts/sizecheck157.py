"""Independent XYZ and cylinder acceptance from STEP + native DXF and TABLE readback.
No production helpers, drawing metadata, face lists, extent plans or labels from
the generator are imported. Geometry is checked in mm even for inch drawings.
"""
from collections import Counter, defaultdict
import hashlib,json,math,re
from pathlib import Path
import numpy as np,ezdxf
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Cylinder,GeomAbs_Plane
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from intent_marks import dims
from oracle156 import _solid,_shapes

def _ok(value,tag):
    if not value:raise ValueError('SIZE157_'+tag)

def _limits(shape):
    box=Bnd_Box();BRepBndLib.AddOptimal_s(shape,box,False,False)
    return np.array([box.CornerMin().Coord(),box.CornerMax().Coord()])

def _source(step):
    solid=_solid(str(step))
    low,high=_limits(solid)
    planes=[set(),set(),set()]
    groups=defaultdict(list);count=0;located=0
    for raw in _shapes(solid,TopAbs_FACE):
        count+=1
        f=TopoDS.Face(raw);ad=BRepAdaptor_Surface(f)
        if ad.GetType() not in (GeomAbs_Cylinder,GeomAbs_Plane):continue
        g=GProp_GProps();BRepGProp.SurfaceProperties_s(f,g)
        if ad.GetType()==GeomAbs_Plane:
            normal=ad.Plane().Axis().Direction().Coord()
            i=int(np.argmax(np.abs(normal)))
            # A small normal error over a long face can exceed the station tolerance.
            # Check the trimmed face itself before accepting its area centroid as a station.
            if np.linalg.norm(np.cross(normal,np.eye(3)[i]))<=1.e-6 and np.ptp(_limits(f)[:,i])<=1.e-5:
                planes[i].add(round(g.CentreOfMass().Coord()[i],6));located+=1
            continue
        c=ad.Cylinder();axis=c.Axis();n=np.array(axis.Direction().Coord())
        i=int(np.argmax(np.abs(n)))
        if np.linalg.norm(np.cross(n,np.eye(3)[i]))>1.e-6:continue
        u,v=[k for k in range(3) if k!=i]
        point=np.array(axis.Location().Coord())
        l,h=_limits(f)[:,i]
        role='I' if f.Orientation()==TopAbs_REVERSED else 'O'
        # Index by actual axial interval and invariant centre in absolute coordinates.
        group=('XYZ'[i]+role,*[round(float(x),6) for x in (point[u],point[v],c.Radius()*2,l,h)])
        groups[group].append(abs(g.Mass()))
    cylinders=[]
    for (label,x,y,d,a,b),areas in sorted(groups.items()):
        L=b-a
        # Re-evaluate actual surface area, not the nominal angular extent.
        A=math.pi*d*L
        if L<=.000099 or abs(sum(areas)-A)>max(1.e-4,2.e-5*A):continue
        located+=len(areas)
        i='XYZ'.index(label[0]);u,v=[k for k in range(3) if k!=i]
        cylinders.append((label,np.array([x-low[u],y-low[v],d,a-low[i],b-low[i],L])))
    series=[]
    for i,s in enumerate(planes):
        loc=[(z-low[i],False) for z in s if min(abs(z-low[i]),abs(z-high[i]))>=1.e-5]
        ends=[(a-low[i],not any(abs(z-a)<1.e-5 for z in s)) for a in [low[i],high[i]]]
        series.append(sorted(loc+ends))
    return high-low,series,cylinders,count-located

def _live(doc,e):
    layer=doc.layers.get(e.dxf.layer)
    return not (e.dxf.invisible or layer.is_off() or layer.is_frozen() or not layer.dxf.plot)

def _numeric(raw,unit,key):
    sep=',' if key=='DE-M' else '.'
    _ok(isinstance(raw,str) and re.fullmatch(r'-?[0-9]+(?:'+re.escape(sep)+r'[0-9]{1,5})?',raw),'NUMERIC_CELL')
    x=float(raw.replace(',','.'))*unit
    _ok(math.isfinite(x),'NONFINITE')
    return x

def _gauge(doc,m,f,scale,tags,labels,measurements):
    quantities=dims(doc,f,allow_diameter=True)
    readback={t['id']:t for t in measurements if t['kind']=='DIM'}
    _ok(len(tags)==len(quantities)==len(readback),'DIMENSION_COUNT')
    _ok(all(_live(doc,e) for e in m.query('DIMENSION')),'HIDDEN_DIMENSION')
    actual=[e for e in m if re.match('^V[0-9]',e.dxf.layer)]
    _ok(len(actual)==len(tags),'SPAN_LINE_COUNT')
    found=set()
    for index,(tag,mm) in enumerate(tags):
        y=(235-index*16.1)*scale
        x=108*scale
        expect=np.array([[x-mm/2,y],[x+mm/2,y]])
        matching=[t for t in quantities if t['axis']==0 and abs(t['amount']-mm)<.000015 and
                  np.max(abs(np.array([t['a'],t['b']])-expect))<.000015]
        _ok(len(matching)==1 and matching[0]['handle'] not in found,'ANCHOR_OR_MEASURE '+tag)
        t=matching[0];found.add(t['handle'])
        dia=tag.endswith(' DIA')
        _ok(t['diameter']==dia,'DIAMETER_SYMBOL '+tag)
        _ok(abs(t['base'][1]-y-6*scale)<.000015,'DIMENSION_LANE '+tag)
        z=readback.get(t['handle'])
        _ok(z and len(z['values'])==1 and abs(z['measure']*f-mm)<.000015,'NATIVE_MEASURE '+tag)
        shown=re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','Ø',z['values'][0])
        typed=re.sub(r'^(?i:%%c|\\U\+2205|\\U\+2300|\\U\+00D8|[⌀Ø∅])','Ø',t['shown'])
        _ok(shown==typed and shown.startswith('Ø')==dia,'NATIVE_DISPLAY '+tag)
        bars=[e for e in actual if e.dxf.layer=='V'+str(index+1).zfill(2)]
        _ok(len(bars)==1 and bars[0].dxftype()=='LINE' and _live(doc,bars[0]),'SPAN_LINE '+tag)
        p=np.array([bars[0].dxf.start,bars[0].dxf.end])[:,:2]*f
        _ok(min(np.max(abs(p-expect)),np.max(abs(p[::-1]-expect)))<.000015,'REPLACED_SPAN '+tag)
        _ok(any(a==tag and abs(px-32)<.00002 and abs(py-y/scale-2)<.00002 for a,px,py in labels),'DIMENSION_ROLE '+tag)
    return len(quantities)

def verify_table(doc,tab):
    """Read AutoCAD's regenerated table block as printed, including the cell positions."""
    entity=list(doc.modelspace().query('ACAD_TABLE'))
    _ok(len(entity)==1 and _live(doc,entity[0]),'TABLE_OBJECT')
    texts=[(e.plain_text(),float(e.dxf.insert.x),float(e.dxf.insert.y))
           for e in entity[0].virtual_entities() if e.dxftype()=='MTEXT' and _live(doc,e)]
    _ok(texts and len(texts)==sum(bool(x) for row in tab for x in row),'TABLE_PRINT_COUNT')
    ys=sorted(set(round(y,7) for t,x,y in texts),reverse=True)
    _ok(len(ys)==len(tab),'TABLE_PRINT_ROWS')
    heads=sorted(x for t,x,y in texts if round(y,7)==ys[1])
    for j,(v,row) in enumerate(zip(ys,tab)):
        cells=sorted((x,t) for t,x,y in texts if round(y,7)==v)
        _ok([t for x,t in cells]==[t for t in row if t],'STALE_TABLE_CELL')
        if j:
            _ok(len(heads)==len(row),'TABLE_PRINT_WIDTH')
            _ok(np.allclose([heads[k] for k,t in enumerate(row) if t],[x for x,t in cells],atol=1.e-5,rtol=0.),'TABLE_COLUMN_ALIGNMENT')

def check(step,key,folders):
    """Recompute from the single source solid. Only native files under each folder are read."""
    step=Path(step);folders=list(map(Path,folders))
    _ok(folders and key in ('CN-M','ISO-M','EN-M','DE-M','JP-M','UK-M','US-M'),'INPUT')
    sha=hashlib.sha256(step.read_bytes()).hexdigest()
    overall,stations,turned,residual=_source(step)
    f=25.4 if key=='US-M' else 1.
    eps=f*.00000503+.0000031
    assigned=set();baselines=0;columns=[0,0,0];rows=0;native=0;groups={}
    ordered=[];total_xy=set()
    previous=0
    for folder in folders:
        root=folder/'native'
        doc=ezdxf.readfile(root/'readback.dxf');m=doc.modelspace()
        _ok(doc.units==(1 if key=='US-M' else 4),'UNIT')
        scale=f*float(doc.header.get('$LTSCALE'))
        _ok(scale>0,'SCALE')
        labels=[(e.dxf.text,e.dxf.insert.x*f/scale,e.dxf.insert.y*f/scale) for e in m.query('TEXT') if _live(doc,e)]
        text=[a for a,b,c in labels]
        _ok(key+'    /    '+('IN' if f>1 else 'MM') in text and 'FEATURE DIMENSIONS' in text,'PROFILE_TITLE')
        _ok(any(x.startswith('SOURCE   '+sha[:12].upper()) for x in text),'REVISION')
        sheets=[x[6:].strip() for x in text if x.startswith('SHEET  ')]
        _ok(len(sheets)==1 and sheets[0].isdigit() and (not previous or int(sheets[0])==previous+1),'SHEET_NUMBER')
        previous=int(sheets[0])
        measured=json.loads((root/'measured.json').read_text('utf-8-sig'))
        tables=[item for item in measured if item['kind']=='TABLE']
        _ok(len(tables)==1 and len(list(m.query('ACAD_TABLE')))==1 and all(_live(doc,e) for e in m.query('ACAD_TABLE')),'TABLE_MISSING')
        tab=tables[0]['rows']
        _ok(len(tab)>=3 and len(tab)<=20 and not any(tab[0][1:]),'TABLE_LAYOUT')
        verify_table(doc,tab)
        header=tab[1]
        if tab[0][0]=='PLANE LOCATIONS AND INCREMENTS':
            _ok(not assigned and header==[x for letter in 'XYZ' for x in [letter,'AT','STEP']],'STATION_HEADER')
            _ok('CHECK '+str(residual)+' OTHER FACES   /   SEE FEATURE REGISTER' in text,'FACE_ACCOUNTING')
            tags=[(k+' TOTAL',overall[i]) for i,k in enumerate('XYZ')]
            baselines+=1
            for i in range(3):
                pending=[]
                for line in tab[2:]:
                    _ok(len(line)==9,'STATION_COLUMNS')
                    label,at,delta=line[3*i:3*i+3];j=columns[i]
                    if not label:
                        _ok(not at and not delta and j==len(stations[i]),'MISSING_STATION')
                        continue
                    _ok(j<len(stations[i]),'EXTRA_STATION')
                    nominal,boundary=stations[i][j]
                    ref='XYZ'[i]+str(j).zfill(2)
                    _ok(label==ref+('E' if boundary else ''),'STATION_ID '+ref)
                    diff=nominal-(stations[i][j-1][0] if j else 0.)
                    _ok(abs(_numeric(at,f,key)-nominal)<eps and abs(_numeric(delta,f,key)-diff)<eps,'STAIR_DATUM '+ref)
                    columns[i]+=1
                    if 1.e-5<nominal<overall[i]-1.e-5:pending.append((ref+' AT',nominal))
                tags.extend(pending[:3])
        else:
            _ok(baselines and tab[0][0]=='AXIAL CYLINDERS FROM MODEL MINIMA'
                and header==['GROUP','QTY','U','V','DIA','FROM','TO','LEN'],'CYLINDER_HEADER')
            _ok('AXIS AND U,V    X / Y,Z      Y / X,Z      Z / X,Y' in text,'AXIS_KEY')
            tags=[];on_sheet=set()
            for line in tab[2:]:
                _ok(len(line)==8 and re.fullmatch('[XYZ][IO][0-9]{2,}',line[0]) and line[1].isdigit(),'BORE_FIELDS')
                ident=line[0];qty=int(line[1])
                shown=np.array([_numeric(s,f,key) for s in line[2:]])
                _ok(abs(shown[4]-shown[3]-shown[5])<eps*3 and shown[2]>0 and shown[5]>0,'SPAN_CHAIN')
                choices=[(float(np.max(abs(shown-d))),j) for j,(r,d) in enumerate(turned) if j not in assigned and r==ident[:2]]
                _ok(choices and min(choices)[0]<eps,'MISSING_OR_CHANGED_CYLINDER '+ident)
                _,j=min(choices);assigned.add(j)
                values=turned[j][1]
                q=groups.setdefault(ident,dict(qty=qty,actual=0,values=values[2:]))
                _ok(q['qty']==qty and np.max(abs(q['values']-values[2:]))<.000003,'MIXED_GROUP '+ident)
                q['actual']+=1;rows+=1
                total_xy.add((ident[0],*np.round(values[:2],5)))
                if ident not in on_sheet:
                    tags.extend([(ident+' DIA',values[2]),(ident+' LEN',values[5])]);on_sheet.add(ident)
        native+=_gauge(doc,m,f,scale,tags,labels,measured)
    _ok(columns==list(map(len,stations)),'STATION_COVERAGE')
    _ok(len(assigned)==len(turned),'CYLINDER_COVERAGE')
    _ok(all(v['actual']==v['qty'] for v in groups.values()),'CYLINDER_QTY')
    _ok(hashlib.sha256(step.read_bytes()).hexdigest()==sha,'INPUT_CHANGED')
    return dict(pages=len(folders),dimensions=native,native_dimensions=native,groups=len(groups),
                cylinders=rows,centres=len(total_xy),axes=sorted({x[0] for x in groups}),stations=columns,
                review_faces=residual,source_sha256=sha,approved=False)
