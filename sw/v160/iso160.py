"""Reproject only confirmed circular source edges represented as inaccurate DXF arcs.
Accept the copy only after a separate HLR and plot audit."""
from pathlib import Path
import math
import numpy as np
import ezdxf,shapely as sh
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Circle
from OCP.TopExp import TopExp_Explorer


def projected(solids,view):
    t=np.array(view['transform']);proj=t[:9].reshape(3,3)[:,:2]*view['scale']
    choices={}
    for obj in solids:
        it=TopExp_Explorer(obj,TopAbs_EDGE)
        while it.More():
            e=BRepAdaptor_Curve(TopoDS.Edge(it.Current()));it.Next()
            if e.GetType()!=GeomAbs_Circle:continue
            circle=e.Circle()
            if abs(circle.Axis().Direction().Z())<.999999:continue
            ctr=np.array(circle.Location().Coord())@proj+t[9:11]*1000
            base=proj[:2]*circle.Radius()
            choices[tuple(np.round(np.r_[ctr,base.flatten()],6))]=(ctr,base)
    return list(choices.values())


def ellipse(arc,options,unit):
    pts=np.array([np.array(arc.start_point)[:2],np.array(arc.end_point)[:2]])*unit
    before=sh.LineString(np.array(list(arc.flattening(.001/unit)))[:,:2]*unit)
    matches=[]
    for c,axes in options:
        unitpts=(pts-c)@np.linalg.inv(axes)
        unitpts/=np.linalg.norm(unitpts,axis=1)[:,None]
        if max(np.linalg.norm(unitpts@axes+c-pts,axis=1))>.008:continue
        a,b=np.arctan2(unitpts[:,1],unitpts[:,0])
        for angle in ((b-a)%(2*math.pi),-((a-b)%(2*math.pi))):
            steps=max(8,int(math.ceil(abs(angle)*math.sqrt(np.linalg.norm(axes)/.004))))
            span=a+np.linspace(0,angle,steps+1)
            xy=np.column_stack((np.cos(span),np.sin(span)))@axes+c
            line=sh.LineString(xy)
            if abs(line.length-before.length)>.25:continue
            error=float(sh.hausdorff_distance(line,before))
            if error>.6:continue
            matches.append((xy,error))
    if len(matches)!=1:raise ValueError('AMBIGUOUS_ELLIPSE '+str(len(matches)))
    return matches[0]


def exchange(source,target,solids,view):
    doc=ezdxf.readfile(source)
    unit=25.4 if doc.units==1 else 1.
    m=doc.modelspace();options=projected(solids,view)
    lo,hi=np.array(view['outline']).reshape(2,2)*1000
    results=[]
    for arc in list(m.query('ARC[layer=="0"]')):
        pts=np.array(list(arc.flattening(.01/unit)))[:,:2]*unit
        if not (np.all(pts>=lo) and np.all(pts<=hi)):continue
        line,error=ellipse(arc,options,unit)
        if error<.05:continue
        results.append(dict(handle=arc.dxf.handle,max_mm=round(error,5),vertices=len(line)))
        m.add_lwpolyline(line/unit,dxfattribs=arc.graphic_properties())
        m.delete_entity(arc)
    doc.saveas(target)
    return results
