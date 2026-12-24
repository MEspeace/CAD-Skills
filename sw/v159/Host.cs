using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Globalization;
using SolidWorks.Interop.sldworks;

public class Run159{[STAThread] public static int Main(string[] a){return Native.Run159main(a);}}
internal partial class Native {
 public class Job159{
    public string name{get;set;} public string profile{get;set;} public string projection{get;set;} public string hash{get;set;}
    public double depth{get;set;} public bool live{get;set;}
 }
 static Job159 spec;
 static Dictionary<string,IModelDoc2> parts=new Dictionary<string,IModelDoc2>();
 static IModelDoc2 housing,mechanism,print;
 static void ReleaseModels(){
    foreach(var doc in new[]{print,mechanism,housing}.Concat(parts.Values)) {
      try{if(doc!=null&&app.GetDocumentCount()>0)Close(doc);}catch(Exception){}
    }
    parts.Clear();print=null;housing=null;mechanism=null;m=null;
 }
 static void Activate159(IModelDoc2 doc){
   int err=0;var got=(IModelDoc2)app.ActivateDoc3(doc.GetTitle(),false,2,ref err);
   Check(got!=null&&(err==0||err==2)&&String.Equals(got.GetPathName(),doc.GetPathName(),StringComparison.OrdinalIgnoreCase),"activate "+err);
   if(err==2){Force159(doc);Check(doc.Extension.NeedsRebuild2==0,"activation rebuild failed");}
 }
 static void Force159(IModelDoc2 doc){Check(doc.ForceRebuild3(false),"rebuild "+doc.GetTitle());}
 static void Resave159(IModelDoc2 doc){int e=0,w=0;Check(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"resave "+e+" "+w);}
 public static int Run159main(string[] args){
    Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    bool owned=false,restore=false,dim=false,auto=false;
    try{
       Check(args.Length==4,"plan output profile-file mode");
       outdir=Path.GetFullPath(args[1]);Check(!Directory.Exists(outdir),"fresh folder required");
       Check(Process.GetProcessesByName("SLDWORKS").Length==0,"another SolidWorks session is running");
       Check(File.Exists(Template("gb_part.prtdot"))&&File.Exists(Template("gb_a3.drwdot")),"missing templates");
       Directory.CreateDirectory(outdir);
       app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       Check(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"not an isolated SW 2025 session");
       owned=true;Log("studio pid="+app.GetProcessID());app.CommandInProgress=true;
       auto=app.GetUserPreferenceToggle(86);dim=app.GetUserPreferenceToggle(10);restore=true;
       app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
       var rules=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(args[2]));
       foreach(var p in json.Deserialize<Job159[]>(File.ReadAllText(args[0]))){
          Check(System.Text.RegularExpressions.Regex.IsMatch(p.name,"^[A-Za-z][A-Za-z0-9_-]{0,18}$"),"job name");
          spec=p;reg=rules[p.profile];us=reg.unit=="in";first=p.projection=="first";
          job=new Job{id=p.name,profile=p.profile,projection=p.projection,sourceHash=p.hash};
          Log("BEGIN "+p.name);
          home=Path.Combine(outdir,p.name);Directory.CreateDirectory(home);
          app.SetCurrentWorkingDirectory(home);
          try{RunCase(args[3]);}
          finally{ReleaseModels();}
          Check(app.GetDocumentCount()==0,"unclosed doc");
       }
       return 0;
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
