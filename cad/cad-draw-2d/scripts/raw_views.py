"""On-demand projections from unregistered model files. No disk view catalogue."""
import math
from pathlib import Path
import numpy as np
import shapely as sh
from native14 import digest
from ifc_cut import extract,grouped

def elevations(path):
    import ifcopenshell as ifc,ifcopenshell.util.unit as unit
    f=ifc.open(str(path))
    scale=unit.calculate_unit_scale(f)*1000
    # Propose conventional cuts from storeys, never from the submitted drawing.
    zs=sorted(set(round(l.Elevation*scale,3) for l in f.by_type('IfcBuildingStorey') if l.Elevation is not None))
    if not zs:zs=[0.]
    return sorted(zs,key=lambda x:(abs(x),x))[:6]

def compute(path,check=True):
    path=Path(path);sha=digest(path)
    views=[];rejects=[]
    def add(name,a,b,tol,meta):
        if a.is_empty or a.length<=1.e-3:return
        if check:
            from repair_views import uncovered
            if b is None or b.is_empty or uncovered(a,b,tol) or uncovered(b,a,tol):
                rejects.append([name,'projection disagreement']);return
        views.append(dict(id=sha,view=name,geom=a,tol=tol,meta=meta))
    if path.suffix.lower() in ('.stp','.step'):
        from derive14 import g,load,projection
        from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
        from OCP.GCPnts import GCPnts_QuasiUniformDeflection
        body,solids=load(path)
        if not solids:raise ValueError('no solid geometry')
        meta=dict(solids=len(solids),faces=len(list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))))
        for name,(d,u) in g.views.items():
            try:
                a=grouped(projection(body,np.array(d),np.array(u)));b=None
                if check:
                    tool=g.HLRBRep_Algo();tool.Add(body)
                    tool.Projector(g.HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*d),gp_Dir(*u))))
                    tool.Update();tool.Hide();hlr=g.HLRBRep_HLRToShape(tool)
                    raw=[]
                    for result in (hlr.VCompound(),hlr.OutLineVCompound()):
                        if result.IsNull():continue
                        g.BRepLib.BuildCurves3d_s(result)
                        for edge in g.sub(result,g.TopAbs_EDGE,g.TopoDS.Edge):
                            flat=GCPnts_QuasiUniformDeflection(g.BRepAdaptor_Curve(edge),.0003)
                            if not flat.IsDone():raise ValueError('curve discretisation')
                            if flat.NbPoints()<2:continue
                            raw.append([flat.Value(i).Coord()[:2] for i in range(1,flat.NbPoints()+1)])
                    b=grouped(raw)
                add(name,a,b,.01,meta)
            except Exception as exc:rejects.append([name,str(exc)[:100]])
    elif path.suffix.lower()=='.ifc':
        heights=elevations(path)
        # Wall/column core only. Never interpret a missing wall as free space.
        kinds=['IfcWall','IfcColumn']
        planes=[dict(axis=2,level_mm=h+1200.,types=kinds) for h in heights]
        a,m=extract(path,planes,'mesh')
        if m['failures'] or m['no_representation']:raise ValueError('incomplete IFC '+str(m['no_representation'])+' '+str(len(m['failures'])))
        ix=next((i for i,x in enumerate(a) if not x.is_empty),None)
        if ix is not None:
            bbox=np.reshape(a[ix].bounds,(2,2))
            planes.extend(dict(axis=i,level_mm=float(np.mean(bbox[:,i])),types=kinds) for i in [0,1])
            a,m=extract(path,planes,'mesh')
        if check:
            b,c=extract(path,planes,'solid')
            if c['failures'] or c['no_representation']:raise ValueError('incomplete B-rep')
        for j,p in enumerate(planes):
            if a[j].is_empty:continue
            label='XYZ'[p['axis']]+'='+str(round(p['level_mm'],3))
            add(label,a[j],b[j] if check else None,.05,dict(plane=p,count=len(m['cut_ids'][j])))
    else:raise ValueError('expected STEP or IFC')
    if digest(path)!=sha:raise ValueError('source changed')
    return views,rejects
