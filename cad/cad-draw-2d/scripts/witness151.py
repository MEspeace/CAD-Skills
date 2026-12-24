"""Checks independent of the exported DXF. Original STEP or IFC/DXF inputs only."""
import math
from collections import Counter
import numpy as np
from draft_sources import require
from native14 import digest
from pathlib import Path

def section_evidence(file,reg):
    """Sample inner walls around the axis and stop at the first blocked end.
    An open ray is not authorization to drill. Fluted or trimmed walls need review.
    """
    from derive14 import load,g
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
    from OCP.gp import gp_Pnt
    body,solids=load(file)
    require(len(solids)==1,'EXPECTED_PART')
    solid=solids[0]
    classify=BRepClass3d_SolidClassifier(solid)
    faces=list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))
    result=[]
    for row in reg['holes']:
        axis='XYZ'.index(row['axis']);u,v=[i for i in range(3) if i!=axis]
        origin=np.array(reg['origins_mm'],float)
        origin[[u,v]]+=row['uv_mm']
        lo,hi=row['from_mm'],row['to_mm']
        d=row['diameter_mm']
        slopes=0.;area=0.;ids=[]
        for idx in row['faces']:
            f=faces[idx-1];s=g.BRepAdaptor_Surface(f)
            require(s.GetType()==g.GeomAbs_Cylinder and f.Orientation()==g.TopAbs_REVERSED,'LOST_INNER_FACE')
            circle=s.Cylinder()
            require(abs(2*circle.Radius()-d)<.00001,'DIAMETER_DRIFT')
            require(np.max(abs(np.asarray(circle.Location().Coord())[[u,v]]-origin[[u,v]]))<.00001,'AXIS_DRIFT')
            box=np.array(g.bbox(f)).reshape((2,3))
            require(np.max(abs(box[:,axis]-origin[axis]-[lo,hi]))<.00001,'SPAN_DRIFT')
            pr=g.GProp_GProps();g.BRepGProp.SurfaceProperties_s(f,pr)
            area+=pr.Mass();ids.append(dict(face=idx,area_mm2=pr.Mass(),centroid_mm=pr.CentreOfMass().Coord()))
            slopes+=abs(s.LastUParameter()-s.FirstUParameter())
        expected=math.pi*d*(hi-lo)
        require(abs(slopes-math.tau)<.0001,'INCOMPLETE_REVOLUTION')
        full=abs(expected-area)<max(.001,.0001*expected)
        changes=[]
        for dest,sign in [(lo,-1),(hi,1)]:
            states=[]
            for radius in [.17,.39]:
                for a in np.linspace(.17,2*math.pi+.17,8,endpoint=False):
                    p=origin.copy()
                    p[axis]+=dest+sign*min(.01,.01*(hi-lo),d*.01)
                    p[[u,v]]+=radius*d*np.array([math.cos(a),math.sin(a)])
                    classify.Perform(gp_Pnt(*p),1.e-7)
                    state=classify.State()
                    states.append('solid' if state==TopAbs_IN else 'void' if state==TopAbs_OUT else 'boundary')
            changes.append(dict(samples=dict(Counter(states)),status=states[0] if len(set(states))==1 else 'mixed'))
        key=row['access']
        outcome='check'
        if full and all(e['status'] in ('solid','void') for e in changes):
            ends=[e['status'] for e in changes]
            if key=='OPEN' and ends==['void','void']:outcome='open ray and clear annuli'
            elif key in ('PLUS','MINUS') and sorted(ends)==['solid','void']:outcome='one-sided solid end'
            elif key!='CHECK':outcome='transition or internal step'
        result.append(dict(id=row['id'],actual_mm2=area,full_mm2=expected,full_wall=full,faces=ids,
                           end_tests=changes,geometry=outcome))
    return result

def check_links(reg):
    nodes=reg['occurrences'];numbers=set(range(1,len(nodes)+1))
    require(set(t['item'] for t in nodes)==numbers,'INSTANCE_RANGE')
    require(dict(Counter(t['code'] for t in nodes))==reg['quantities'],'BAD_QUANTITY')
    refs={};reverse={};paths=set()
    for t in nodes:
        part=(t['product'],t['subsolid'])
        unique=(tuple(x['label'] for x in t['path']),part)
        require(unique not in paths,'OCCURRENCE_USED_TWICE')
        paths.add(unique)
        require(refs.setdefault(t['code'],part)==part and reverse.setdefault(part,t['code'])==t['code'],'PRODUCT_ALIAS')
    pairs=reg['pairs']
    require(len(pairs)==len(numbers)*(len(numbers)-1)//2 and len(set((r['a'],r['b']) for r in pairs))==len(pairs),'PAIR_LOST')
    for r in pairs:
        require(0<r['a']<r['b']<=len(nodes),'UNKNOWN_BODY')
        if r['relation']=='separated':
            require(abs(math.dist(*r['points_mm'])-r['gap_mm'])<.00001 and r['gap_mm']>.00001,'PAIR_GAP')
        elif r['relation']=='overlap':require(r.get('common_mm3',0)>.0001,'VOLUME_DRIFT')
        elif r['relation']=='touch candidate':require(r['gap_mm']<=.00001 and r['common_mm3']<=.0001,'TOUCH_DRIFT')
        else:require(r['relation']=='needs review','UNKNOWN_CONTACT')
    require(dict(Counter(r['relation'] for r in pairs))==reg['contacts'],'CONTACT_DRIFT')

def witness(file,meta,records):
    require(digest(Path(file))==meta['sha256'],'SOURCE_CHANGED')
    kind=records['kind']
    if kind=='assembly':
        check_links(records)
        return dict(grouping=len(records['quantities']),instances=len(records['occurrences']),
                    overlaps=[r for r in records['pairs'] if r['relation']=='overlap'])
    if kind=='part':
        from machining151 import check_register
        check_register(records)
        checks=section_evidence(file,records)
        return dict(segments=checks,findings=dict(Counter(t['geometry'] for t in checks)))
    from construction151 import check_building
    check_building(records)
    if meta['kind']=='ifc':
        import ifcopenshell as ifc
        m=ifc.open(str(file))
        for r in records['openings']:
            instance=m.by_guid(r['guid'])
            opening=instance.FillsVoids[0].RelatingOpeningElement
            require(opening.id()==r['opening'] and opening.VoidsElements[0].RelatingBuildingElement.id()==r['host'],'WRONG_HOST')
    else:
        import ezdxf
        from unlinked import physical
        d=ezdxf.readfile(file)
        for r in records['openings']:
            for h in r['source'].split(','):
                e=d.entitydb[h]
                distance=(e.dxf.radius if r['kind']=='D' else e.dxf.start.distance(e.dxf.end))*physical(d)
                require(abs(distance-r['width_mm'])<.011,'DXF_OPENING_WIDTH')
    return dict(openings=len(records['openings']),wall_sections=len(records['chains']),
                unlinked=records['unlinked'],floor=records.get('cut_z_mm'))
