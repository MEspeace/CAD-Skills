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
 static bool audit,links;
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
    bool own=false,restore=false,prev=true,scale=true;
    try{
       Check(args.Length>0&&System.Text.RegularExpressions.Regex.IsMatch(args[0],@"^[A-Za-z0-9_-]+$"),"need a fresh test directory");
       outdir=Path.GetFullPath(args[0]);
       links=args.Skip(1).Contains("--links");audit=links||args.Skip(1).Contains("--check");args=args.Where(a=>a!="--check"&&a!="--links").ToArray();
       ReadHelical(args);
       if(audit)Check(Directory.Exists(outdir),"no audit folder");
       else{Check(!Directory.Exists(outdir),"use new run ID");Directory.CreateDirectory(outdir);}
       if(mode!=null&&!audit)Records();
       if(mode=="helical-record")return 0;
       var existing=Process.GetProcessesByName("SLDWORKS").Select(q=>q.Id).ToList();
       Log("Start "+DateTime.Now+" existing="+existing.Count);
       Check(existing.Count==0,"clean COM session required by this batch");
       app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       int id=app.GetProcessID();
       Log("PID="+id+" version="+app.RevisionNumber()+" visible="+app.Visible+" documents="+app.GetDocumentCount());
       Check(!existing.Contains(id)&&app.GetDocumentCount()==0&&app.RevisionNumber().StartsWith("33."),"Not a clean 2025 instance");
       Check(!app.Visible&&!app.UserControl,"requires background session");
       own=true;app.CommandInProgress=true;
       if(!audit){scale=app.GetUserPreferenceToggle(86);prev=app.GetUserPreferenceToggle(10);restore=true;
       app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);}
       if(mode!=null)HelicalRun();else Execute(args);
       Log("DONE");return 0;
    }catch(Exception ex){Log(app==null&&ex is ArgumentException?ex.Message:ex.ToString());return 1;}
    finally{
       if(own){
           if(restore){app.SetUserPreferenceToggle(10,prev);app.SetUserPreferenceToggle(86,scale);}
           app.CommandInProgress=false;
           if(app.GetDocumentCount()==0){
              var proc=Process.GetProcessById(app.GetProcessID());
              m=null;sm=null;op=null;sk=null;planes=null;
              app.ExitApp();Marshal.FinalReleaseComObject(app);app=null;GC.Collect();GC.WaitForPendingFinalizers();
              Log("EXIT pid="+proc.Id+" clean="+proc.WaitForExit(15000));
           }
           else Log("Visible instance left intact.");
       }
    }
 }
}
