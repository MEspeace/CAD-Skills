using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static INote statusNote;
 static string root159;
 static string Number159(double value){return us?(value/25.4).ToString("0.0000"):value.ToString("0.00");}
 static string Status159(double pitch){
    return "PIN PITCH X    "+Number159(pitch)+"     /     BLOCK BORE    "+Number159(40+(pitch-90)/2)+"     /     STEM OD    "+Number159(22+(pitch-90)/4);
 }
 static INote Note159(double x,double y,string text,double size){
   print.ClearSelection2(true);var note=(INote)print.InsertNote(text);Check(note!=null,"note");
   var a=(IAnnotation)note.GetAnnotation();var f=(ITextFormat)a.GetTextFormat(0);
   f.CharHeight=size;f.Bold=size>.004;f.TypeFaceName="Arial";a.SetTextFormat(0,false,f);
   a.SetPosition2(x,y,0);print.ClearSelection2(true);return note;
 }
 static IComponent2[] Members(IModelDoc2 doc,bool local){
   return ((object[])((IAssemblyDoc)doc).GetComponents(local)).Cast<IComponent2>().ToArray();
 }
 static string Key159(IComponent2 c){return Path.GetFileNameWithoutExtension(c.GetPathName());}
 static void Local159(IModelDoc2 doc){
   Check(doc!=null&&String.Equals(Path.GetDirectoryName(doc.GetPathName()),root159,StringComparison.OrdinalIgnoreCase),"nonlocal reference");
 }
 static void ReadAssembly159(){
   Local159(mechanism);CheckSettings(mechanism);
   var all=Members(mechanism,false);
   Check(all.Length==14&&Members(mechanism,true).Length==12,"missing occurrence");
   var rows=new List<object>();
   foreach(var c in all){
      var model=(IModelDoc2)c.GetModelDoc2();Local159(model);
      var tr=(double[])c.Transform2.ArrayData;var parent=c.GetParent();
      Check(c.GetSuppression2()>0&&!c.IsHidden(false)&&!c.IsVirtual,"missing or hidden occurrence "+c.Name2);
      Check(c.ReferencedConfiguration==model.ConfigurationManager.ActiveConfiguration.Name,"configuration");
      rows.Add(new{instance=c.Name2,key=Key159(c),transform=tr,fixedPlacement=c.IsFixed(),parent=parent==null?"":parent.Name2,cfg=c.ReferencedConfiguration,rebuild=model.Extension.NeedsRebuild2});
   }
   int err=0;var props=(double[])mechanism.Extension.GetMassProperties2(2,out err,false);
   Check(err==0&&props[3]>0,"assembly mass");
   Record("assembly",new{members=rows,volume=props[3]*1e9,needs=mechanism.Extension.NeedsRebuild2,
       pitch=Value159(parts["Cover"],"PitchX@PatternSketch"),bore=Value159(parts["Block"],"Bore@OpeningSketch"),
       stem=Value159(parts["Stem"],"OD@TurnSketch"),bush=Value159(parts["Bush"],"OD@TurnSketch"),profile=spec.profile,unit=reg.unit});
 }
 static double Value159(IModelDoc2 d,string key){return ((IDimension)d.Parameter(key)).SystemValue*1000;}
 static void Change159(IModelDoc2 d,string key,double mm){
   var x=(IDimension)d.Parameter(key);Check(x!=null&&x.SetSystemValue3(mm*.001,1,null)==0,"cannot change "+key);
 }
 static void Commit159(IModelDoc2 d){Force159(d);d.SetSaveFlag();Resave159(d);}
 static void Follow159(double pitch){
   foreach(string key in new[]{"Bed","Block","Bush","Stem"}){
      var d=parts[key];
      if(key=="Bed"||key=="Block")Change159(d,"PitchX@PatternSketch",pitch);
      if(key=="Block")Change159(d,"Bore@OpeningSketch",40+(pitch-90)/2);
      if(key=="Stem")Change159(d,"OD@TurnSketch",22+(pitch-90)/4);
      if(key=="Bush")Change159(d,"OD@TurnSketch",39+(pitch-90)/2);
      Commit159(d);
   }
   Commit159(housing);Activate159(mechanism);
   foreach(var c in Members(mechanism,true)){
      if(Key159(c)!="Pin"&&Key159(c)!="Washer")continue;
      double[] t=(double[])c.Transform2.ArrayData;
      int spin=(int)Math.Round(Math.Atan2(t[1],t[0])*2/Math.PI);
      Place159(mechanism,c,Math.Sign(t[9])*pitch/2,t[10]*1000,t[11]*1000,spin);
   }
   Commit159(mechanism);Activate159(print);Check(statusNote.SetText(Status159(pitch)),"note update");Commit159(print);
 }
 static int notices;
 static int Saved159(int code,string file){
   if(String.IsNullOrEmpty(file)||String.Equals(Path.GetFileName(file),"Cover.SLDPRT",StringComparison.OrdinalIgnoreCase))notices++;
   return 0;
 }
 static void Snapshot159(string tag){
   home=Path.Combine(Path.GetDirectoryName(root159),tag);Directory.CreateDirectory(home);
   ReadAssembly159();Inspect159();
   foreach(var f in Directory.GetFiles(root159,"*.SLD*")){
      if(Path.GetFileName(f).StartsWith("~"))continue;
      File.Copy(f,Path.Combine(home,Path.GetFileName(f)));
   }
   Check(Directory.GetFiles(home,"*.SLD*").Length==10,"expected ten native files");
 }
 static void Live159(){
   var driver=parts["Cover"];var source=(DPartDocEvents_Event)driver;
   var rows=new List<object>();notices=0;
   source.FileSavePostNotify+=Saved159;
   try{
      double prev=-1;
      foreach(double wanted in spec.live?new[]{90.0,96.0,90.0,90.0}:new[]{90.0}){
         var timer=Stopwatch.StartNew();int count=notices;
         Activate159(driver);
         if(prev>0&&prev!=wanted)Change159(driver,"PitchX@PatternSketch",wanted);
         Commit159(driver);
         while((notices==count||timer.ElapsedMilliseconds<350)&&timer.ElapsedMilliseconds<4000){
             System.Windows.Forms.Application.DoEvents();System.Threading.Thread.Sleep(20);
         }
         Check(notices==count+1&&!driver.GetSaveFlag(),"missing or unstable driver event");
         double pitch=Value159(driver,"PitchX@PatternSketch");Near(pitch,wanted,"changed pitch");
         bool duplicate=Math.Abs(prev-pitch)<.0001;
         if(!duplicate){
            if(prev>0)Follow159(pitch);
            else{Commit159(housing);Commit159(mechanism);Activate159(print);Commit159(print);}
            Snapshot159("R0"+count);prev=pitch;
         }
         rows.Add(new{notice=notices,pitch,duplicate,ms=timer.ElapsedMilliseconds});Log("EVENT "+notices+" "+pitch+" duplicate="+duplicate);
      }
   }finally{source.FileSavePostNotify-=Saved159;}
   home=Path.GetDirectoryName(root159);Record("events",rows);
 }
 static void RunCase(string mode){
   if(mode=="cold"||mode=="fault"){
      Cold159(System.Environment.GetEnvironmentVariable("SW159_SOURCE"),mode=="fault");return;
   }
   Check(mode=="sample","unknown mode");
   root159=Path.Combine(home,"author");
   Directory.CreateDirectory(root159);home=root159;app.SetCurrentWorkingDirectory(home);
   string template=System.Environment.GetEnvironmentVariable("SW159_SEED");
   if(String.IsNullOrEmpty(template))template=Path.Combine(outdir,"CN159","R00");
   if(!Directory.Exists(template))Build159();
   else{
      foreach(var p in Directory.GetFiles(template,"*.SLDPRT"))File.Copy(p,Path.Combine(root159,Path.GetFileName(p)));
      File.Copy(Path.Combine(template,"Cartridge.SLDASM"),Path.Combine(root159,"Cartridge.SLDASM"));
      string root=Path.Combine(root159,spec.name+".SLDASM");
      File.Copy(Path.Combine(template,"CN159.SLDASM"),root);
      int err=0,warn=0;
      mechanism=(IModelDoc2)app.OpenDoc6(root,2,65,"",ref err,ref warn);
      Log("seed e="+err+" w="+warn);
      Check(mechanism!=null&&err==0&&(warn==0||warn==32),"prototype assembly load");
      foreach(var c in Members(mechanism,false)){
          var part=(IModelDoc2)c.GetModelDoc2();Local159(part);
          if(Key159(c)=="Cartridge")housing=part;
          else parts[Key159(c)]=part;
      }
      Check(parts.Count==7&&housing!=null,"prototype is incomplete");
      foreach(var part in parts.Values.Concat(new[]{housing,mechanism})){
          Settings(part);Commit159(part);CheckSettings(part);
      }
   }
   Draw159();Live159();
 }
}
