using System;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
public partial class Restore182{
 static string PointID(ISketchPoint p){return String.Join("/",(int[])p.GetID());}
 static bool PickPoint(ISketchPoint p,bool append){return p.Select4(append,null);}
 static void Coordinate(IModelDoc2 doc,ISketchPoint point,ISketchPoint origin,bool x,int k){
   doc.ClearSelection2(true);
   Need(PickPoint(point,false)&&PickPoint(origin,true),"select origin");
   double length=Math.Abs(x?point.X:point.Y);
   if(length<1e-10){doc.SketchAddConstraints(x?"sgVERTICALPOINTS2D":"sgHORIZONTALPOINTS2D");return;}
   double x1=point.X,y1=point.Y;
   var dd=(IDisplayDimension)(x?doc.AddHorizontalDimension2(x1/2,y1+.01+k*.00015,0):doc.AddVerticalDimension2(x1+.01+k*.00015,y1/2,0));
   Need(dd!=null,"add datum "+k);
   var d=(IDimension)dd.GetDimension2(0);
   Need(!d.ReadOnly&&Math.Abs(d.SystemValue-length)<1e-8,"read datum "+k);
   d.Name=(x?"CornerX":"CornerY")+k.ToString("00");
   doc.ClearSelection2(true);
 }
 static void Explicit(IModelDoc2 doc,ISketch sk,ISketchPoint origin){
    var points=new Dictionary<string,ISketchPoint>();
    var arcs=new List<ISketchArc>();
    foreach(ISketchSegment seg in Values(sk.GetSketchSegments())){
        if(seg.ConstructionGeometry)continue;
        var line=seg as ISketchLine;var arc=seg as ISketchArc;
        Need(line!=null||arc!=null,"non line/arc");
        if(arc!=null)arcs.Add(arc);
        foreach(var item in line!=null?new[]{line.GetStartPoint2(),line.GetEndPoint2()}:new[]{arc.GetStartPoint2(),arc.GetEndPoint2()}){
            var q=(ISketchPoint)item;
            points[PointID(q)]=q;
        }
    }
    var groups=points.Values.GroupBy(p=>Math.Round(p.X,10)+","+Math.Round(p.Y,10)).Select(g=>g.ToArray()).ToList();
    Log("explicit corners "+groups.Count+" raw points="+points.Count+" arcs="+arcs.Count+" original_relations="+Relations(sk).Length);
    var old=Relations(sk);
    Need(!old.Any(v=>v==17),"no fixed geometry");
    int j=0;
    foreach(var g in groups){
        foreach(var other in g.Skip(1)){
           doc.ClearSelection2(true);Need(PickPoint(g[0],false)&&PickPoint(other,true),"coincident");
           doc.SketchAddConstraints("sgCOINCIDENT");
        }
        Coordinate(doc,g[0],origin,true,++j);
        Coordinate(doc,g[0],origin,false,j);
    }
    int a=0;
    foreach(var arc in arcs){
       ++a;var c=(ISketchPoint)arc.GetCenterPoint2();
       var p=(ISketchPoint)arc.GetStartPoint2();var end=(ISketchPoint)arc.GetEndPoint2();
       double r=arc.GetRadius();double px=p.X+end.X-2*c.X,py=p.Y+end.Y-2*c.Y;
       double norm=Math.Sqrt(px*px+py*py);Need(norm>1e-8,"semicircle");
       doc.ClearSelection2(true);Need(((ISketchSegment)arc).Select4(false,null),"select arc");
       var dd=(IDisplayDimension)doc.AddRadialDimension2(c.X+(r+.008)*px/norm,c.Y+(r+.008)*py/norm,0);
       Need(dd!=null,"radius "+a);
       var d=(IDimension)dd.GetDimension2(0);d.Name="CornerR"+a.ToString("00");
       Need(!d.ReadOnly&&Math.Abs(d.SystemValue-r)<1e-8,"arc radius "+a);
    }
    Log("explicit end state="+sk.GetConstrainedStatus()+" relations="+Relations(sk).Length);
 }
}
