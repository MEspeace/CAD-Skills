using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Globalization;
using SolidWorks.Interop.sldworks;
internal class Start157 {
 [STAThread] public static int Main(string[] args){return Native.Process157(args);}
}
internal partial class Native {
 static void Resave(IModelDoc2 doc){int e=0,w=0;Check(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"resave "+e+" "+w);}
 public static int Process157(string[] args){
    Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    bool owned=false,restore=false,dim=false,auto=false;
    try{
       Check(args.Length>=4,"input-root output profile-file mode [job ids]");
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
       restoreDim=dim;restoreAuto=auto;
       int failed=0;
       var regions=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(args[2]));
       var models=json.Deserialize<Spec157[]>(File.ReadAllText(Path.Combine(source,"jobs.json")));
       foreach(var s in models){
          Check(System.Text.RegularExpressions.Regex.IsMatch(s.id,"^[A-Za-z][A-Za-z0-9_-]{0,19}$"),"unsafe id");
          if(!args.Skip(4).Contains(s.id)&&args.Length>4)continue;
          Configure157(s,regions[s.profile]);Log("BEGIN "+s.id);
          try{
            if(args[3]=="cold")Cold157(source,false);
            else if(args[3]=="fault")Cold157(source,true);
            else if(args[3]=="test"||args[3]=="watch"||args[3]=="online")Live157(args[3]=="watch",args[3]!="test",source);
            else throw new ArgumentException("mode");
            if(interactive)return 0;
            Check(app.GetDocumentCount()==0,"documents not closed");
          }catch(Exception ex){
             Log("HOLD "+s.id+" "+ex);
             if(interactive)throw;
             if(app.GetDocumentCount()!=0)throw;
             failed++;
          }
       }
       return failed==0?0:1;
    }catch(Exception e){Log(e.ToString());return 1;}
    finally{
       if(owned&&!interactive){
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
