using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;
internal partial class Native {
 const string Driver="Adjust154";
 #pragma warning disable 0649
 class SourceRow { public string name,sha; public double volume; public int faces;}
 class Source154 {public string name; public SourceRow[] parts;}
 #pragma warning restore 0649
 static double V154(IModelDoc2 m){
   int err=0;double[] props=(double[])m.Extension.GetMassProperties2(2,out err,false);
   Check(err==0&&props!=null&&props[3]>0,"volume readback");
   return props[3]*1e9;
 }
 static void Scale154(IModelDoc2 m,double value){
    Activate(m);
    var f=Tree(m).Single(x=>x.Name==Driver);
    var spec=(IScaleFeatureData)f.GetDefinition();
    Check(spec.AccessSelections(m,null),"scale selection context");
    bool commit=false;
    try{
     spec.SetScale(value,value,value,true);
     commit=f.ModifyDefinition(spec,m,null);
     Check(commit,"change scale");
    }finally{if(!commit)spec.ReleaseSelectionAccess();}
    Rebuild(m);
    var changed=(IScaleFeatureData)Tree(m).Single(x=>x.Name==Driver).GetDefinition();
    Near(changed.ScaleUniform,value,"factor",1e-9);
 }
 static Member MakePart(string src,SourceRow data){
   var dest=Path.Combine(home,Path.GetFileName(data.name));
   Check(data.name==Path.GetFileName(data.name)&&Path.GetExtension(data.name)==".step"&&Hash(Path.Combine(src,data.name))==data.sha,"untrusted source");
   File.Copy(Path.Combine(src,data.name),dest);
   int error=0;
   var imp=(IImportStepData)app.GetImportFileData(dest);
   if(imp!=null)imp.MapConfigurationData=false;
   Log("Import "+dest);
   var m=(IModelDoc2)app.LoadFile4(dest,"r",imp,ref error);
   Check(m!=null&&m.GetType()==1&&error==0,"STEP import "+error);
   var f=Path.ChangeExtension(dest,".SLDPRT");
   var part=(IPartDoc)m;
   var solids=Arr(part.GetBodies2(0,false)).Cast<IBody2>().ToList();
   Check(solids.Count==1,"not a solid");
   Log("Imported "+m.GetTitle()+" faces="+solids[0].GetFaceCount()+" volume="+V154(m)+" expected="+data.volume);
   if(Math.Abs(V154(m)-data.volume)>Math.Max(.002,data.volume*.0001)){Close(m);throw new InvalidOperationException("STEP import volume / hold");}
   Near(V154(m),data.volume,"STEP import volume",Math.Max(.002,data.volume*.0001));
   SetUnits(m,new Assemblage{standard=7});
   m.ClearSelection2(true);
   var feature=(IFeature)m.FeatureManager.InsertScale(1,true,1.0,1.0,1.0);
   Check(feature!=null,"cannot add scale");
   feature.Name=Driver;Rebuild(m);Log("scale made");
   var scale=(IScaleFeatureData)feature.GetDefinition();
   Log("scale "+scale.ScaleUniform+" v="+V154(m));
   m.ConfigurationManager.ActiveConfiguration.AddRebuildSaveMark=true;
   m.ViewZoomtofit2();Save(m,f); Local(m,f);
   var cfg=m.ConfigurationManager.ActiveConfiguration.Name;
   return new Member{file=Path.GetFileName(f),hash=null,configuration=cfg,xyz=new double[3],rotation=new double[]{1,0,0,0,1,0,0,0,1}};
 }
 static void LocalClose(){
    foreach(var n in new[]{3,2,1})foreach(var m in Arr(app.GetDocuments()).Cast<IModelDoc2>().Where(m=>m.GetType()==n).ToList()){
     if(m.GetPathName().StartsWith(outdir+"\\",StringComparison.OrdinalIgnoreCase)||(m.GetPathName()==""&&File.Exists(Path.Combine(home,Path.GetFileNameWithoutExtension(m.GetTitle())+".step"))))Close(m);
    }
    Check(app.GetDocumentCount()==0,"new documents, exit batch");
 }
 static void PrepOne(string src,string name,double scale){
   string folder=Path.Combine(src,name);
   var data=js.Deserialize<Source154>(File.ReadAllText(Path.Combine(folder,"original.json")));
   Check(name==Path.GetFileName(name)&&data.name==name,"source name");
   home=Path.Combine(outdir,name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
   var members=data.parts.Select(t=>MakePart(folder,t)).ToArray();
   var job=new Assemblage{name=name,scale=scale,inch=false,third=false,standard=7,members=members};
   IModelDoc2 m=null;
   if(members.Length>1){
    m=NewDoc("gb_assembly.asmdot");SetUnits(m,job);InsertAll(m,job);
    CheckAsm(m,job,"inserted");
    m.ShowNamedView2("",7);m.ViewZoomtofit2();Save(m,Path.Combine(home,name+".SLDASM"));
   }else m=(IModelDoc2)app.ActiveDoc;
   Log("Preparing drawing "+name);
   Activate(m);
   var path=m.GetPathName();var sheet=Path.Combine(home,name+".SLDDRW");
   DrawAsm(m,sheet,job);LocalClose();foreach(var member in members)member.hash=Hash(Path.Combine(home,member.file));Report("job",job);LocalClose();
   m=Open(path,members.Length>1?2:1,true);
   if(members.Length>1){Check(m.ForceRebuild3(true),"assembly top");m.SetSaveFlag();Persist(m);}
   Save(m,Path.Combine(home,"source.step"));
   var draw=Open(sheet,3);Rebuild(draw);Report("views",ReadDrawing(draw,path));
   Save(draw,Path.Combine(home,"before.dxf"));LocalClose();
   File.Copy(Path.Combine(folder,"original.json"),Path.Combine(home,"original.json"));
   Log("PREP PASS "+name);
 }
 static void Prepare154(string[] args){
   var src=Path.GetFullPath(args[2]);
   int toggle=(int)swUserPreferenceToggle_e.swMultiCAD_Enable3DInterconnect;
   bool initial=app.GetUserPreferenceToggle(toggle);
   try{
    if(initial)app.SetUserPreferenceToggle(toggle,false);
    Check(!app.GetUserPreferenceToggle(toggle),"cannot disable interconnect");
    foreach(string arg in args.Skip(3)){
     var t=arg.Split(':');
     try{PrepOne(src,t[0],double.Parse(t[1]));}
     catch(Exception e){Log("HOLD "+arg+" "+e);LocalClose();}
    }
   }finally{
    app.SetUserPreferenceToggle(toggle,initial);Check(initial==app.GetUserPreferenceToggle(toggle),"restore 3D interconnect");Log("Interconnect restored "+initial);
   }
 }
}
