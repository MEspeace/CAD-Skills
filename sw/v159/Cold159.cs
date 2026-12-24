using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static void Cold159(string source,bool fault){
    string run=home;
    foreach(string tag in fault?new[]{"R00"}:spec.live?new[]{"R00","R01","R02"}:new[]{"R00"}){
       home=Path.Combine(run,tag);root159=home;Directory.CreateDirectory(home);
       var origin=Path.Combine(source,spec.name,tag);
       foreach(var file in Directory.GetFiles(origin,"*.SLD*"))File.Copy(file,Path.Combine(home,Path.GetFileName(file)));
       Check(Directory.GetFiles(home,"*.SLD*").Length==10,"moved model set");
       try{
          app.SetCurrentWorkingDirectory(home);
          var path=Path.Combine(home,spec.name+".SLDDRW");
          if(fault){
             var f=Path.Combine(home,"Pin.SLDPRT");
             m=Open(f,1);parts["Pin"]=m;Change159(m,"OD@TurnSketch",7.2);Commit159(m);Close(m);parts.Clear();m=null;
          }
          print=Open(path,3);Local159(print);
          var first159=Views((IDrawingDoc)print).First();
          mechanism=(IModelDoc2)first159.ReferencedDocument;
          Check(mechanism!=null,"missing model");
          Local159(mechanism);
          var children=Members(mechanism,false);
          foreach(var c in children){
             var model=(IModelDoc2)c.GetModelDoc2();Local159(model);
             var key=Key159(c);
             if(key=="Cartridge")housing=model;
             else parts[key]=model;
          }
          Check(parts.Count==7&&housing!=null,"wrong structure");
          int initial=mechanism.Extension.NeedsRebuild2;
          Force159(housing);Force159(mechanism);Force159(print);
          ReadAssembly159();Inspect159();
          Activate159(mechanism);Save(mechanism,Path.Combine(home,"assembly.step"));
          Log("COLD "+spec.name+" "+tag+" start="+initial+" final="+mechanism.Extension.NeedsRebuild2);
       }finally{ReleaseModels();}
       Check(app.GetDocumentCount()==0,"cold close");
    }
 }
}
