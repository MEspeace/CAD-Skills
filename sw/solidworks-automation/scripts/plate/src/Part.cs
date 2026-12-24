using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;
internal partial class Native {
 static IFeature front;
 static ISketchManager sm;
 static ISketch Begin(){
    m.ClearSelection2(true); Check(front.Select2(false,0),"front plane");
    sm=m.SketchManager;sm.InsertSketch(true);
    ISketch sk=(ISketch)m.GetActiveSketch2();Check(sk!=null,"sketch entry");return sk;
 }
 static void Pick(object o,bool add){
    bool sel=o is ISketchPoint?((ISketchPoint)o).Select4(add,null):((ISketchSegment)o).Select4(add,null);
    Check(sel,"selection failed");
 }
 static void Rel(object first,object second,string name){
    m.ClearSelection2(true);Pick(first,false);if(second!=null)Pick(second,true);m.SketchAddConstraints(name);m.ClearSelection2(true);
 }
 static void Dim(object seg,string name,double x,double y){
    m.ClearSelection2(true);Pick(seg,false);
    var dd=(IDisplayDimension)m.AddDimension2(x,y,0);
    Check(dd!=null,"dimension "+name);
    var d=(IDimension)dd.GetDimension2(0);
    d.Name=name;
    if(name=="HoleDia")dd.SetText(1,(us?"4X ":"4-")+"<MOD-DIAM>");
    Log("dim "+d.FullName+"="+d.SystemValue);m.ClearSelection2(true);
 }
 static void Profile(ISketch sk,double x,double y,bool hole){
    sm.AddToDB=false;
    object[] raw=(object[])sm.CreateCenterRectangle(0,0,0,x,y,0);
    Check(raw!=null,"rectangle");
    var segs=((object[])sk.GetSketchSegments()).Cast<ISketchSegment>().ToArray();
    Log("segments "+segs.Length+" status "+sk.GetConstrainedStatus());
    ISketchSegment top=null,left=null;
    var pts=new List<ISketchPoint>();ISketchSegment diagonal=null;
    foreach(var seg in segs){
        var line=(ISketchLine)seg;var a=(ISketchPoint)line.GetStartPoint2();var b=(ISketchPoint)line.GetEndPoint2();
        Log(String.Format("  {0} {1} {2} {3} aux {4}",a.X,a.Y,b.X,b.Y,seg.ConstructionGeometry));
        if(seg.ConstructionGeometry){diagonal=seg;continue;}
        if(a.Y>0&&b.Y>0)top=seg;
        if(a.X<0&&b.X<0)left=seg;
        foreach(var q in new[]{a,b})if(!pts.Any(k=>Math.Abs(k.X-q.X)+Math.Abs(k.Y-q.Y)<1e-7))pts.Add(q);
        if(hole)seg.ConstructionGeometry=true;
    }
    Check(pts.Count==4,"four corners");
    var skpts=((object[])sk.GetSketchPoints2()).Cast<ISketchPoint>().ToArray();
    Log("sketch points "+String.Join(" ",skpts.Select(z=>z.X+","+z.Y)));
    var ctr=skpts.FirstOrDefault(z=>Math.Abs(z.X)+Math.Abs(z.Y)<1e-7);
    var origin=Tree(m).FirstOrDefault(f=>f.GetTypeName2()=="OriginProfileFeature");
    ISketch os=origin==null?null:origin.GetSpecificFeature2() as ISketch;
    var op=os==null?null:((object[])os.GetSketchPoints2()).Cast<ISketchPoint>().First();
    Log("ctr "+(ctr!=null)+" origin "+(op!=null));
    if(ctr!=null&&op!=null)Rel(ctr,op,"sgCOINCIDENT");
    else if(op!=null&&diagonal!=null)Rel(op,diagonal,"sgATMIDDLE");
    Dim(top,hole?"PitchX":"Length",0,y+.012);
    Dim(left,hole?"PitchY":"Width",-x-.014,0);
    Log("after dimensions status "+sk.GetConstrainedStatus());
    if(hole){
        ISketchSegment seed=null;
        foreach(var p in pts.OrderByDescending(a=>a.X+a.Y)){
            sm.AddToDB=true;var circle=(ISketchSegment)sm.CreateCircleByRadius(p.X,p.Y,0,.006);sm.AddToDB=false;
            Check(circle!=null,"create hole");
            var center=(ISketchPoint)((ISketchArc)circle).GetCenterPoint2();
            Rel(center,p,"sgCOINCIDENT");
            if(seed==null){seed=circle;Dim(seed,"HoleDia",.111,.072);}
            else Rel(seed,circle,"sgSAMELENGTH");
        }
    }
    Log("sketch final "+sk.GetConstrainedStatus());
 }
 static void Build(){
    front=Tree(m).First(f=>f.GetTypeName2()=="RefPlane");
    var sk=Begin();Profile(sk,.090,.055,false);
    var baseSketch=(IFeature)sk;
    sm.InsertSketch(true);baseSketch.Name="BaseProfile";m.ClearSelection2(true);baseSketch.Select2(false,0);
    var boss=(IFeature)m.FeatureManager.FeatureExtrusion2(true,false,false,0,0,.012,0,false,false,false,false,0,0,false,false,false,false,true,true,true,0,0,false);
    Check(boss!=null,"extrude");boss.Name="BasePlate";
    var t=(IDimension)m.Parameter("D1@BasePlate");Check(t!=null,"thickness");t.Name="Thickness";
    var hs=Begin();Profile(hs,.07,.035,true);
    var holeSketch=(IFeature)hs;
    sm.InsertSketch(true);holeSketch.Name="HoleLayout";m.ClearSelection2(true);holeSketch.Select2(false,0);
    var cut=(IFeature)m.FeatureManager.FeatureCut4(true,false,true,1,0,.012,.012,false,false,false,false,0,0,false,false,false,false,false,true,true,false,false,false,0,0,false,false);
    if(cut==null){
      Log("reverse cut");m.ClearSelection2(true);holeSketch.Select2(false,0);
      cut=(IFeature)m.FeatureManager.FeatureCut4(true,false,false,1,0,.012,.012,false,false,false,false,0,0,false,false,false,false,false,true,true,false,false,false,0,0,false,false);
    }
    Check(cut!=null,"cut");cut.Name="ThroughHoles";
    m.ClearSelection2(true);Log("rebuild "+m.ForceRebuild3(false));
    Log("V="+m.Extension.CreateMassProperty().Volume*1e9);
    Log("tree "+String.Join(", ",Tree(m).Select(f=>f.Name+"/"+f.GetTypeName2())));
    m.ShowNamedView2("",7);m.ViewZoomtofit2();
 }
}
