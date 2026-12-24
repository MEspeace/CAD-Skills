using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native{
 static void LoadChecked(string[] args){
   string src=Path.GetFullPath(args[2]);var folder=Path.GetDirectoryName(src);
   var all=js.Deserialize<Assemblage[]>(File.ReadAllText(src));
   int prior=app.GetUserPreferenceIntegerValue(81);
   try{
    foreach(var job in all){
     if(args.Length>4&&!args.Skip(4).Contains(job.name))continue;
     Check(Path.GetFileName(job.name)==job.name,"name");
     var path=Path.Combine(Path.GetFullPath(args[3]),job.name);
     home=Path.Combine(outdir,job.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
     foreach(var f in Directory.GetFiles(path,"*.SLD*"))File.Copy(f,Path.Combine(home,Path.GetFileName(f)));
     var file=Path.Combine(home,job.name+".SLDASM");
     var rows=new List<object>();
     foreach(var mode in new[]{"silent","auto","top"}){
      Check(app.GetDocumentCount()==0,"residual opens");
      app.SetUserPreferenceIntegerValue(81,mode=="silent"?prior:1);
      Check(app.GetUserPreferenceIntegerValue(81)==(mode=="silent"?prior:1),"load pref");
      int e=0,w=0;
      IModelDoc2 doc=null;
      try{
       if(mode=="open7"){
        var spec=(IDocumentSpecification)app.GetOpenDocSpec(file);spec.Silent=true;spec.LightWeight=false;spec.UseLightWeightDefault=false;
        doc=app.OpenDoc7(spec);e=spec.Error;w=spec.Warning;
       }else doc=(IModelDoc2)app.OpenDoc6(file,2,mode=="auto"?64:65,"",ref e,ref w);
       Check(e==0&&(w==0||w==32)&&doc!=null,"load failure "+e+" "+w);
       Local(doc,file);int start=doc.Extension.NeedsRebuild2;
       Log("LOAD "+job.name+" "+mode+" warnings="+w+" status="+start);
       if(mode=="top"){
        var a=(IAssemblyDoc)doc;
        foreach(var part in Arr(app.GetDocuments()).Cast<IModelDoc2>().Where(x=>x.GetType()==1)){
         var orig=part.ConfigurationManager.ActiveConfiguration.Name;
         foreach(var name in (string[])part.GetConfigurationNames()){
          var cfg=(IConfiguration)part.GetConfigurationByName(name);cfg.AddRebuildSaveMark=true;
          Switch(part,name);
         }
         Switch(part,orig);part.SetSaveFlag();Persist(part);
        }
        Check(doc.ForceRebuild3(true),"top rebuild");doc.SetSaveFlag();Persist(doc);
       }
       CheckAsm(doc,job,"members_"+mode);
       rows.Add(new{mode,e,w,start,after=doc.Extension.NeedsRebuild2});
      }finally{if(doc!=null)Close(doc);}
     }
     app.SetUserPreferenceIntegerValue(81,prior);
     int err=0,warn=0;
     var check=(IModelDoc2)app.OpenDoc6(file,2,65,"",ref err,ref warn);
     try{
       Check(check!=null&&err==0&&(warn==0||warn==32),"recheck");
       int status=check.Extension.NeedsRebuild2;Log("REOPEN "+job.name+" warning="+warn+" status="+status);
       CheckAsm(check,job,"members_saved");Save(check,Path.Combine(home,"assembly.step"));
       Report("status",new{prior,rounds=rows,direct_warning=warn,direct_state=status,after=check.Extension.NeedsRebuild2});
     }finally{if(check!=null)Close(check);}
     var drawing=Open(Path.ChangeExtension(file,".SLDDRW"),3);
     try{
      Rebuild(drawing);Report("drawing",ReadDrawing(drawing,file));Save(drawing,Path.Combine(home,"drawing.dxf"));Save(drawing,Path.Combine(home,"drawing.pdf"));
     }finally{Close(drawing);}
    }
   }finally{app.SetUserPreferenceIntegerValue(81,prior);Log("Restored="+app.GetUserPreferenceIntegerValue(81));}
 }
}
