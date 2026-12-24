using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Collections.Generic;
using System.Diagnostics;
using System.Security.Cryptography;
using SolidWorks.Interop.sldworks;
public class Run157{[STAThread] public static int Main(string[] a){return Native.Process157(a);}}
internal partial class Native {
 static bool interactive,stop157,restoreDim,restoreAuto;
 static string Hash157(string file){using(var f=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.ReadWrite))using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(f)).Replace("-","");}
 class Queue157:IDisposable{
   DPartDocEvents_Event ev;Stopwatch clock=Stopwatch.StartNew();
   public long last;public int saved,regen;
   public List<string> log=new List<string>();
   public Queue157(IModelDoc2 model){ev=(DPartDocEvents_Event)model;ev.FileSavePostNotify+=Saved;ev.RegenPostNotify+=Regen;}
   int Saved(int type,string file){
      try{if(String.Equals(path,file,StringComparison.OrdinalIgnoreCase)||String.IsNullOrEmpty(file)){saved++;last=clock.ElapsedMilliseconds;log.Add(last+" saved "+saved);}}
      catch{ } return 0;
   }
   int Regen(){regen++;return 0;}
   public bool Wait(int old,int milliseconds){
      long end=clock.ElapsedMilliseconds+milliseconds;
      do{System.Windows.Forms.Application.DoEvents();
         if(saved>old && clock.ElapsedMilliseconds-last>350)return true;
         Thread.Sleep(20);
      }while(clock.ElapsedMilliseconds<end);
      return false;
   }
   public long Age(){return clock.ElapsedMilliseconds-last;}
   public void Dispose(){ev.FileSavePostNotify-=Saved;ev.RegenPostNotify-=Regen;}
 }
 static void Active157(IModelDoc2 doc){
   int e=0;var a=(IModelDoc2)app.ActivateDoc3(doc.GetTitle(),false,1,ref e);
   Check(a!=null&&e==0,"activate "+e);
 }
 static void Dispose157(){
    if(interactive)return;
    if(sheet!=null&&app.GetDocumentCount()>0){Close(sheet);sheet=null;}
    if(m!=null&&app.GetDocumentCount()>0)Close(m);
    m=null;sheet=null;
 }
 static void CheckSnapshot157(string dir,string source,Queue157 feed,int saved,string sig,string token){
    var input=Path.Combine(source,sp.id+".step");
    Check(Hash157(input)==sp.sha256.ToUpperInvariant(),"source changed");
    string program=System.Environment.GetEnvironmentVariable("SW157_PYTHON");
    string helper=System.Environment.GetEnvironmentVariable("SW157_CHECK");
    Check(File.Exists(helper)&&File.Exists(program),"missing verification tools");
    var specPath=Path.Combine(dir,"recognition.json");
    if(!File.Exists(specPath))File.WriteAllText(specPath,json.Serialize(sp));
    var args=new[]{helper,specPath,input,home};
    var proc=new ProcessStartInfo(program,"-B "+String.Join(" ",args.Select(a=>"\""+a+"\"")));
    proc.UseShellExecute=false;proc.CreateNoWindow=true;proc.RedirectStandardOutput=true;proc.RedirectStandardError=true;
    using(var child=Process.Start(proc)){
      var err=child.StandardError.ReadToEndAsync();var text=child.StandardOutput.ReadToEndAsync();
      var delay=Stopwatch.StartNew();
      while(!child.WaitForExit(40)){
          System.Windows.Forms.Application.DoEvents();
          Check(delay.ElapsedMilliseconds<90000,"verification timeout");
      }
      Check(child.ExitCode==0&&File.Exists(Path.Combine(home,"geometry.json")),"independent worker "+err.Result);
    }
    Check(feed.saved==saved&&!m.GetSaveFlag()&&Hash157(path)==sig,"newer event or change; rejected stale result");
    var summary=Path.Combine(dir,"latest.json");string temp=summary+".tmp";
    File.WriteAllText(temp,json.Serialize(new{token,appliedSave=saved,partHash=sig,checkHash=Hash157(Path.Combine(home,"geometry.json")),approved=false}));
    if(File.Exists(summary))File.Replace(temp,summary,null);else File.Move(temp,summary);
 }
 static void Live157(bool watch,bool online,string source){
   var dir=Path.Combine(outdir,sp.id);string root=Path.Combine(dir,"work");
   Directory.CreateDirectory(root);home=root;path=Path.Combine(root,sp.id+".SLDPRT");drawing=Path.ChangeExtension(path,".SLDDRW");
   app.SetCurrentWorkingDirectory(root);sheet=null;m=null;
   try{
    m=New("gb_part.prtdot");BuildPart157();Save(m,path);MakeSheet157();Active157(m);
    string drawingHash=Hash157(drawing);
    var stream=new List<object>();int old=0,step=0,revision=0,duplicates=0;
    double previous=-1,prevDia=-1;
    using(var feed=new Queue157(m)){
      if(watch){app.SetUserPreferenceToggle(10,restoreDim);app.SetUserPreferenceToggle(86,restoreAuto);app.CommandInProgress=false;app.Visible=true;app.UserControl=true;interactive=true;Console.CancelKeyPress+=(o,e)=>{stop157=true;e.Cancel=true;};Log("Watch mode: edit Thickness@Blank in the new part copy and save. Press Ctrl+C to detach.");}
      while(!stop157){
        if(!watch){
          if(step==4)break;
          Active157(m);
          double target=step==1?sp.edit:sp.thick;
          if(step==1||step==2){
             var driver=(IDimension)m.Parameter(key157);Check(driver.SetSystemValue3(target/1000,1,null)==0,"edit");
             if(sp.holes.Length>0){
               var drill=(IDimension)m.Parameter(diaKey);Check(drill.SetSystemValue3((step==1?sp.editDia:InitialDia())/1000,1,null)==0,"bore edit");
             }
             Check(m.ForceRebuild3(false),"edit rebuild");
          }
          m.SetSaveFlag();Resave(m);step++;
        }
        if(!feed.Wait(old,watch?500:4000)){Check(watch,"missing actual save event");continue;}
        old=feed.saved;var age=feed.Age();
        Log("EVENT "+old+" latency="+age+"ms");
        Check(!m.GetSaveFlag()&&m.Extension.NeedsRebuild2==0,"model not settled");
        Check(String.Equals(m.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"save-as unsupported");
        var next=((IDimension)m.Parameter(key157)).SystemValue*1000;
        Check(next>=sp.thick*.7&&next<=sp.thick*1.4,"out of allowed thickness range");
        var sig=Hash157(path);VerifyPart157(next);
        double diameter=Diameter();
        if(!watch) Near(diameter,step==2?sp.editDia:InitialDia(),"changed bore");
        Check(Hash157(drawing)==drawingHash,"drawing edited outside watcher");
        if(!watch&&Math.Abs(previous-next)<1e-8&&Math.Abs(diameter-prevDia)<1e-8){duplicates++;Log("SKIP unchanged");continue;}
        string token="R"+revision.ToString("00");home=Path.Combine(dir,token);Directory.CreateDirectory(home);
        Active157(sheet);
        Check(sheet.ForceRebuild3(false),"on-save drawing rebuild");
        Resave(sheet);
        Inspect157(next,true,false);
        Check(sig==Hash157(path)&&feed.saved==old,"changed while checking");
        File.Copy(path,Path.Combine(home,sp.id+".SLDPRT"));
        File.Copy(drawing,Path.Combine(home,sp.id+".SLDDRW"));
        drawingHash=Hash157(drawing);
        if(online)CheckSnapshot157(dir,source,feed,old,sig,token);
        stream.Add(new{token,save=old,thickness=next,diameter,latencyMs=age,doneMs=feed.Age(),partHash=sig,drawingHash=Hash157(drawing)});
        Log("SNAPSHOT "+token);revision++;previous=next;prevDia=diameter;
        Active157(m);
      }
      home=dir;Record("events",new{stream,saves=feed.saved,regen=feed.regen,events=feed.log,duplicates});
      if(!watch)Check(revision==3&&duplicates==1,"event sequence");
    }
   }finally{Dispose157();}
 }
 static void Cold157(string root,bool fault){
   foreach(string tag in fault?new[]{"R01"}:new[]{"R00","R01","R02"}){
      string source=Path.Combine(root,sp.id,tag);home=Path.Combine(outdir,sp.id,tag);Directory.CreateDirectory(home);
      path=Path.Combine(source,sp.id+".SLDPRT");drawing=Path.ChangeExtension(path,".SLDDRW");
      m=null;sheet=null;
      try{
       if(fault){
         string p=Path.Combine(home,sp.id+".SLDPRT");File.Copy(path,p);File.Copy(drawing,Path.ChangeExtension(p,".SLDDRW"));
         path=p;drawing=Path.ChangeExtension(p,".SLDDRW");app.SetCurrentWorkingDirectory(home);
         sheet=Open(drawing,3);
         var dd=Views((IDrawingDoc)sheet).SelectMany(v=>(v.GetDisplayDimensions() as object[]??new object[0]).Cast<IDisplayDimension>()).Single(obj=>obj.GetDimension2(0).Name=="Thickness");
         ((IAnnotation)dd.GetAnnotation()).Visible=3;Check(sheet.ForceRebuild3(false),"fault rebuild");Resave(sheet);Close(sheet);sheet=null;
       }
       app.SetCurrentWorkingDirectory(Path.GetDirectoryName(path));sheet=Open(drawing,3);
       m=(IModelDoc2)Views((IDrawingDoc)sheet).First().ReferencedDocument;
       double t=tag=="R01"?sp.edit:sp.thick;
       VerifyPart157(t);Inspect157(t,true,fault);Log("REOPEN "+tag);
      }finally{Dispose157();}
   }
 }
}
