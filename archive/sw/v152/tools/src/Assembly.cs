using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 class Assemblage {public string name;public Member[] members; public double scale; public bool inch,third;public int standard;}
 class Member {public string file,hash,configuration;public double[] xyz,rotation;}
 #pragma warning restore 0649
 static IModelDoc2 NewDoc(string template,int size=0){
  string p=Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.CommonApplicationData),@"SOLIDWORKS\SOLIDWORKS 2025\templates",template);
  Check(File.Exists(p),"missing template");
  var m=(IModelDoc2)app.NewDocument(p,size,size==0?0:.42,size==0?0:.297);Check(m!=null,"template failure");return m;
 }
 static void Activate(IModelDoc2 m){
   int err=0;var got=(IModelDoc2)app.ActivateDoc3(m.GetTitle(),false,1,ref err);Check(got!=null&&err==0,"activate "+err);
 }
 static double[] Matrix(Member m){
   Check(m.xyz.Length==3&&m.rotation.Length==9&&m.xyz.Concat(m.rotation).All(n=>!double.IsNaN(n)&&!double.IsInfinity(n)),"placement data");
   var r=m.rotation;
   for(int i=0;i<3;i++)for(int j=0;j<3;j++)Near(Enumerable.Range(0,3).Sum(n=>r[3*i+n]*r[3*j+n]),i==j?1:0,"rigid transform required");
   Near(r[0]*(r[4]*r[8]-r[5]*r[7])-r[1]*(r[3]*r[8]-r[5]*r[6])+r[2]*(r[3]*r[7]-r[4]*r[6]),1,"non-right-handed transform");
   return r.Concat(m.xyz.Select(x=>x/1000)).Concat(new double[]{1,0,0,0}).ToArray();
 }
 static void SetUnits(IModelDoc2 m,Assemblage job){
   var ext=m.Extension;
   ext.SetUserPreferenceInteger(13,0,job.standard);
   ext.SetUserPreferenceInteger(263,0,job.inch?3:5);
   ext.SetUserPreferenceInteger(49,0,job.inch?4:2);
   Check(ext.GetUserPreferenceInteger(47,0)==(job.inch?3:0),"assembly units");
 }
 static void CheckAsm(IModelDoc2 doc,Assemblage job,string tag){
    var a=(IAssemblyDoc)doc;Check(!a.HasUnloadedComponents(),"missing components");
    Rebuild(doc);
    var rebuild=doc.Extension.NeedsRebuild2;Log("needsRebuild="+rebuild);Check(rebuild==0,"unresolved rebuild state");
    var components=Arr(a.GetComponents(true)).Cast<IComponent2>().ToArray();
    Check(components.Length==job.members.Length,"count");
    var todo=new List<Member>(job.members);
    var records=new List<object>();
    foreach(var c in components){
     Check(c.IsFixed()&&!c.IsVirtual&&c.GetSuppression2()>0,"unknown component state");
     string name=Path.GetFileName(c.GetPathName());var model=(IModelDoc2)c.GetModelDoc2();
     Local(model,Path.Combine(home,name));
     var tx=(double[])c.Transform2.ArrayData;
     var match=todo.Where(m=>Path.GetFileName(m.file)==name&&m.configuration==c.ReferencedConfiguration&&Matrix(m).Take(13).Zip(tx,(x,y)=>Math.Abs(x-y)).Max()<1e-8).ToList();
     Log("Member "+c.Name2+" "+c.ReferencedConfiguration+" "+String.Join(",",tx));
     Check(match.Count==1,"ambiguous or missing occurrence "+name);todo.Remove(match[0]);
     object info=null;var bodies=Arr(c.GetBodies3(0,out info)).Cast<IBody2>().ToList();
     Check(bodies.Count==1,"single solid required in each child");
     var faces=bodies.First().GetFaceCount();Check(faces>0,"invalid body");
     records.Add(new{instance=c.Name2,source=name,configuration=c.ReferencedConfiguration,transform=tx,faces,id=c.GetID(),fixedPlacement=c.IsFixed()});
    }
    Check(todo.Count==0,"missing items");
    int error=0;var mp=(double[])doc.Extension.GetMassProperties2(2,out error,false);
    Check(error==0&&mp!=null&&mp[3]>0,"assembly mass properties");
    Report(tag,new{members=records,rebuild,unit=doc.Extension.GetUserPreferenceInteger(47,0),volume=mp[3]*1e9,configuration=doc.ConfigurationManager.ActiveConfiguration.Name});
 }
 static void DrawAsm(IModelDoc2 model,string file,Assemblage job){
   var doc=NewDoc("gb_a3.drwdot",8);
   try{
    var d=(IDrawingDoc)doc;var sh=(ISheet)d.GetCurrentSheet();
    Check(d.SetupSheet6(sh.GetName(),8,13,1,1,!job.third,"",.420,.297,"Default",true,0,0,0,0,1,1),"sheet");
    SetUnits(doc,job);
    var appViews=(string[])model.GetModelViewNames();
    int i=0;
    foreach(int n in new[]{1,7}){
     var v=(IView)d.CreateDrawViewFromModelView3(model.GetPathName(),appViews[n],.105+i*.195,.157,0);
     Check(v!=null,"native assembly view");v.UseSheetScale=0;v.ScaleDecimal=job.scale;v.SetDisplayMode3(false,2,false,true);
     i++;
    }
    d.ActivateView("");doc.ClearSelection2(true);
    var note=(INote)doc.InsertNote(job.name+"    /    CONFIGURATION STUDY    /    "+(job.inch?"INCH":"MM")+"    /    REVIEW");
    Check(note!=null&&((IAnnotation)note.GetAnnotation()).SetPosition2(.017,.275,0),"assembly title");
    int j=0;
    foreach(var member in job.members){
     doc.ClearSelection2(true);
     var label=(INote)doc.InsertNote(Path.GetFileNameWithoutExtension(member.file)+"    /    "+member.configuration);
     Check(label!=null&&((IAnnotation)label.GetAnnotation()).SetPosition2(.017+.098*(j%4),.028-.008*(j/4),0),"component label");j++;
    }
    Rebuild(doc);doc.ViewZoomtofit2();Save(doc,file);
   }finally{Close(doc);}
 }
 static void InsertAll(IModelDoc2 doc,Assemblage job){
    var a=(IAssemblyDoc)doc;
    foreach(var item in job.members){
       var path=Path.Combine(home,Path.GetFileName(item.file));
       Activate(doc);
       var comp=(IComponent2)a.AddComponent5(path,0,"",true,item.configuration,0,0,0);
       Check(comp!=null,"component insertion "+path);
       if(comp.ReferencedConfiguration!=item.configuration)comp.ReferencedConfiguration=item.configuration;
       doc.ClearSelection2(true);
       if(comp.IsFixed()){Check(comp.Select4(false,null,false),"select to release");a.UnfixComponent();doc.ClearSelection2(true);}
       var transform=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(Matrix(item));
       comp.Transform2=transform;
       Check(comp.Select4(false,null,false),"select to fix");a.FixComponent();doc.ClearSelection2(true);
    }
 }
 static void Assembly(string[] args){
  string manifest=Path.GetFullPath(args[2]);
  foreach(var t in js.Deserialize<Assemblage[]>(File.ReadAllText(manifest))){
   if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
   Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[a-zA-Z0-9_-]+$")&&t.members.Length>0&&t.members.Length<=8,"job");
   home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
   string file=Path.Combine(home,t.name+".SLDASM"),sheet=Path.ChangeExtension(file,".SLDDRW");
   var files=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
   var opened=new List<IModelDoc2>();
   try{
    foreach(var e in t.members){
      var p=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(manifest),e.file));var target=Path.Combine(home,Path.GetFileName(p));
      Check(Hash(p)==e.hash&&Path.GetExtension(p).ToLowerInvariant()==".sldprt","wrong part");
      if(files.ContainsKey(target)){Check(files[target]==p,"filename collision");continue;}
      files.Add(target,p);File.Copy(p,target);
      var m=Open(target,1);opened.Add(m);
      Check(Arr(m.GetDependencies2(false,false,false)).Length==0,"external linked child");
    }
    var doc=NewDoc("gb_assembly.asmdot");
    try{
      SetUnits(doc,t);InsertAll(doc,t);CheckAsm(doc,t,"built");doc.ShowNamedView2("",7);doc.ViewZoomtofit2();
      Save(doc,file);DrawAsm(doc,sheet,t);
    }finally{if(app.GetDocumentCount()>0)app.CloseDoc(Path.GetFileName(file));}
   }finally{foreach(var m in opened){try{Close(m);}catch(System.Runtime.InteropServices.COMException){}}}
   Check(app.GetDocumentCount()==0,"unclosed dependency");
   var reopened=Open(sheet,3);
   try{
    Rebuild(reopened);
    var m=Views((IDrawingDoc)reopened).Skip(1).First().ReferencedDocument;
    Local(m,file);CheckAsm(m,t,"reopened");Report("drawing",ReadDrawing(reopened,file));
    Save(reopened,Path.Combine(home,"drawing.dxf"));Save(reopened,Path.Combine(home,"drawing.pdf"));
   }finally{Close(reopened);}
   Check(app.GetDocumentCount()==0,"unclosed drawing");
   var initial=Open(file,2,true);
   try{CheckAsm(initial,t,"regen");Persist(initial);}finally{Close(initial);}
   var assembly=Open(file,2,true);
   try{CheckAsm(assembly,t,"saved");Save(assembly,Path.Combine(home,"assembly.step"));}finally{Close(assembly);}
   Check(app.GetDocumentCount()==0,"unclosed assembly");
   Log("ASM OK "+t.name);
  }
 }
}
