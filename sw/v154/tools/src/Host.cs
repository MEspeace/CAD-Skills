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
 static string outdir;
 static void Check(bool ok,string what){if(!ok)throw new InvalidOperationException(what);}
 static void Log(string s){Console.WriteLine(s);Console.Out.Flush();}
 static void Save(IModelDoc2 doc,string file){
    Check(!File.Exists(file),"refuse overwrite "+file);
    int e=0,w=0;
    bool ok=doc.Extension.SaveAs3(file,0,1,null,null,ref e,ref w);
    Log("Save "+file+" result="+ok+" errors="+e+" warnings="+w);
    Check(ok&&e==0&&w==0&&File.Exists(file),"save failed");
 }
 static void Close(IModelDoc2 doc){if(doc!=null)app.CloseDoc(doc.GetTitle());}
 static IModelDoc2 Open(string file,int type,bool regen=false){
    int e=0,w=0;
    var doc=(IModelDoc2)app.OpenDoc6(file,type,type==2?65:1,"",ref e,ref w);
    Log("open "+Path.GetFileName(file)+" errors="+e+" warnings="+w);
    if(doc==null||e!=0||(w!=0&&!(w==32&&regen&&type==2))){
       if(doc!=null)Close(doc);throw new InvalidOperationException("open failed "+e+" "+w);
    }
    return doc;
 }
 [STAThread] public static int Main(string[] args){
    Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    bool own=false;
    try{
       Check(args.Length>0&&System.Text.RegularExpressions.Regex.IsMatch(args[0],@"^[A-Za-z0-9_-]+$"),"need a fresh test directory");
       outdir=Path.GetFullPath(args[0]);
       Check(!Directory.Exists(outdir),"use a new directory");Directory.CreateDirectory(outdir);
       var existing=Process.GetProcessesByName("SLDWORKS").Select(q=>q.Id).ToList();Check(existing.Count==0,"batch needs unused session");
       Log("Start "+DateTime.Now+" existing="+existing.Count);
       app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       int id=app.GetProcessID();
       Log("PID="+id+" version="+app.RevisionNumber()+" visible="+app.Visible+" documents="+app.GetDocumentCount());
       Check(!existing.Contains(id)&&app.GetDocumentCount()==0&&app.RevisionNumber().StartsWith("33."),"Not a clean 2025 instance");
       Check(!app.Visible&&!app.UserControl,"Non-isolated session");own=true;app.CommandInProgress=true;
       Execute(args);
       Log("DONE");return 0;
    }catch(Exception ex){Log(ex.ToString());return 1;}
    finally{
       if(own&&!handedOff){

           app.CommandInProgress=false;
           if(app.GetDocumentCount()>0&&!app.UserControl&&!app.Visible){
             var docs=Arr(app.GetDocuments()).Cast<IModelDoc2>().ToList();
             if(docs.Count>0&&docs.All(x=>x.GetPathName().StartsWith(outdir+"\\",StringComparison.OrdinalIgnoreCase))){
               foreach(var sheet in docs.Where(x=>x.GetType()==3).ToList())Close(sheet);
               foreach(var m in Arr(app.GetDocuments()).Cast<IModelDoc2>().Where(x=>x.GetType()==2).ToList())Close(m);
               foreach(var part in Arr(app.GetDocuments()).Cast<IModelDoc2>().Where(x=>x.GetType()==1).ToList())Close(part);
             }
           }
           if(app.GetDocumentCount()==0){var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);app=null;GC.Collect();GC.WaitForPendingFinalizers();Log("Exited "+proc.WaitForExit(12000));}
           else Log("Visible instance left intact.");
       }
    }
 }
}
