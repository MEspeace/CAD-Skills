using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Security.Cryptography;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;
public class NativeRead {
 static ISldWorks app;
 static bool hq;
 static JavaScriptSerializer json=new JavaScriptSerializer{MaxJsonLength=64000000};
 static void Need(bool cond,string msg){if(!cond)throw new Exception(msg);}
 static string Hash(string p){using(var s=File.OpenRead(p))using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(s)).Replace("-","").ToLowerInvariant();}
 static object Evidence(IView view,string folder,string model,string hash){
    var part=(IModelDoc2)view.ReferencedDocument;
    Need(part!=null&&Path.GetDirectoryName(part.GetPathName()).Equals(folder,StringComparison.OrdinalIgnoreCase),"missing model");
    var reference=part.GetPathName();Need(reference.Equals(model,StringComparison.OrdinalIgnoreCase),"wrong reference");
    var display_mode=view.GetDisplayMode2();var tangent_mode=view.GetDisplayTangentEdges2();
    int visible=0,silhouettes=0,hiddenCount=-1;string error="";
    int components=0;
    bool skip=System.Environment.GetEnvironmentVariable("READ182_QUICK")=="1";
    if(skip){visible=-1;silhouettes=-1;components=view.GetVisibleComponentCount();}
    else try{
        var list=(object[])view.GetVisibleComponents()??new object[0];components=list.Length;
        foreach(Component2 c in list){
            visible+=view.GetVisibleEntityCount2(c,1);silhouettes+=view.GetVisibleEntityCount2(c,4);
        }
        hiddenCount=view.GetHiddenEdgeCount();
    }catch(Exception e){error=e.GetType().Name;visible=-1;}
    double[] data=null;int count=0,required=0;int refs=0;
    Console.WriteLine("read curves "+view.GetName2()+" skip edge census="+skip);
    try{
       count=view.GetPolyLineCount5(1,out required);
       Console.WriteLine("read count="+count);
       object arr;var entries=view.GetPolylines7(1,out arr) as object[];
       refs=entries==null?0:entries.Length;data=arr as double[];
    }catch(Exception e){error+=" "+e.GetType().Name;}
    Console.WriteLine(view.GetName2()+" mode="+display_mode+" tangent="+tangent_mode+" visible="+visible+" count="+count+" raw="+(data==null?-1:data.Length)+" refs="+refs+" error="+error);
    return new{name=view.GetName2(),transform=(double[])view.ModelToViewTransform.ArrayData,outline=view.GetOutline(),scale=view.ScaleDecimal,
     source=Path.GetFileName(reference),model_sha256=hash,config=view.ReferencedConfiguration,orientation=view.GetOrientationName(),
     display_mode,display_name=((swDisplayMode_e)display_mode).ToString(),tangent_mode,tangent_name=((swDisplayTangentEdges_e)tangent_mode).ToString(),
     show_hidden=display_mode==1||display_mode==5,shaded=display_mode==3||display_mode==7,faceted=view.GetFacettedHlrDisplay(),parent_mode=view.GetUseParentDisplayMode(),
     shaded_edges=view.GetDisplayEdgesInShadedMode(),components,visible_edges=visible,silhouettes,hidden_edges_overrides=hiddenCount,polyline_count=count,required,refs,raw=data,error};
 }
 static void Run(string p,string dest){
    string file=Path.GetFullPath(p);Need(File.Exists(file)&&file.EndsWith(".SLDDRW",StringComparison.OrdinalIgnoreCase),"file");
    string sig=Hash(file);
    var model=Path.ChangeExtension(file,"SLDPRT");if(!File.Exists(model))model=Path.ChangeExtension(file,"SLDASM");
    string hash=Hash(model);
    int e=0,w=0;var doc=(IModelDoc2)app.OpenDoc6(file,3,3,"",ref e,ref w);
    Need(doc!=null,"open "+e);
    try{
       Need(e==0&&(w==0||w==32)&&doc.ForceRebuild3(false)&&doc.Extension.NeedsRebuild2==0,"stale");
       doc.ViewZoomtofit2();
       List<object> views=new List<object>();var dr=(IDrawingDoc)doc;var head=(IView)dr.GetFirstView();
       for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView())views.Add(Evidence(v,Path.GetDirectoryName(file),model,hash));
       Need(views.Count>0,"views");
       string name=Path.GetFileNameWithoutExtension(file);
       if(hq){
           bool quality=app.GetUserPreferenceToggle(400),splines=app.GetUserPreferenceToggle(358);
           try{
             app.SetUserPreferenceToggle(400,true);app.SetUserPreferenceToggle(358,true);
             Need(app.GetUserPreferenceToggle(400)&&app.GetUserPreferenceToggle(358),"HQ and splines");
             int errors=0,warnings=0;
             Need(doc.Extension.SaveAs3(Path.Combine(dest,name+".dxf"),0,1,null,null,ref errors,ref warnings)&&errors==0&&warnings==0,"DXF export");
           }finally{app.SetUserPreferenceToggle(400,quality);app.SetUserPreferenceToggle(358,splines);}
       }
       using(var writer=new StreamWriter(new FileStream(Path.Combine(dest,name+".json"),FileMode.CreateNew),new System.Text.UTF8Encoding(false))){
           writer.Write(json.Serialize(new{source=Path.GetFileName(file),sha256=sig,views,warning=w,approved=false}));
       }
    }finally{app.CloseDoc(doc.GetTitle());}
    Need(Hash(file)==sig&&Hash(model)==hash,"source changed");
 }
 [STAThread]public static int Main(string[] args){
    bool own=false;System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
    try{
       Need(args.Length>1&&!Directory.Exists(args[0])&&Process.GetProcessesByName("SLDWORKS").Length==0,"fresh directory and idle SW required");
       hq=System.Environment.GetEnvironmentVariable("READ182_HQ")=="1";Directory.CreateDirectory(args[0]);app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
       Need(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"private session required");
       own=true;app.CommandInProgress=true;Console.WriteLine("PID="+app.GetProcessID());
       foreach(string arg in args.Skip(1)){
          Need(app.GetDocumentCount()==0&&!app.Visible,"SW busy");
          Run(arg,args[0]);
          GC.Collect();GC.WaitForPendingFinalizers();
       }
       return 0;
    }catch(Exception err){Console.WriteLine(err);return 1;}
    finally{
       if(own){app.CommandInProgress=false;if(app.GetDocumentCount()==0&&!app.Visible){
          var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);
          GC.Collect();GC.WaitForPendingFinalizers();Console.WriteLine("exit "+proc.WaitForExit(20000));}}
    }
 }
}
