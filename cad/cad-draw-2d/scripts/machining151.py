"""Model-derived machining registers. No tolerances, threads or process intent are assumed."""
from collections import Counter,defaultdict
import math
import numpy as np
from draft_sources import require

def material_test(body,centre,axis):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Pnt,gp_Dir,gp_Lin
    from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
    import mc_geo as g
    normal=np.eye(3)[axis]
    sx=IntCurvesFace_ShapeIntersector()
    sx.Load(body,1.e-7)
    extent=np.array(g.bbox(body)).reshape(2,3)
    low,high=extent[:,axis]+[-1.,1.]
    p=centre.copy();p[axis]=0.
    sx.Perform(gp_Lin(gp_Pnt(*p),gp_Dir(*normal)),float(low),float(high))
    require(sx.IsDone(),'AXIS_PROBE_FAILED')
    values=sorted(set([low,high]+[round(sx.WParameter(i),7) for i in range(1,sx.NbPnt()+1)]))
    occupied=[];ambiguous=[]
    classifier=BRepClass3d_SolidClassifier(body)
    for a,b in zip(values,values[1:]):
        if b-a<1.e-6:continue
        classifier.Perform(gp_Pnt(*(p+normal*(a+b)/2)),1.e-7)
        state=classifier.State()
        if state==TopAbs_IN:occupied.append([a,b])
        elif state!=TopAbs_OUT:ambiguous.append([a,b])
    return occupied,ambiguous

def register(file,meta):
    from derive14 import load,g
    from OCP.GeomAbs import GeomAbs_Plane,GeomAbs_Cone,GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    body,parts=load(file)
    require(len(parts)==1 and meta['solid_count']==1,'NEED_SINGLE_PART')
    ext=np.array(meta['box']).reshape(2,3)
    surfaces=[];stations=[defaultdict(list) for _ in range(3)]
    for index,face in enumerate(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face),1):
        ad=g.BRepAdaptor_Surface(face)
        typ=ad.GetType()
        record=dict(face=index,kind=typ.name.replace('GeomAbs_',''),status='review form')
        if typ==GeomAbs_Plane:
            plane=ad.Plane()
            direction=np.asarray(plane.Axis().Direction().Coord())
            k=int(np.argmax(abs(direction)))
            if abs(abs(direction[k])-1)<1.e-10:
                value=round(plane.Location().Coord()[k],6)
                stations[k][value].append(index)
                record.update(axis='XYZ'[k],coordinate_mm=value,status='plane station')
            else:record.update(normal=direction)
        elif typ==GeomAbs_Cylinder:
            s=ad.Cylinder()
            record.update(radius_mm=s.Radius(),point_mm=s.Location().Coord(),
              axis_vector=s.Axis().Direction().Coord(),interior=face.Orientation()==TopAbs_REVERSED,
              sweep_rad=ad.LastUParameter()-ad.FirstUParameter(),
              status='review cylindrical extent')
        elif typ==GeomAbs_Cone:
            cone=ad.Cone()
            record.update(angle_deg=abs(math.degrees(cone.SemiAngle()))*2,
                          axis_vector=cone.Axis().Direction().Coord(),status='review tapered surface')
        surfaces.append(record)
    require(len(surfaces)==meta['faces'],'FACE_TOTAL_CHANGED')
    planes=[]
    for k,bins in enumerate(stations):
        start,end=ext[:,k]
        for val in (start,end):
            if not any(abs(x-val)<1.e-5 for x in bins):bins[val]=[]
        loc=sorted(bins)
        require(abs(loc[0]-start)<1e-5 and abs(loc[-1]-end)<1e-5,'STATIONS_EXCEED_PART')
        steps=np.diff(loc)
        require(np.all(steps>1.e-7) and abs(math.fsum(steps)-(end-start))<.00003,'OPEN_STATION_CHAIN')
        for i,t in enumerate(loc):
            planes.append(dict(key='XYZ'[k]+str(i).zfill(2),axis='XYZ'[k],at_mm=t,
                          offset_mm=t-start,step_mm=0. if i==0 else t-loc[i-1],
                          faces=bins[t],basis='face' if bins[t] else 'extent only'))
    groups=defaultdict(list)
    for cylinder in meta['all_axial_faces']:
        axis='XYZ'.index(cylinder['axis'])
        key=(axis,*np.delete(cylinder['start_mm'],axis).round(6))
        groups[key].append(cylinder)
    rows=[];axes=[]
    for n,(key,items) in enumerate(sorted(groups.items()),1):
        k=key[0];u,v=[i for i in range(3) if i!=k]
        offset=np.array(key[1:])-ext[0,[u,v]]
        start=np.asarray(items[0]['start_mm'],float)
        material,uncertain=material_test(body,start,k)
        gid='H'+str(n).zfill(2)
        axes.append(dict(key=gid,axis='XYZ'[k],u='XYZ'[u],v='XYZ'[v],offset_mm=offset,
                  material_mm=material,ambiguous_mm=uncertain))
        for member,c in enumerate(sorted(items,key=lambda c:c['start_mm'][k]),1):
            lo,hi=c['start_mm'][k],c['end_mm'][k]
            require(abs(hi-lo-c['span_mm'])<.00001 and hi>lo,'CYLINDER_LIMIT_DRIFT')
            low=any(l<lo-1e-5 for l,h in material)
            high=any(h>hi+1e-5 for l,h in material)
            blocked=any(min(hi,h)-max(lo,l)>1e-5 for l,h in material)
            access='CHECK' if blocked or uncertain else ('CLOSED' if low and high else 'PLUS' if low else 'MINUS' if high else 'OPEN')
            refs=[surfaces[i-1] for i in c['faces']]
            for face in refs:
                require(face['interior'] and abs(face['radius_mm']*2-c['diameter_mm'])<1.e-5,'FACE_DIMENSION_MISMATCH')
                face.update(status='axis segment',axis_id=gid)
            require(abs(sum(float(face['sweep_rad']) for face in refs)-math.tau)<1e-4,'INCOMPLETE_ANGULAR_SPAN')
            rows.append(dict(id=gid+'-'+str(member),group=gid,axis='XYZ'[k],uv_mm=offset,faces=c['faces'],
                  diameter_mm=c['diameter_mm'],from_mm=lo-ext[0,k],to_mm=hi-ext[0,k],span_mm=hi-lo,access=access))
    return dict(kind='part',basis='model XYZ minima, not functional datums',origins_mm=ext[0],overall_mm=ext[1]-ext[0],
          levels=planes,holes=rows,axes=axes,surfaces=surfaces,coverage=dict(Counter(r['status'] for r in surfaces)),
          review=['functional datums','allowances and thread intent','limits and fits','finish and material','unclassified and partial surfaces'])

