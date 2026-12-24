using System;
using System.IO;
using System.Linq;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static void ExportProbe160(){
   var origin=Path.Combine(System.Environment.GetEnvironmentVariable(spec.rings==null?"SW160_EXTRA":"SW160_SOURCE"),spec.name);
   foreach(var f in Directory.GetFiles(origin,"*.SLD*"))File.Copy(f,Path.Combine(home,Path.GetFileName(f)));
   if(spec.rings==null){
      string item=Path.Combine(home,spec.name+".SLDASM");
      int e=0,w=0;
      mechanism=(IModelDoc2)app.OpenDoc6(item,2,65,"",ref e,ref w);
      Log("ASSEMBLY OPEN initial "+e+" "+w);
      Check(mechanism!=null&&e==0&&(w==0||w==32),"load failure");
      if(w==32||mechanism.Extension.NeedsRebuild2!=0){
          foreach(IComponent2 c in (object[])((IAssemblyDoc)mechanism).GetComponents(true)){
              var part=(IModelDoc2)c.GetModelDoc2();
              Check(String.Equals(Path.GetDirectoryName(part.GetPathName()),home,StringComparison.OrdinalIgnoreCase),"foreign component");
              part.ConfigurationManager.ActiveConfiguration.AddRebuildSaveMark=true;
              Force160(part);part.SetSaveFlag();Resave160(part);
          }
          Check(mechanism.ForceRebuild3(true),"rebuild top level");mechanism.SetSaveFlag();Resave160(mechanism);
          Close(mechanism);mechanism=null;
          mechanism=(IModelDoc2)app.OpenDoc6(item,2,65,"",ref e,ref w);
      }
      Log("ASSEMBLY OPEN final "+e+" "+w);
      Check(mechanism!=null&&e==0&&w==0,"unresolved native warning");
      Force160(mechanism);Check(mechanism.Extension.NeedsRebuild2==0,"stale assembly");Read160();Save(mechanism,Path.Combine(home,"assembly.step"));return;
   }
   print=Open(Path.Combine(home,spec.name+".SLDDRW"),3);
   Force160(print);CheckSettings(print);
   var hq=app.GetUserPreferenceToggle(400);var spline=app.GetUserPreferenceToggle(358);
   try{
      Log("Before HQ="+hq+" SPLINE="+spline);
      app.SetUserPreferenceToggle(400,true);app.SetUserPreferenceToggle(358,true);
      Log("After HQ="+app.GetUserPreferenceToggle(400)+" SPLINE="+app.GetUserPreferenceToggle(358));
      Save(print,Path.Combine(home,"hq.dxf"));
   }finally{app.SetUserPreferenceToggle(400,hq);app.SetUserPreferenceToggle(358,spline);}
 }
}
