using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 class CycleJob {
   public string name,source,model_hash,drawing_hash,record_hash,unit,parameter;public double[] stages;
 }
 class TraceView {public string view;public TraceLine[] segments;public string configuration;public double[] transform;}
 class TraceLine {public double[] start,end;}
 class TraceSheet {public TraceView[] views;}
 #pragma warning restore 0649
 static Target Prior(string f){
  var v=js.Deserialize<TraceSheet>(File.ReadAllText(f)).views;
  return new Target{gaps=v.SelectMany((x,i)=>x.segments.Select(t=>new Gap{view=i,frame=x.transform,config=x.configuration,start=t.start.Take(2).Select(a=>a*1000).ToArray(),end=t.end.Take(2).Select(a=>a*1000).ToArray()})).ToArray()};
 }
 static void ClearOld(IModelDoc2 d,Target expected){
  var dr=(IDrawingDoc)d;var vs=Views(dr).Skip(1).ToList();
  Check(expected.gaps.Length>0,"missing previous patch record");
  ValidatePatch(d,expected);
  var layers=(ILayerMgr)d.GetLayerManager();
  var old=(ILayer)layers.GetLayer(layer);
  Check(old!=null&&old.Visible&&old.Printable,"missing managed layer");
  foreach(var t in expected.gaps.GroupBy(x=>x.view)){
   var v=vs[t.Key];Check(v.ReferencedConfiguration==t.First().config,"configuration mismatch");
   Check(dr.ActivateView(v.GetName2()),"view activation");
   d.ClearSelection2(true);var sketch=(ISketch)v.GetSketch();
   var segments=Arr(sketch.GetSketchSegments()).Cast<ISketchSegment>().ToList();
   int count=0;
   foreach(var s in segments.Where(s=>s.Layer==layer)){
    Check(s.Select4(true,null),"select owned geometry");count++;
   }
   Check(count==t.Count()&&((ISelectionMgr)d.SelectionManager).GetSelectedObjectCount2(-1)==count,"selection changed");
   Check(d.Extension.DeleteSelection2(0),"delete previous segments");d.ClearSelection2(true);
   Check(Arr(sketch.GetSketchSegments()).Length==segments.Count-count,"unexpected sketch deletion");
  }
  dr.ActivateView("");Rebuild(d);
 }
 static void Request(Process worker,string op){
    worker.StandardInput.WriteLine(js.Serialize(new{op,dir=home}));
    var reply=worker.StandardOutput.ReadLineAsync();
    Check(reply.Wait(180000)&&reply.Result=="OK","geometry check failed "+op);
 }
 static void Cycle(string[] args){
  var file=Path.GetFullPath(args[2]);
  var ps=new ProcessStartInfo(Path.GetFullPath(args[3]),"-B \""+Path.GetFullPath(args[4])+"\"");
  ps.UseShellExecute=false;ps.RedirectStandardInput=true;ps.RedirectStandardOutput=true;ps.CreateNoWindow=true;
  using(var worker=Process.Start(ps)){
   try{
    foreach(var j in js.Deserialize<CycleJob[]>(File.ReadAllText(file))){
     if(args.Length>5&&!args.Skip(5).Contains(j.name))continue;
     Check(System.Text.RegularExpressions.Regex.IsMatch(j.name,@"^[A-Za-z0-9_-]+$"),"invalid id");
     Check(j.unit=="in"||j.unit=="mm","units");
     string source=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(file),j.source));
     string original=source,ori=Path.ChangeExtension(source,".SLDDRW"),rec=Path.Combine(Path.GetDirectoryName(source),"after.json");
     Check(Hash(original)==j.model_hash&&Hash(ori)==j.drawing_hash&&Hash(rec)==j.record_hash,"revision");
     double factor=j.unit=="in"?.0254:.001;
     for(int k=0;k<j.stages.Length;k++){
      double requested=j.stages[k]*factor;
      Check(requested>=0&&requested<1,"dimension");
      home=Path.Combine(outdir,j.name,"step"+k);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
      var p=Path.Combine(home,Path.GetFileName(source));var sheet=Path.ChangeExtension(p,".SLDDRW");
      File.Copy(source,p);File.Copy(Path.ChangeExtension(source,".SLDDRW"),sheet);var old=Prior(rec);
      Log("BEGIN "+j.name+" revision "+k);
      var m=Open(p,1);
      try{
       Local(m,p);Check(m.GetConfigurationCount()==1&&!m.Extension.HasDesignTable()&&m.GetEquationMgr().GetCount()==0,"configuration");
       var dim=Param(m,j.parameter);Check(!dim.ReadOnly,"not writable");double prior=dim.SystemValue;
       Check(m.Extension.GetUserPreferenceInteger(47,0)==(j.unit=="in"?3:0),"unit change");
       if(requested>0){
        Check(dim.SetSystemValue3(requested,1,null)==0,"model update");Rebuild(m);Near(Param(m,j.parameter).SystemValue,requested,"rebuilt length",1e-10);Persist(m);
       }else requested=prior;
       Report("change",new{parameter=j.parameter,prior_mm=prior*1000,requested_mm=requested*1000,unit=j.unit,old_count=old.gaps.Length,previous=Hash(source)});
      }finally{Close(m);}
      m=Open(p,1);Target plan=null;
      try{
       Local(m,p);Near(Param(m,j.parameter).SystemValue,requested,"reopened length",1e-10);Rebuild(m);
       Save(m,Path.Combine(home,"source.step"));
       var d=Open(sheet,3);
       try{
        Rebuild(d);Report("stale",ReadDrawing(d,p));
        var recorded=js.Deserialize<TraceSheet>(File.ReadAllText(rec)).views;
        var live=Views((IDrawingDoc)d).Skip(1).ToList();
        Check(live.Count==recorded.Length,"view count");
        for(int index=0;index<live.Count;index++)Check(recorded[index].view==live[index].GetName2()&&recorded[index].configuration==live[index].ReferencedConfiguration,"view identity");
        ClearOld(d,old);
        Report("before",ReadDrawing(d,p));Save(d,Path.Combine(home,"before.dxf"));
        Request(worker,"plan");plan=js.Deserialize<Target>(File.ReadAllText(Path.Combine(home,"proposals.json")));
        Check(plan.gaps.Length>0&&plan.gaps.Length<=4096,"no verified repair");
        Patch(d,plan,true);Rebuild(d);Report("patched",ReadDrawing(d,p));Persist(d);
       }finally{Close(d);}
      }finally{if(app.GetDocumentCount()>0)app.CloseDoc(Path.GetFileName(p));}
      Check(app.GetDocumentCount()==0,"still open");
      var fresh=Open(sheet,3);
      try{
        Rebuild(fresh);Report("after",ReadDrawing(fresh,p));ValidatePatch(fresh,plan);
        Save(fresh,Path.Combine(home,"after.dxf"));Save(fresh,Path.Combine(home,"after.pdf"));
      }finally{Close(fresh);}
      Check(app.GetDocumentCount()==0,"still open");Request(worker,"check");
      Log("CYCLE OK "+j.name+" revision "+k+" lines "+old.gaps.Length+" -> "+plan.gaps.Length);
      source=p;rec=Path.Combine(home,"after.json");
     }
     Check(Hash(original)==j.model_hash&&Hash(ori)==j.drawing_hash,"original changed");
    }
   }finally{worker.StandardInput.Close();worker.WaitForExit(3000);}
  }
 }
}