def check_register(r):
    require(len(r['surfaces'])==sum(r['coverage'].values()),'FACE_REGISTER_COUNT')
    for i,axis in enumerate('XYZ'):
        seq=sorted([x for x in r['levels'] if x['axis']==axis],key=lambda x:x['offset_mm'])
        require(len(seq)>=2 and abs(seq[0]['offset_mm'])<1.e-5,'NO_BASELINE')
        p=0.
        for row in seq:
            p+=row['step_mm']
            require(abs(row['offset_mm']-p)<.00001 and
                  abs(row['at_mm']-row['offset_mm']-r['origins_mm'][i])<.00001,'STATION_DRIFT')
        require(abs(p-r['overall_mm'][i])<.00003,'EXTENT_CHAIN')
    by={x['key']:x for x in r['axes']}
    for q in r['holes']:
        require(abs(q['to_mm']-q['from_mm']-q['span_mm'])<.00001 and q['diameter_mm']>0,'DEPTH_DRIFT')
        axis=by[q['group']]
        require(np.allclose(q['uv_mm'],axis['offset_mm'],rtol=0,atol=.00001),'POSITION_DRIFT')
        for i in q['faces']:
            face=r['surfaces'][i-1]
            k='XYZ'.index(q['axis'])
            offset=np.delete(np.subtract(face['point_mm'],r['origins_mm']),k)
            require(np.max(abs(offset-q['uv_mm']))<.00001,'BORE_POSITION')
            require(face['axis_id']==q['group'] and abs(face['radius_mm']*2-q['diameter_mm'])<1e-5,'BORE_DRIFT')
    return True
