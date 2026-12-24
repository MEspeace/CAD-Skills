using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 public class Path157{
   public string kind{get;set;} public double[] start{get;set;} public double[] mid{get;set;} public double[] end{get;set;}
   public double[] center{get;set;} public double diameter{get;set;}
 }
 public class Spec157{
#if SW158
   public Detail158 detail{get;set;}
   public double[][] leaders{get;set;}
#endif
   public string id{get;set;} public string profile{get;set;} public string projection{get;set;} public string sha256{get;set;}
   public double[] extent{get;set;} public double area{get;set;} public double thick{get;set;} public double edit{get;set;}
   public Path157[] outline{get;set;} public Path157[] holes{get;set;} public Path157[][] openings{get;set;}
   public double level{get;set;} public double scale{get;set;} public double editDia{get;set;}
 }
 static Spec157 sp;
 static Dictionary<string,double> linked;
 static string key157="Thickness@Blank";
 static void SketchWire(Path157[] wire){
    sm.AddToDB=true;
    try{
      foreach(var c in wire){
        ISketchSegment seg;
        if(c.kind=="circle")seg=sm.CreateCircleByRadius(c.center[0]/1000,c.center[1]/1000,0,c.diameter/2000);
        else if(c.kind=="arc")seg=sm.Create3PointArc(c.start[0]/1000,c.start[1]/1000,0,c.end[0]/1000,c.end[1]/1000,0,c.mid[0]/1000,c.mid[1]/1000,0);
        else {Check(c.kind=="line","wire type");seg=sm.CreateLine(c.start[0]/1000,c.start[1]/1000,0,c.end[0]/1000,c.end[1]/1000,0);}
        Check(seg!=null,"segment construction failed");
      }
    }finally{sm.AddToDB=false;}
 }
 static void Configure157(Spec157 s, Region region){
    sp=s;job=new Job{id=s.id,profile=s.profile,projection=s.projection,sourceHash=s.sha256};
    reg=region;us=reg.unit=="in";first=s.projection=="first";kind="Reconstruction";
    Check((first||s.projection=="third") && s.scale>0 && s.scale<=5,"invalid layout");
    linked=new Dictionary<string,double>();linked[key157]=s.thick;
    int j=0;foreach(var group in s.holes.GroupBy(h=>h.diameter)){j++;linked.Add("BoreDia"+j+"@Bores"+j+"Sketch",group.Key);}
 }
 static string diaKey="BoreDia1@Bores1Sketch";
 static double InitialDia(){return sp.holes.Length>0?sp.holes[0].diameter:0;}
 static double Diameter(){return sp.holes.Length>0?((IDimension)m.Parameter(diaKey)).SystemValue*1000:0;}
 static void HolePosition(ISketchSegment a,Path157 hole,int i){
    double x=hole.center[0],y=hole.center[1];
    if(Math.Abs(x)+Math.Abs(y)<1e-7){Rel(Center(a),op,"COINCIDENT");return;}
    if(Math.Abs(x)<1e-7)Rel(Center(a),op,"VERTICALPOINTS2D");
    if(Math.Abs(y)<1e-7)Rel(Center(a),op,"HORIZONTALPOINTS2D");
    foreach(bool alongX in new[]{true,false}){
       if(Math.Abs(alongX?x:y)<1e-7)continue;
       m.ClearSelection2(true);Pick(Center(a),false);Pick(op,true);
       var display=alongX?(IDisplayDimension)m.AddHorizontalDimension2(x*.0005,(y+10+i)/1000,0):
                          (IDisplayDimension)m.AddVerticalDimension2((x+10+i)/1000,y*.0005,0);
       Check(display!=null,"hole datum "+i);
       var q=(IDimension)display.GetDimension2(0);q.Name=(alongX?"CenterX":"CenterY")+i;
       Near(Math.Abs(q.SystemValue)*1e3,Math.Abs(alongX?x:y),"hole geometry datum");
       m.ClearSelection2(true);
    }
 }
 static void BuildPart157(){
    Start(); Begin();
    if(sp.outline.Length==1 && sp.outline[0].kind=="circle"){
      var c=sp.outline[0];
      var a=Circle(c.center[0],c.center[1],c.diameter);
      if(Math.Abs(c.center[0])+Math.Abs(c.center[1])<1e-7)Rel(Center(a),op,"COINCIDENT");
      Dim("OutsideDia",a,c.diameter*.8,c.diameter*.5);
    } else if(sp.outline.Length==4&&sp.outline.All(t=>t.kind=="line") && sp.outline.All(t=>Math.Abs(t.start[0]-t.end[0])<1e-9||Math.Abs(t.start[1]-t.end[1])<1e-9)){
      Rect(sp.extent[0],sp.extent[1],"BlankLength","BlankWidth");
    } else SketchWire(sp.outline);
    End("Blank","Thickness",sp.thick);
    int i=0;
    foreach(var wire in sp.openings){Begin();SketchWire(wire);End("Slot"+(++i),null,20,true,1);}
    int j=0,index=0;
    foreach(var group in sp.holes.GroupBy(h=>h.diameter)){
        j++;Begin();ISketchSegment seed=null;
        foreach(var h in group){
          var a=Circle(h.center[0],h.center[1],h.diameter);
          HolePosition(a,h,++index);
          if(seed==null){
            string prefix=group.Count()>1?group.Count()+(us?"X ":"-"):null;
            Dim("BoreDia"+j,a,h.center[0]+h.diameter/2+10,h.center[1]+h.diameter/2+15,null,prefix);seed=a;
          }else Rel(seed,a,"SAMELENGTH");
        }
        End("Bores"+j,null,20,true,1);
    }
    Settings(m);Check(m.ForceRebuild3(false),"new part rebuild");m.ViewZoomtofit2();VerifyPart157(sp.thick);
 }
 static void VerifyPart157(double t){
    linked[key157]=t;CheckSettings(m);var b=Solid(m);
    double old=InitialDia(),current=Diameter();
    if(old>0){
      Check(current>=old-1e-7&&current<=sp.editDia+.00001,"diameter outside trial bounds");
      linked[diaKey]=current;
    }
    foreach(var d in linked){
       var q=(IDimension)m.Parameter(d.Key);
       Check(q!=null&&!q.ReadOnly,"driver missing "+d.Key);
       Near(q.SystemValue*1e3,d.Value,"value "+d.Key);
    }
    foreach(var f in Tree(m)){
       if(!f.Name.StartsWith("Blank")&&!f.Name.StartsWith("Bores")&&!f.Name.StartsWith("Slot"))continue;
       bool warn;Check(f.GetErrorCode2(out warn)==0&&!warn,"feature rebuild "+f.Name);
    }
    var mass=(IMassProperty2)m.Extension.CreateMassProperty2();mass.AccuracyLevel=2;mass.Recalculate();
    double area=sp.area-(current*current-old*old)*Math.PI*.25*sp.holes.Count(h=>h.diameter==old);
    Log("V="+mass.Volume*1e9+" reference="+(area*t));
    Near(mass.Volume*1e9,area*t,"extrusion volume",Math.Max(.0005,area*t*1e-7));
    foreach(int i in new[]{0,1,2}){
       double x,y,z;
       foreach(int sign in new[]{-1,1}){
          Check(b.GetExtremePoint(i==0?sign:0,i==1?sign:0,i==2?sign:0,out x,out y,out z),"extreme");
          Near(new[]{x,y,z}[i]*1e3,i==2?(sign<0?0:t):sp.extent[i]*sign/2,"outer extent",.00005);
       }
    }
 }
}
