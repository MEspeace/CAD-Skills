using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 public class Job{
  public string id, file, configuration, sha256, drawingSha256;
  public bool drawing;
  public Change[] changes;
 }
 public class Change {public string selector,unit; public double from,to; public int? ownerId;}
 #pragma warning restore 0649
 static readonly JavaScriptSerializer js=new JavaScriptSerializer(){MaxJsonLength=16000000};
 static string home,part,sheet,mode;
 static Job spec;
 static bool probe{get{return mode=="inspect";}}
 static object[] Arr(object a){return a as object[]??new object[0];}
 static void Report(string stem,object data){
  string p=Path.Combine(home,stem+".json");
  using(var f=new FileStream(p,FileMode.CreateNew,FileAccess.Write)){
   var bytes=System.Text.Encoding.UTF8.GetBytes(js.Serialize(data));
   f.Write(bytes,0,bytes.Length);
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
 static string Key(IDimension param){
   return string.Join("@",param.FullName.Split('@').Take(2));
 }
 static int Unit(IModelDoc2 doc){return doc.Extension.GetUserPreferenceInteger(47,0);}
 static double[] Extremes(IBody2 b){
  var limits=new List<double>();
  for(int axis=0;axis<3;axis++)foreach(int sign in new[]{-1,1}){
   double x,y,z;
   Check(b.GetExtremePoint(axis==0?sign:0,axis==1?sign:0,axis==2?sign:0,out x,out y,out z),"extreme point");
   limits.Add(1000*(axis==0?x:axis==1?y:z));
  }
  return limits.ToArray();
 }
 static void Persist(IModelDoc2 doc){
  int err=0,warn=0;Check(doc.Save3(1,ref err,ref warn)&&err==0&&warn==0,"native save "+err+" / "+warn);
 }
 static bool LengthType(int t){return new[]{2,5,6,11,12,14,15}.Contains(t);}
 static string[] Rendered(IAnnotation an){
   var data=(IDisplayData)an.GetDisplayData();
   return Enumerable.Range(0,data.GetTextCount()).Select(i=>data.GetTextAtIndex(i)).ToArray();
 }
 static Dictionary<string,IDimension> Catalog(IModelDoc2 m,string tag){
   Local(m,part);
   string config=m.ConfigurationManager.ActiveConfiguration.Name;
   int configCount=m.GetConfigurationCount();
   if(!probe)Check(configCount==1&&config==spec.configuration,"active configuration");
   bool hasTable=m.Extension.HasDesignTable();
   var variables=(IEquationMgr)m.GetEquationMgr();
   bool linkedEquations=variables.LinkToFile;
   var depend=Arr(m.GetDependencies2(false,false,false)).Select(x=>Convert.ToString(x)).ToArray();
   if(!probe)Check(!hasTable&&!linkedEquations&&depend.Length==0&&variables.GetCount()==0,"design table, equation or external link");
   Check(m.ForceRebuild3(false),"model rebuild");
   variables=(IEquationMgr)m.GetEquationMgr();
   if(!probe)Check(m.Extension.GetWhatsWrongCount()==0,"model rebuild diagnostics");
   var seen=new HashSet<string>();
   var tree=new List<object>();var dims=new List<object>();var paramsByName=new Dictionary<string,IDimension>();
   var eqs=Enumerable.Range(0,variables.GetCount()).Select(i=>variables.get_Equation(i)).ToArray();
   var allValues=new Dictionary<string,double>();
   foreach(var f in Tree(m)){
      string kind=f.GetTypeName2();
      bool warning=false;int err=f.GetErrorCode2(out warning);
      int constraint=0;
      if(kind=="ProfileFeature"||kind=="3DProfileFeature"){
       var sk=f.GetSpecificFeature2() as ISketch;
       if(sk!=null)constraint=sk.GetConstrainedStatus();
      }
      var keys=new List<string>();
      foreach(var dd in Marks(f)){
       IDimension p=dd.GetDimension2(0);if(p==null)continue;
       string key=Key(p);
       if(!seen.Add(key))continue;
       int type=p.GetType(),display=dd.Type2;
       bool linked=dd.IsLinked;
       int driven=p.DrivenState;
       bool ro=p.ReadOnly;
       var owner=(IFeature)p.GetFeatureOwner();
       int ownerId=owner==null?-1:owner.GetID();
       bool editable=!hasTable&&!linkedEquations&&!ro&&driven==2&&!linked&&type==0&&LengthType(display)&&eqs.Length==0&&configCount==1&&depend.Length==0;
       allValues.Add(key,p.SystemValue);
       keys.Add(key);
       dims.Add(new{key,ownerId,full=p.FullName,si=p.SystemValue,type,display,driven,linked,readOnly=ro,candidate=editable,prefix=dd.GetText(1)});
       if(editable)paramsByName.Add(key,p);
      }
      tree.Add(new{kind,name=f.Name,constraint,warning,err,keys});
      if(!probe)Check(err==0&&!warning,"feature issue: "+f.Name);
   }
   int status=0;
   var properties=(double[])m.Extension.GetMassProperties2(2,out status,false);
   Check(status==0&&properties!=null,"mass property failure");
   var bodies=Arr(((IPartDoc)m).GetBodies2(0,false)).Cast<IBody2>().ToList();
   var solid=bodies.Select(b=>new {name=b.Name,faces=b.GetFaceCount(),edges=b.GetEdgeCount(),extrema=Extremes(b),
       cylinders=Arr(b.GetFaces()).Cast<IFace2>().Select(f=>(ISurface)f.GetSurface()).Where(s=>s.IsCylinder()).Select(s=>(double[])s.CylinderParams).ToArray()}).ToList();
   string topology=js.Serialize(tree);
   if(tag=="before"){
       originalTree=topology;originalDims=allValues;
   }else if(tag=="edited"||tag=="after"){
       Check(originalTree==topology,"feature order, type, warning or constraint changed");
       Check(originalDims.Count==allValues.Count,"parameter count");
       foreach(var x in originalDims)Near(allValues[x.Key],targets.ContainsKey(x.Key)?targets[x.Key]:x.Value,"drive "+x.Key);
   }
   if(tag=="edited")editedVolume=properties[3]*1e9;
   if(tag=="after")Near(properties[3]*1e9,editedVolume,"volume changed on reopen",.0001);
   currentDims=allValues;
   Report(tag+"-part",new{id=spec.id,filename=Path.GetFileName(part),config,configCount,unit=Unit(m),tree,dims,depend,eqs,hasTable,linkedEquations,solid,volume=properties[3]*1e9});
   if(!probe)Check(bodies.Count==1&&depend.Length==0&&eqs.Length==0,"unsupported dependencies, equations or body count");
   return paramsByName;
 }
 static void Drawing(IModelDoc2 doc,string tag){
   Local(doc,sheet);
   var dr=(IDrawingDoc)doc;Check(!dr.IsDetailingMode()&&!doc.IsOpenedViewOnly(),"unresolved drawing");
   Check(doc.ForceRebuild3(false),"drawing rebuild");
   Check(dr.GetSheetCount()==1,"single sheet required");
   var properties=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
   var views=Views(dr).ToList();
   var notes=Arr(views[0].GetNotes()).Cast<INote>().Select(n=>n.GetText()).ToArray();
   var records=new List<object>();var references=new HashSet<string>();
   foreach(var v in views.Skip(1)){
     Local(v.ReferencedDocument,part);
     Check(v.ReferencedConfiguration==v.ReferencedDocument.ConfigurationManager.ActiveConfiguration.Name,"sheet configuration");
     var dims=new List<object>();
     foreach(var dd in Arr(v.GetDisplayDimensions()).Cast<IDisplayDimension>()){
      var an=(IAnnotation)dd.GetAnnotation();if(an.Visible==3)continue;
      var p=dd.GetDimension2(0);
      Check(p!=null&&!an.IsDangling(),"dangling annotation");
      var text=Rendered(an);
      if(!probe){
       string key=Key(p);
       Check(!dd.GetOverride()&&dd.ShowDimensionValue,"overridden "+key);
       Check(currentDims.ContainsKey(key),"non-model annotation "+key);
       Near(p.SystemValue,currentDims[key],"model/drawing difference "+key);
       if(p.GetType()==0)DisplayCheck(Unit(doc),dd.GetText(1),text,p.SystemValue,key);
       references.Add(key);
      }
      dims.Add(new{key=Key(p),name=p.Name,si=p.SystemValue,prefix=dd.GetText(1),text,hard=dd.GetOverride(),show=dd.ShowDimensionValue,kind=dd.Type2});
     }
     records.Add(new{view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,
       outline=(double[])v.GetOutline(),mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,dims,configuration=v.ReferencedConfiguration});
   }
   if(mode=="apply")foreach(var key in targets.Keys)Check(references.Contains(key),"missing dimension on sheet "+key);
   Report(tag+"-drawing",new {id=spec.id,unit=Unit(doc),standard=doc.Extension.GetUserPreferenceInteger(13,0),properties,notes,views=records});
 }
 static void Execute(string[] args){
  Check(args.Length>=3,"new-output jobs.json inspect|apply|links [ids]");
  mode=args[2]; Check(new[]{"inspect","apply","links"}.Contains(mode),"operation");
  var jobs=js.Deserialize<Job[]>(File.ReadAllText(args[1]));
  foreach(var j in jobs){
   if(args.Length>3&&!args.Skip(3).Contains(j.id))continue;
   spec=j; Check(Regex.IsMatch(j.id,@"^[A-Za-z0-9_-]{1,80}$"),"id");
   home=Path.Combine(outdir,j.id);
   Check(!Directory.Exists(home),"duplicate job");
   Directory.CreateDirectory(home);
   string file=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[1])),j.file));
   Check(File.Exists(file)&&Path.GetExtension(file).ToUpperInvariant()==".SLDPRT","input");
   string drw=Path.ChangeExtension(file,".SLDDRW");
   Check(Hash(file)==j.sha256&&(!j.drawing||Hash(drw)==j.drawingSha256),"revision");
   part=Path.Combine(home,Path.GetFileName(file));sheet=Path.Combine(home,Path.GetFileName(drw));
   File.Copy(file,part);if(j.drawing)File.Copy(drw,sheet);
   var old=app.GetCurrentWorkingDirectory();app.SetCurrentWorkingDirectory(home);
   try{RunOne();Check(app.GetDocumentCount()==0,"unexpected open document");}
   finally{app.SetCurrentWorkingDirectory(old);}
   Check(Hash(file)==j.sha256&&(!j.drawing||Hash(drw)==j.drawingSha256),"source changed");
   Log("OK "+j.id);
  }
 }
 static Dictionary<string,double> targets=new Dictionary<string,double>(),originalDims,currentDims;
 static double editedVolume;
 static string originalTree;
 static void DisplayCheck(int u,string prefix,string[] words,double si,string key){
   Check(u==0||u==3,"unsupported linear units");
   string actual=String.Concat(words).Replace(" ","").Replace(',','.');
   string lead=prefix.Replace(" ","");
   Check(actual.StartsWith(lead,StringComparison.Ordinal),"changed prefix "+key);
   string number=actual.Substring(lead.Length);
   Check(Regex.IsMatch(number,@"^-?(?:\d+(?:\.\d+)?|\.\d+)$"),"unsupported dimension "+number);
   int n=number.IndexOf('.');int digits=n<0?0:number.Length-n-1;
   Check(digits<=10,"precision");
   double shown=double.Parse(number,System.Globalization.CultureInfo.InvariantCulture);
   Near(shown,si*1000/(u==3?25.4:1),"stale displayed dimension "+key,Math.Pow(10,-digits)*.5+1e-9);
 }
 static void Prepare(Dictionary<string,IDimension> legal){
   Check(spec.changes!=null&&spec.changes.Length>0,"empty change set");
   foreach(var t in spec.changes){
    Check(!string.IsNullOrWhiteSpace(t.selector),"no selector");
    string key=t.selector;
    if(!key.Contains("@")){
      var matches=originalDims.Keys.Where(k=>k.Split('@')[0]==key).ToArray();
      Check(matches.Length==1,"unresolved or nonunique selector "+key);key=matches[0];
    }
    Check(legal.ContainsKey(key)&&!targets.ContainsKey(key),"not a unique editable length "+key);
    if(t.ownerId.HasValue){
      var owner=(IFeature)legal[key].GetFeatureOwner();
      Check(owner!=null&&owner.GetID()==t.ownerId.Value,"owner ID mismatch "+key);
    }
    Check(t.unit=="mm"||t.unit=="in","explicit mm or in required");
    double unit=t.unit=="mm"?.001:.0254;
    Near(legal[key].SystemValue,t.from*unit,"wrong revision value "+key,1e-9);
    Check(t.to>0&&!double.IsInfinity(t.to)&&Math.Abs(t.to-t.from)*unit>1e-8,"invalid target");
    targets.Add(key,t.to*unit);
   }
   Report("resolved",targets);
 }
 static void Capture(string tag){
  var m=Open(part,1);string title=m.GetTitle();
  try{
   var catalog=Catalog(m,tag);
   if(mode=="apply"&&tag=="before")Prepare(catalog);
   Save(m,Path.Combine(home,tag+".step"));
   if(spec.drawing){
    var dr=Open(sheet,3);
    try{
     Drawing(dr,tag);
     Save(dr,Path.Combine(home,tag+".dxf"));
     Save(dr,Path.Combine(home,tag+".pdf"));
    }finally{Close(dr);}
   }
  }finally{if(app.GetDocumentCount()>0)app.CloseDoc(title);}
  Check(app.GetDocumentCount()==0,"unreleased file");
 }
 static void Moved(){
  // Resolve from the drawing alone, without a preloaded part.
  var doc=Open(sheet,3);
  try{
     var v=Views((IDrawingDoc)doc).Skip(1).First();
     Local(v.ReferencedDocument,part);
     Catalog(v.ReferencedDocument,"moved");Drawing(doc,"moved");
  }finally{Close(doc);}
 }
 static void RunOne(){
  targets.Clear();
  if(mode=="links"){Check(spec.drawing,"links need a pair");Moved();return;}
  Capture("before");
  if(mode!="apply")return;
  var m=Open(part,1);
  try{
   Local(m,part);
   Check(m.ConfigurationManager.ActiveConfiguration.Name==spec.configuration,"configuration drift");
   foreach(var edit in targets){
    var d=(IDimension)m.Parameter(edit.Key);
    Check(d!=null&&Key(d)==edit.Key&&!d.ReadOnly&&d.DrivenState==2&&d.GetType()==0,"unwritable "+edit.Key);
    Near(d.SystemValue,originalDims[edit.Key],"unexpected prior value");
    Check(d.SetSystemValue3(edit.Value,1,null)==0,"set value "+edit.Key);
   }
   Catalog(m,"edited");Persist(m);
  }finally{Close(m);}
  if(spec.drawing){
   var dr=Open(sheet,3);
   try{Drawing(dr,"updated");Persist(dr);}finally{Close(dr);}
  }
  Capture("after");
 }
}
