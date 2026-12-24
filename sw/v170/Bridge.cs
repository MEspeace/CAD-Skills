using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Globalization;
using SolidWorks.Interop.sldworks;
internal class Run170 {
 [STAThread] public static int Main(string[] args){return Native.Run170(args);}
}
internal partial class Native {
 public class Cut170 {
   public string kind,id; public double a,x,y,depth;public double? b;
 }
 public class Recipe170 {
   public string schema,units,source,display; public double[] stock_mm; public Cut170[] operations;
 }
 static void Locate170(ISketchPoint p,double x,double y) {
    if(Math.Abs(x)+Math.Abs(y)<1e-7){Rel(p,op,"COINCIDENT");return;}
    if(Math.Abs(x)<1e-7)Rel(p,op,"VERTICALPOINTS2D");
    if(Math.Abs(y)<1e-7)Rel(p,op,"HORIZONTALPOINTS2D");
    foreach(bool along in new[]{true,false}){
       if(Math.Abs(along?x:y)<1e-7)continue;
       m.ClearSelection2(true);Pick(p,false);Pick(op,true);
       var display=along?(IDisplayDimension)m.AddHorizontalDimension2(x*.0005,(y+10)/1000,0):
                         (IDisplayDimension)m.AddVerticalDimension2((x+10)/1000,y*.0005,0);
       Check(display!=null,"datum");
       var q=(IDimension)display.GetDimension2(0);q.Name=along?"PosX":"PosY";
       Near(Math.Abs(q.SystemValue)*1e3,Math.Abs(along?x:y),"datum amount");
       m.ClearSelection2(true);
    }
 }
 static void Drive170(string name,double value){
    var d=(IDimension)m.Parameter(name+"@"+((IFeature)sk).Name);
    Check(d!=null,"readback "+name);
    if(Math.Abs(d.SystemValue*1000-value)>.00001){
       Check(!d.ReadOnly&&d.SetSystemValue3(value/1000,1,null)==0,"drive "+name);
    }
    Near(d.SystemValue*1000,value,name);
 }
 static void Span170(string name,ISketchSegment edge,bool horizontal,double x,double y){
    // A smart dimension on a single edge can infer the same axis twice.
    // Select both endpoints and explicitly constrain the intended direction.
    var line=(ISketchLine)edge;
    m.ClearSelection2(true);
    Pick((ISketchPoint)line.GetStartPoint2(),false);
    Pick((ISketchPoint)line.GetEndPoint2(),true);
    var display=horizontal?(IDisplayDimension)m.AddHorizontalDimension2(x/1000,y/1000,0):
                           (IDisplayDimension)m.AddVerticalDimension2(x/1000,y/1000,0);
    Check(display!=null,"dimension "+name);
    var dim=(IDimension)display.GetDimension2(0);
    Check(dim!=null&&!dim.ReadOnly,"editable "+name);
    dim.Name=name;
    Log("param "+dim.Name+"="+dim.SystemValue*1000);
    m.ClearSelection2(true);
 }
 static void Box170(string name,double x,double y,double a,double b,double t=0){
    Begin(); sm.CreateCornerRectangle(x/1000,y/1000,0,(x+a)/1000,(y+b)/1000,0);
    ISketchPoint pt=null;ISketchSegment top=null,left=null;
    foreach(ISketchSegment s in (object[])sk.GetSketchSegments()){
      var line=(ISketchLine)s;var p=(ISketchPoint)line.GetStartPoint2();var q=(ISketchPoint)line.GetEndPoint2();
      if(Math.Abs(p.X*1000-x)+Math.Abs(q.X*1000-x)<1e-5)left=s;
      if(Math.Abs(p.Y*1000-y-b)+Math.Abs(q.Y*1000-y-b)<1e-5)top=s;
      foreach(var u in new[]{p,q})if(Math.Abs(u.X*1000-x)+Math.Abs(u.Y*1000-y)<1e-5)pt=u;
    }
    Check(pt!=null&&top!=null&&left!=null,"rectangle");
    Locate170(pt,x,y);Span170("SpanX",top,true,x+a/2,y+b+9);Span170("SpanY",left,false,x-11,y+b/2);
    Drive170("SpanX",a);Drive170("SpanY",b);
    foreach(ISketchSegment seg in (object[])sk.GetSketchSegments()){
       var ln=(ISketchLine)seg;
       foreach(ISketchPoint pt2 in new[]{(ISketchPoint)ln.GetStartPoint2(),(ISketchPoint)ln.GetEndPoint2()}){
          Near(Math.Abs(pt2.X*1000-x-a/2),a/2,"corner X");
          Near(Math.Abs(pt2.Y*1000-y-b/2),b/2,"corner Y");
       }
    }
    if(t>0)End(name,"Thickness",t);else End(name,null,10,true,1);
 }
 static void Hole170(string name,double x,double y,double d,double h=0){
    Begin();var c=Circle(x,y,d);Locate170(Center(c),x,y);Dim("BoreDia",c,x+d,y+d);Drive170("BoreDia",d);
    End(name,h>0?"PocketDepth":null,h>0?h:10,true,h>0?0:1);
 }
 static void Generate170(Recipe170 r) {
    Start();var l=r.stock_mm;Box170("PlateBase",0,0,l[0],l[1],l[2]);
    foreach(var c in r.operations){
      double a=c.a,b=c.b??0,x=c.x,y=c.y; string n=c.id+"_"+c.kind;
      switch(c.kind){
        case "corner":case "notch":Box170(n,x,y,a,b);break;
        case "blind":Hole170(n,x,y,a,c.depth);break;
        case "counterbore":Hole170(n,x,y,a);Hole170(n+"_Seat",x,y,b,c.depth);break;
        case "through":Hole170(n,x,y,a);break;
        case "slot_x":case "slot_y":
           bool hor=c.kind=="slot_x"; double dx=hor?(a-b)/2:0,dy=hor?0:(a-b)/2;
           Box170(n+"_Web",x-(hor?dx:b/2),y-(hor?b/2:dy),hor?a-b:b,hor?b:a-b);
           Hole170(n+"_Start",x-dx,y-dy,b);Hole170(n+"_End",x+dx,y+dy,b);break;
        default:throw new Exception("Unsupported cut");
      }
    }
 }
 static void Check170(string id,double t){
    CheckSettings(m);Solid(m);var features=new List<string>();int sketches=0;
    foreach(var f in Tree(m)){
       if(!f.Name.EndsWith("Sketch")&&!f.Name.Contains("_")&&f.Name!="PlateBase")continue;
       if(f.Name.EndsWith("Sketch")){
          Check(((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus()==3,"constraint "+f.Name);sketches++;
       }
       bool warning;int error=f.GetErrorCode2(out warning);Check(error==0&&!warning,"tree issue "+f.Name);
       features.Add(f.Name);
    }
    Check(sketches>=2,"missing sketches");
    Near(((IDimension)m.Parameter("Thickness@PlateBase")).SystemValue*1000,t,"thickness");
    Save(m,Path.Combine(home,id+".step"));
    Record(id,new{sketches,features,t,profile=job.profile,source=job.sourceHash,approved=false});
 }
 static void RunPlates(string[] args){
    var regions=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(args[2]));
    foreach(string key in (args.Length==4?args[3]:"CN,ISO,EN,DE,UK,US,JP").Split(',')){
       var p=Path.Combine(args[0],key,"recipe.json");
       var r=json.Deserialize<Recipe170>(File.ReadAllText(p));
       Check(r.schema=="mechanical-recipe/1.7.0"&&r.units=="mm"&&regions.ContainsKey(key+"-M"),"schema");
       home=Path.Combine(outdir,key);Directory.CreateDirectory(home);
       reg=regions[key+"-M"];us=reg.unit=="in";first=reg.view=="first";kind="Case";
       job=new Job{id=key,profile=key+"-M",sourceHash=r.source,projection=reg.view};
       string a=Path.Combine(home,key+"_A.SLDPRT"),b=Path.Combine(home,key+"_B.SLDPRT");
       double t=r.stock_mm[2];
       m=New("gb_part.prtdot");
       try{Generate170(r);Settings(m);Check(m.ForceRebuild3(false),"rebuild A");Save(m,a);}finally{Close(m);}
       m=Open(a,1);try{Check170("A",t);}finally{Close(m);}
       File.Copy(a,b,false);m=Open(b,1);
       try{
         var d=(IDimension)m.Parameter("Thickness@PlateBase");
         Check(!d.ReadOnly&&d.SetSystemValue3((t+1)/1000,1,null)==0&&m.ForceRebuild3(false),"edit");
         int e=0,w=0;Check(m.Save3(1,ref e,ref w)&&e==0&&w==0,"save B");
       }finally{Close(m);}
       m=Open(b,1);try{Check170("B",t+1);}finally{Close(m);}
    }
 }
 [STAThread] public static int Run170(string[] args){
    Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    bool owned=false,restore=false,dim=false,auto=false;
    try{
       Check(args.Length==3||args.Length==4,"plan output profile-file [copied tree to recheck]");
       outdir=Path.GetFullPath(args[1]);Check(!Directory.Exists(outdir),"fresh folder required");
       Check(Process.GetProcessesByName("SLDWORKS").Length==0,"another SolidWorks session is running");
       Check(File.Exists(Template("gb_part.prtdot"))&&File.Exists(Template("gb_a3.drwdot")),"missing templates");
       Directory.CreateDirectory(outdir);
       app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       Check(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"not an isolated SW 2025 session");
       owned=true;Log("studio pid="+app.GetProcessID());app.CommandInProgress=true;
       auto=app.GetUserPreferenceToggle(86);dim=app.GetUserPreferenceToggle(10);restore=true;
       app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
       RunPlates(args);return 0;
    }catch(Exception e){Log(e.ToString());return 1;}
    finally{
       if(owned){
         if(restore){app.SetUserPreferenceToggle(10,dim);app.SetUserPreferenceToggle(86,auto);}
         app.CommandInProgress=false;
         Log("Remaining "+app.GetDocumentCount()+" Visible="+app.Visible+" user="+app.UserControl);
         if(app.GetDocumentCount()==0){
           var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);app=null;
           GC.Collect();GC.WaitForPendingFinalizers();Log("Process exit: "+proc.WaitForExit(20000));
         }else Log("Retained active session");
       }
    }
 }
}
