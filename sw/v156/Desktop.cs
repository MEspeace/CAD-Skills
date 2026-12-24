using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Globalization;
using SolidWorks.Interop.sldworks;
internal class Start156 {
 [STAThread] public static int Main(string[] args){return Native.Process156(args);}
}
internal partial class Native {
 static void Resave(IModelDoc2 doc){int e=0,w=0;Check(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"resave "+e+" "+w);}
 public static int Process156(string[] args){
    Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    bool owned=false,restore=false,dim=false,auto=false;
    try{
       Check(args.Length>=3,"input-root output profile-file [job ids]");
       outdir=Path.GetFullPath(args[1]);Check(!Directory.Exists(outdir),"fresh folder required");
       Check(Process.GetProcessesByName("SLDWORKS").Length==0,"another SolidWorks session is running");
       Check(File.Exists(Template("gb_a3.drwdot")),"missing template");
       Directory.CreateDirectory(outdir);
       app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       Check(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"not an isolated SW 2025 session");
       owned=true;Log("studio pid="+app.GetProcessID());app.CommandInProgress=true;
       auto=app.GetUserPreferenceToggle(86);dim=app.GetUserPreferenceToggle(10);restore=true;
       app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
       var source=Path.GetFullPath(args[0]);
       var jobs=json.Deserialize<Job[]>(File.ReadAllText(Path.Combine(source,"jobs.json")));
       var regions=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(args[2]));
       foreach(Job j in jobs){
          Check(System.Text.RegularExpressions.Regex.IsMatch(j.id,"^[A-Za-z][A-Za-z0-9_-]{0,19}$"),"job id");
          bool cold=args.Contains("--reopen"),fault=args.Contains("--fault");
          if(!cold&&!fault&&args.Length>3&&!args.Skip(3).Contains(j.id))continue;
          job=j;reg=regions[job.profile];us=reg.unit=="in";first=job.projection=="first";kind=job.family=="tray"?"Case":job.family;
          for(int i=0;i<job.states.Length;i++){
             if(fault&&i==0)continue;
             string name=j.id+(i==0?"_A":"_B");
             home=Path.Combine(outdir,name); Directory.CreateDirectory(home);
             path=Path.Combine(home,name+".SLDPRT");Log("BEGIN "+name);app.SetCurrentWorkingDirectory(home);
             if(cold||fault){
                state=j.states[i];Plan();
                var old=Path.Combine(source,"models",name,name+".SLDPRT");
                if(cold){
                   path=old;app.SetCurrentWorkingDirectory(Path.GetDirectoryName(old));Inspect156(name,false);
                }else{
                   File.Copy(old,path);
                   File.Copy(Path.ChangeExtension(old,".SLDDRW"),Path.ChangeExtension(path,".SLDDRW"));
                   Fault156(name);
                }
                Check(app.GetDocumentCount()==0,"unexpected remaining documents");Log((cold?"COLD ":"FAULT ")+name);
                continue;
             }
             state=j.states[0];Plan();
             File.Copy(Path.Combine(source,"models",j.id+"_A",j.id+"_A.SLDPRT"),path);
             m=Open(path,1);
             try{Create156(name);}finally{if(app.GetDocumentCount()>0)Close(m);}
             if(i>0){
                var prior=dims;state=j.states[i];Plan();
                m=Open(path,1);
                try{Edit(prior);Resave(m);}finally{Close(m);}
                Inspect156(name,true);
             }
             Inspect156(name,false);Check(app.GetDocumentCount()==0,"remaining documents");
             Log("SAVED "+name);
          }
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
