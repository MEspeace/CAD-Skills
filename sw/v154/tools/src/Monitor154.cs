using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using SolidWorks.Interop.sldworks;
internal partial class Native{
  static bool handedOff;
  static bool exitWatch;
  static void Guard154(string root){
    var status=Path.Combine(root,"latest.json");
    if(!File.Exists(status))return;
    var recent=js.Deserialize<Dictionary<string,object>>(File.ReadAllText(status));
    var name=(string)recent["sheet"];
    Check(Path.GetFileName(name)==name&&Hash(Path.Combine(root,name))==(string)recent["hash"],"last revision edited or busy");
  }
  static void ShapeX(IModelDoc2 p,double x){
     Activate(p);
     var f=Tree(p).Single(t=>t.Name==Driver);
     var spec=(IScaleFeatureData)f.GetDefinition();
     Check(spec.AccessSelections(p,null),"scale selection");
     bool committed=false;
     try{
       spec.SetScale(x,1.0,1.0,false);committed=f.ModifyDefinition(spec,p,null);Check(committed,"nonuniform scale");
     } finally{if(!committed)spec.ReleaseSelectionAccess();}
     Rebuild(p);
     var applied=(IScaleFeatureData)Tree(p).Single(t=>t.Name==Driver).GetDefinition();
     Check(!applied.IsUniform,"nonuniform setting not retained");
     Near(applied.ScaleX,x,"X scale");Near(applied.ScaleY,1.0,"Y");Near(applied.ScaleZ,1.0,"Z");
  }
  static void Monitor154(string[] args){
    bool testing=args[1]=="monitor_test";
    string src=Path.GetFullPath(args[2]);
    var approval=js.Deserialize<Dictionary<string,string>>(File.ReadAllText(Path.Combine(src,"approval.json")));
    foreach(var row in approval){
      Check(Path.GetFileName(row.Key)==row.Key&&!row.Key.Contains("..")&&row.Key.IndexOf(':')<0,"invalid relative file");
      Check(Hash(Path.Combine(src,row.Key))==row.Value,"approved input changed "+row.Key);
    }
    Check(approval.ContainsKey("job.json")&&approval.ContainsKey("seed.json"),"missing approved records");
    var job=js.Deserialize<Assemblage>(File.ReadAllText(Path.Combine(src,"job.json")));
    var name=job.name;
    Check(System.Text.RegularExpressions.Regex.IsMatch(name,"^[a-zA-Z0-9_-]+$")&&job.members.Length>0,"case name");
    string root=outdir;home=root;app.SetCurrentWorkingDirectory(root);
    foreach(var row in approval)File.Copy(Path.Combine(src,row.Key),Path.Combine(root,row.Key));
    string master=Path.Combine(root,name+".SLDDRW");
    string file=Path.Combine(root,job.members.Length==1?job.members[0].file:name+".SLDASM");
    foreach(var x in job.members)Check(Path.GetFileName(x.file)==x.file&&approval.ContainsKey(x.file)&&x.file.EndsWith(".SLDPRT",StringComparison.OrdinalIgnoreCase),"member name");
    string anchor=Path.Combine(root,"Frame-"+name+".SLDDRW");
    File.Copy(master,anchor);
    if(job.members.Length>1)foreach(var row in job.members)Open(Path.Combine(root,row.file),1);
    var m=Open(file,job.members.Length>1?2:1,true);var frame=Open(anchor,3);Activate(m);Rebuild(m);
    var docs=Children154(m,job,root);
    string hash=Hash(master),state=null;int next=0,skipped=0,step=0;
    var masterView=Views((IDrawingDoc)frame).Skip(1).First();
    Local(masterView.ReferencedDocument,file);string cfg=m.ConfigurationManager.ActiveConfiguration.Name;
    Check(masterView.ReferencedConfiguration==cfg,"initial config");
    var baseline=V154(m);
    var ps=new ProcessStartInfo(Path.GetFullPath(args[3]),"-B \""+Path.GetFullPath(args[4])+"\"");
    ps.UseShellExecute=false;ps.RedirectStandardInput=true;ps.RedirectStandardOutput=true;ps.CreateNoWindow=true;
    using(var worker=Process.Start(ps))using(var feed=new Feed()){
      feed.Bind(m);if(job.members.Length>1)foreach(var p in docs)feed.Bind(p);
      if(!testing){
       Console.CancelKeyPress+=(o,e)=>{e.Cancel=true;exitWatch=true;};
       app.Visible=true;app.UserControl=true;app.CommandInProgress=false;handedOff=true;
       Log("Adjust the Adjust154 feature, rebuild and save the working copy. Ctrl+C stops this listener.");
      }
      int saved=0;
      try{
       for(;;){
        if(exitWatch)break;
        if(testing){
          if(step==4)break;
          if(step==1||step==2)foreach(var part in docs){
            if(job.name=="Rail"&&step==1)ShapeX(part,1.04);
            else Scale154(part,step==1?1.04:1.0);
            Persist(part);
          }
          ResumeAfterChild(m);m.SetSaveFlag();Persist(m);step++;
        }
        if(!feed.Wait(testing?4000:200)){Check(!testing,"no event");continue;}
        long latency=Tick.ElapsedMilliseconds-feed.last;
        feed.queued=false;
        if(feed.saves==saved)continue;
        saved=feed.saves;
        Local(m,file);Check(cfg==m.ConfigurationManager.ActiveConfiguration.Name,"configuration changed");
        Check(Hash(master)==hash&&Hash(Path.Combine(root,"seed.json"))==approval["seed.json"],"master changed");
        Guard154(root);
        if(!testing&&(m.GetSaveFlag()||docs.Any(p=>p.GetSaveFlag())||m.Extension.NeedsRebuild2!=0)){
         Log("HOLD / save all component changes and rebuild master");continue;
        }
        string data=Fingerprint154(m,job,root);
        if(data==state){skipped++;Log("SKIP duplicate saved state");continue;}
        var f=docs.Select(z=>(IScaleFeatureData)Tree(z).Single(x=>x.Name==Driver).GetDefinition()).ToList();
        double value=f[0].IsUniform?f[0].ScaleUniform:f[0].ScaleX;
        var scales=f[0].IsUniform?new[]{value,value,value}:new[]{value,f[0].ScaleY,f[0].ScaleZ};
        foreach(var spec in f){
           var scale=spec.IsUniform?new[]{spec.ScaleUniform,spec.ScaleUniform,spec.ScaleUniform}:new[]{spec.ScaleX,spec.ScaleY,spec.ScaleZ};
           Check(scale.All(x=>x>=.5&&x<=2.0)&&scale.Zip(scales,(x,y)=>Math.Abs(x-y)).Max()<1e-9,"mixed transforms");
        }
        double volume=V154(m);Near(volume,baseline*scales.Aggregate((x,y)=>x*y),"volume vs driver",Math.Max(.001,baseline*.00005));
        home=Path.Combine(root,"r"+next);Directory.CreateDirectory(home);
        Report("event",new{revision=next,requested=value,scales,saves=saved,rebuilt=feed.rebuild,volume,baseline,state=data,debounced_ms=latency});
        bool old=app.CommandInProgress;feed.work=true;
        try{
          app.CommandInProgress=true;
          Render154(m,root,master,worker,next,false);
          Local(m,file);Guard154(root);
          Check(data==Fingerprint154(m,job,root)&&Hash(master)==hash&&cfg==m.ConfigurationManager.ActiveConfiguration.Name,"change during refresh");
          Index154(root,next,data);state=data;next++;feed.passes++;
          Log("READY revision "+next+" after "+latency+" ms quiet");
        }finally{
          app.CommandInProgress=old;feed.work=false;
        }
       }
       home=root;Report("trace",new{events=feed.events,rebuild=feed.rebuild,saved=feed.saves,revisions=feed.passes,coalesced=feed.busyCount,skippedDuplicate=skipped>0});
       if(testing)Check(next==3&&skipped==1,"unexpected event count");
      }finally{worker.StandardInput.Close();worker.WaitForExit(3000);}
    }
    if(testing)LocalClose();
  }
}
