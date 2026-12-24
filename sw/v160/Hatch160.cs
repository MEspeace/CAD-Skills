using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

internal partial class Native {
 static int conflictStatus;
 static void Replay160(string mode){
    var origin=Path.Combine(System.Environment.GetEnvironmentVariable("SW160_SOURCE"),spec.name);
    foreach(var p in Directory.GetFiles(origin,"*.SLD*"))File.Copy(p,Path.Combine(home,Path.GetFileName(p)));
    var file=Path.Combine(home,spec.name+".SLDDRW");
    print=Open(file,3);
    mechanism=(IModelDoc2)Views((IDrawingDoc)print).First().ReferencedDocument;
    Check(mechanism!=null&&String.Equals(mechanism.GetPathName(),Path.ChangeExtension(file,".SLDASM"),StringComparison.OrdinalIgnoreCase),"assembly file");
    components.Clear();
    foreach(IComponent2 c in (object[])((IAssemblyDoc)mechanism).GetComponents(true)){
       int k=Int32.Parse(Path.GetFileNameWithoutExtension(c.GetPathName()).Substring(6));
       parts.Add(Key(k),(IModelDoc2)c.GetModelDoc2());components.Add(k,c);
    }
    Check(components.Count==spec.count,"missing component");
    CheckSettings(mechanism);CheckSettings(print);
    Force160(mechanism);Force160(print);
    Check(mechanism.Extension.NeedsRebuild2==0,"unresolved assembly");
    if(mode=="cold"){
       Inspect160();Activate160(mechanism);
       Save(mechanism,Path.Combine(home,"assembly.step"));
       Log("REOPEN "+spec.name);return;
    }
    Activate160(mechanism);
    if(mode=="conflict"){
       var mate=Mate160(spec.pairs[0],false,true);bool result=mechanism.ForceRebuild3(false);
       var states=components.Values.Select(c=>c.GetConstrainedStatus()).ToArray();
       Record("negative",new{conflictStatus,created=mate!=null,result,states});
       Log("CONFLICT "+conflictStatus+" "+result+" "+String.Join(",",states));
    }else{
       var part=parts[Key(spec.rings[0].member)];
       var asm=(IAssemblyDoc)mechanism;
       var c=(IComponent2)asm.AddComponent5(part.GetPathName(),0,"",true,part.ConfigurationManager.ActiveConfiguration.Name,0,0,0);
       Check(c!=null,"interference control");
       Shift160(c,0,0,.5);Force160(mechanism);
       Save(mechanism,Path.Combine(home,"interference.step"));
    }
 }
}
