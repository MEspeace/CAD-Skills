using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;
internal partial class Native {
 static JavaScriptSerializer js=new JavaScriptSerializer(){MaxJsonLength=16000000};
 static string home;
 static object[] Arr(object a){return a as object[]??new object[0];}
 static void Report(string stem,object data){
  using(var f=new FileStream(Path.Combine(home,stem+".json"),FileMode.CreateNew,FileAccess.Write)){
   byte[] bytes=System.Text.Encoding.UTF8.GetBytes(js.Serialize(data));f.Write(bytes,0,bytes.Length);
  }
 }
 static void Near(double a,double b,string why,double eps=1e-8){Check(!Double.IsNaN(a)&&Math.Abs(a-b)<=eps,why+" "+a+" != "+b);}
 static string Hash(string f){
  using(var alg=System.Security.Cryptography.SHA256.Create())
  using(var s=File.OpenRead(f))return BitConverter.ToString(alg.ComputeHash(s)).Replace("-","").ToLowerInvariant();
 }
 static void Local(IModelDoc2 doc,string file){
   Check(doc!=null&&string.Equals(Path.GetFullPath(doc.GetPathName()),file,StringComparison.OrdinalIgnoreCase),"wrong reference "+file);
 }
 static IEnumerable<IFeature> Tree(IModelDoc2 doc){
   for(var f=(IFeature)doc.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature())yield return f;
 }
 static IEnumerable<IView> Views(IDrawingDoc dr){
   for(var v=(IView)dr.GetFirstView();v!=null;v=(IView)v.GetNextView())yield return v;
 }
 static IEnumerable<IDisplayDimension> Marks(IFeature f){
   int max=0;
   for(var d=(IDisplayDimension)f.GetFirstDisplayDimension();d!=null;d=(IDisplayDimension)f.GetNextDisplayDimension(d)){
      Check(++max<=4096,"ambiguous display dimension cycle");yield return d;
   }
 }
 static string Key(IDimension param){return string.Join("@",param.FullName.Split('@').Take(2));}
 static void Persist(IModelDoc2 doc){
  int err=0,warn=0;
  var ok=doc.Save3(1,ref err,ref warn);Check(ok&&err==0&&warn==0,"native save "+err+" / "+warn);
 }
 static void Rebuild(IModelDoc2 model){
  Check(model.ForceRebuild3(false),"rebuild failure "+model.GetTitle());
  Check(model.Extension.GetWhatsWrongCount()==0,"rebuild warning "+model.GetTitle());
 }
 static string[] Rendered(IAnnotation an){
   var data=(IDisplayData)an.GetDisplayData();
   return Enumerable.Range(0,data.GetTextCount()).Select(i=>data.GetTextAtIndex(i)).ToArray();
 }
 static void Execute(string[] args){
    string previous=app.GetCurrentWorkingDirectory();
    try{
       if(args[1]=="repair"||args[1]=="source")Repair(args);
       else if(args[1]=="variant")Variants(args);
       else if(args[1]=="assemble")Assembly(args);
       else if(args[1]=="update")Update(args);
       else if(args[1]=="relocate")Relocate(args);
       else throw new ArgumentException("mode");
    }finally{app.SetCurrentWorkingDirectory(previous);}
 }
}
