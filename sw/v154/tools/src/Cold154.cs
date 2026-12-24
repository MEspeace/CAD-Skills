using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native{
 static void Cold154(string[] args){
   var src=Path.GetFullPath(args[2]);
   foreach(var name in args.Skip(3)){
     Check(name==Path.GetFileName(name),"unsafe case id");
     var origin=Path.Combine(src,name);home=Path.Combine(outdir,name);Directory.CreateDirectory(home);
     app.SetCurrentWorkingDirectory(home);
     foreach(string path in Directory.GetFiles(origin,"*.SLD*")){
      if(!Path.GetFileName(path).StartsWith("~"))File.Copy(path,Path.Combine(home,Path.GetFileName(path)));
     }
     var job=js.Deserialize<Assemblage>(File.ReadAllText(Path.Combine(origin,"job.json")));
     Check(job.name==name,"name mismatch");
     var latest=js.Deserialize<Dictionary<string,object>>(File.ReadAllText(Path.Combine(origin,"latest.json")));
     var model=Path.Combine(home,job.members.Length==1?job.members[0].file:name+".SLDASM");
     var sheet=Path.Combine(home,(string)latest["sheet"]);
     Check(Path.GetDirectoryName(sheet)==home&&Hash(sheet)==(string)latest["hash"],"missing sheet");
     int type=job.members.Length==1?1:2;
     int e=0,w=0;var m=(IModelDoc2)app.OpenDoc6(model,type,type==1?1:65,"",ref e,ref w);
     Check(m!=null&&e==0&&(w==0||w==32&&type==2),"native load "+w);
     int before=m.Extension.NeedsRebuild2;
     var docs=Children154(m,job,home);
     int finalWarning=w;
     if(w!=0||before!=0){
       foreach(var z in docs){z.ConfigurationManager.ActiveConfiguration.AddRebuildSaveMark=true;Rebuild(z);z.SetSaveFlag();Persist(z);}
       Check(m.ForceRebuild3(true),"top");m.SetSaveFlag();Persist(m);Close(m);
       m=(IModelDoc2)app.OpenDoc6(model,type,type==1?1:65,"",ref e,ref finalWarning);
     }
     Local(m,model);int finalStatus=m.Extension.NeedsRebuild2;
     Check(e==0&&finalWarning==0&&finalStatus==0,"unresolved model load");
     var state=Fingerprint154(m,job,home);
     var volume=V154(m);
     var d=Open(sheet,3);Rebuild(d);
     var view=Views((IDrawingDoc)d).Skip(1).First();Local(view.ReferencedDocument,model);
     var actual=ReadManaged154(view);
     Check(view.GetHiddenEdgeCount()==actual.Length&&actual.Length==Convert.ToInt32(latest["expected"]),"stale after move");
     Report("native",actual);Report("reopened",ReadDrawing(d,model));
     Report("state",new{before,w,finalStatus,finalWarning,state,volume,hidden=actual.Length,count=docs.Length,local=true});
     Log("COLD PASS "+name+" warning="+w+" -> "+finalWarning+" / "+finalStatus+" hidden="+actual.Length);
     LocalClose();
   }
 }
}
