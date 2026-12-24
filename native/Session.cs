using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Globalization;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

internal partial class Native {
 static ISldWorks app;
 static IModelDoc2 m;
 static string outdir;

 static string Template(string file){return Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.CommonApplicationData),@"SOLIDWORKS\SOLIDWORKS 2025\templates",file);}
 static void Check(bool ok,string what){if(!ok)throw new InvalidOperationException(what);}
 static void Log(string s){Console.WriteLine(s);Console.Out.Flush();}
 static IModelDoc2 New(string template,int size=0,double width=0,double height=0){
    string fn=Template(template);Check(File.Exists(fn),"template not found");
    var doc=(IModelDoc2)app.NewDocument(fn,size,width,height);Check(doc!=null,"NewDocument "+fn);Log("new "+doc.GetTitle());return doc;
 }
 static void Save(IModelDoc2 doc,string file){
    Check(!File.Exists(file),"refuse overwrite "+file);
    int e=0,w=0;
    bool ok=doc.Extension.SaveAs3(file,0,1,null,null,ref e,ref w);
    Log("Save "+file+" result="+ok+" errors="+e+" warnings="+w);
    Check(ok&&e==0&&w==0&&File.Exists(file),"save failed");
 }
 static void Close(IModelDoc2 doc){if(doc!=null)app.CloseDoc(doc.GetTitle());}
 static IModelDoc2 Open(string file,int type){
    int e=0,w=0;
    var doc=(IModelDoc2)app.OpenDoc6(file,type,1,"",ref e,ref w);
    Log("open "+Path.GetFileName(file)+" errors="+e+" warnings="+w);
    Check(doc!=null&&e==0&&w==0,"open failed");return doc;
 }
 static IEnumerable<IFeature> Tree(IModelDoc2 doc){
    for(IFeature f=(IFeature)doc.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature())yield return f;
 }

 [STAThread] public static int Main(string[] args){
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
       if(args.Length==4)VerifyMoved(args[0],args[2],args[3]);else RunAll(args[0],args[2]);return 0;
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
