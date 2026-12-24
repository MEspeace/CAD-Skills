using System;
using System.IO;
using System.Threading;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Globalization;
using System.Web.Script.Serialization;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

public class ReadEt {
 static void Need(bool yes,string msg){if(!yes)throw new InvalidOperationException(msg);}
 static string R(double x){Need(!Double.IsInfinity(x)&&!Double.IsNaN(x),"invalid number");return x.ToString("R",CultureInfo.InvariantCulture);}
 static readonly JavaScriptSerializer J=new JavaScriptSerializer(){MaxJsonLength=64000000};
 static void Read(ISldWorks app,string path,string outdir) {
    string file=Path.GetFullPath(path);string id=Path.GetFileNameWithoutExtension(file);
    int kind=String.Equals(Path.GetExtension(file),".SLDASM",StringComparison.OrdinalIgnoreCase)?2:1;
    Need(kind==2||String.Equals(Path.GetExtension(file),".SLDPRT",StringComparison.OrdinalIgnoreCase),"extension");
    int e=0,w=0;
    var doc=(IModelDoc2)app.OpenDoc6(file,kind,kind==2?67:3,"",ref e,ref w);
    Need(doc!=null,"read error "+e);
    try{
      Need(e==0&&(w==0||w==32),"load diagnostic "+e+" / "+w);
      if(w==32||doc.Extension.NeedsRebuild2!=0){
        Console.WriteLine("In memory rebuild "+id+" loadWarning="+w);
        Need(doc.ForceRebuild3(false),"failed rebuild");
      }
      Need(doc.Extension.NeedsRebuild2==0,"stale model");
      var cfg=doc.ConfigurationManager.ActiveConfiguration.Name;
      var components=new List<object>();var features=new List<object>();
      if(kind==2){
        foreach(IComponent2 c in (object[])((IAssemblyDoc)doc).GetComponents(false)){
          var xf=(IMathTransform)c.Transform2;var child=(IModelDoc2)c.GetModelDoc2();
          Need(xf!=null&&child!=null&&!c.IsSuppressed(),"incomplete assembly");
          string childfile=Path.GetFullPath(c.GetPathName());
          Need(String.Equals(Path.GetDirectoryName(file),Path.GetDirectoryName(childfile),StringComparison.OrdinalIgnoreCase),"non-local dependency");
          Need(c.ReferencedConfiguration==child.ConfigurationManager.ActiveConfiguration.Name,"configuration mismatch");
          var data=((double[])xf.ArrayData).Select(R).ToArray();
          components.Add(new{instance=c.Name2,definition=Path.GetFileName(childfile),config=c.ReferencedConfiguration,transform=data});
        }
      }
      var dims=new List<object>(); var keys=new HashSet<string>();
      for(IFeature f=(IFeature)doc.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature()){
        var t=f.GetTypeName2();features.Add(new{name=f.Name,type=t});
        var dd=(IDisplayDimension)f.GetFirstDisplayDimension();int n=0;
        while(dd!=null){
          Need(++n<10000,"dimension enumeration");
          var p=(IDimension)dd.GetDimension2(0);
          if(p!=null&&keys.Add(p.FullName)){
            int type=dd.Type2;
            dims.Add(new{feature=f.Name,id=p.FullName,typecode=type,raw=R(p.SystemValue)});
          }
          dd=(IDisplayDimension)f.GetNextDisplayDimension(dd);
        }
      }
      var dataOut=new{file=Path.GetFileName(file),kind,load_warning=w,config=cfg,unit_enum=doc.Extension.GetUserPreferenceInteger(47,0),components,features,dims};
      string target=Path.Combine(outdir,id+".json");
      using(var stream=new FileStream(target,FileMode.CreateNew))using(var writer=new StreamWriter(stream,new System.Text.UTF8Encoding(false)))writer.Write(J.Serialize(dataOut));
      Console.WriteLine(id+" dimensions="+dims.Count+" components="+components.Count);
    }finally{if(!app.Visible)app.CloseDoc(doc.GetTitle());}
 }
 [STAThread] public static int Main(string[] argv){
   Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
   ISldWorks app=null;bool owned=false;
   try{
     Need(argv.Length>1&&Process.GetProcessesByName("SLDWORKS").Length==0,"need files and a private SW session");
     Need(!Directory.Exists(argv[0]),"fresh output required");Directory.CreateDirectory(argv[0]);
     app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
     Need(!app.Visible&&!app.UserControl&&app.GetDocumentCount()==0&&app.RevisionNumber().StartsWith("33."),"session not isolated");
     owned=true;app.CommandInProgress=true;
     foreach(string file in argv.Skip(1)){Need(!app.Visible&&app.GetDocumentCount()==0,"session in use");Read(app,file,argv[0]);}
     return 0;
   }catch(Exception err){Console.WriteLine(err);return 1;}
   finally{
     if(owned){app.CommandInProgress=false;
       if(app.GetDocumentCount()==0&&!app.Visible){
          var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);
          GC.Collect();GC.WaitForPendingFinalizers();Console.WriteLine("Process exit "+proc.WaitForExit(20000));
       }
     }
   }
 }
}
