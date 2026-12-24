using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Threading;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 const string Managed154="SW154-SYNC";
 static readonly Stopwatch Tick=Stopwatch.StartNew();
 class Feed:IDisposable{
   public int rebuild,saves,busyCount,passes;
   List<DPartDocEvents_Event> parts=new List<DPartDocEvents_Event>();
   List<DAssemblyDocEvents_Event> assemblies=new List<DAssemblyDocEvents_Event>();
   public bool work,queued;
   public long last;
   public List<string> events=new List<string>();
   public void Bind(IModelDoc2 model){
     if(model.GetType()==1){
      var p=(DPartDocEvents_Event)model;parts.Add(p);p.RegenPostNotify+=OnRegen;p.FileSavePostNotify+=OnSave;
     }else{
      var a=(DAssemblyDocEvents_Event)model;assemblies.Add(a);a.RegenPostNotify+=OnRegen;a.FileSavePostNotify+=OnSave;
     }
   }
   int Enqueue(string reason){
    last=Tick.ElapsedMilliseconds;queued=true;
    if(work)busyCount++;
    if(events.Count<3000)events.Add(last+" "+(work?"during ":"")+reason);
    return 0;
   }
   int OnRegen(){rebuild++;return Enqueue("rebuild");}
   int OnSave(int type,string file){saves++;return Enqueue("saved "+type+" "+Path.GetFileName(file));}
   public bool Wait(long timeout){
    long limit=Tick.ElapsedMilliseconds+timeout;
    do{System.Windows.Forms.Application.DoEvents();if(queued&&!work&&Tick.ElapsedMilliseconds-last>500)return true;Thread.Sleep(30);}while(Tick.ElapsedMilliseconds<limit);
    return false;
   }
   public void Dispose(){
    foreach(var p in parts){p.RegenPostNotify-=OnRegen;p.FileSavePostNotify-=OnSave;}
    foreach(var a in assemblies){a.RegenPostNotify-=OnRegen;a.FileSavePostNotify-=OnSave;}
   }
 }
 #pragma warning disable 0649
 class Path154{public int index; public string kind;public double[][] paper;}
 class Plan154{public Path154[] paths;}
 #pragma warning restore 0649
 static void Ask154(Process worker,string op,string dir,bool inject){
    worker.StandardInput.WriteLine(js.Serialize(new{op,dir,inject}));
    var done=worker.StandardOutput.ReadLineAsync();
    Check(done.Wait(240000)&&done.Result=="OK","independent check failed "+op);
 }
 static List<IEdge> Scan154(IModelDoc2 model,IView view,string root){
    var list=new List<IEdge>();var info=new List<object>();var screen=view.ModelToViewTransform;
    var assembly=model.GetType()==2?(IAssemblyDoc)model:null;
    var components=Arr(view.GetVisibleComponents()).Cast<Component2>().ToArray();
    Log("visible components "+components.Length);
    foreach(var c in components){
      var owner=(IComponent2)c;
      IMathTransform tx=null;
      string name=Path.GetFileName(model.GetPathName());
      if(assembly!=null){
        var item=Arr(assembly.GetComponents(true)).Cast<IComponent2>().Single(x=>owner.Name2.EndsWith("/"+x.Name2));
        name=Path.GetFileName(item.GetPathName());tx=item.Transform2;Local((IModelDoc2)item.GetModelDoc2(),Path.Combine(root,name));
      }
      foreach(var e in Arr(view.GetVisibleEntities2(c,1)).Cast<IEdge>()){
        var cv=(ICurve)e.GetCurve();
        if(cv==null)continue;
        var first=(IVertex)e.GetStartVertex();var end=(IVertex)e.GetEndVertex();
        if(first==null||end==null)continue;
        string kind=cv.IsLine()?"line":cv.IsBcurve()?"spline":cv.IsCircle()?"arc":null;
        if(kind==null)continue;
        var p=(double[])first.GetPoint();var q=(double[])end.GetPoint();
        var a=PointOnView(p,tx,screen);var b=PointOnView(q,tx,screen);
        if(Diff(a,b)<.4)continue;
        info.Add(new{index=list.Count,a,b,kind,name});list.Add(e);
      }
    }
    Report("edges",info);Log("visible edges "+list.Count);
    return list;
 }
 static object[] ReadManaged154(IView v){
    var values=new List<object>();var sk=(ISketch)v.GetSketch();var tx=sk.ModelToSketchTransform.IInverse();
    foreach(var seg in Arr(sk.GetSketchSegments()).Cast<ISketchSegment>().Where(x=>x.Layer==Managed154)){
      var pc=(ICurve)seg.GetCurve();bool closed=false,period=false;double a=0,b=0;
      Check(pc!=null&&pc.GetEndParams(out a,out b,out closed,out period)&&!closed&&!seg.ConstructionGeometry,"invalid managed segment");
      double[][] points;
      string kind;
      if(pc.IsLine()){
       var line=(ISketchLine)seg;var p=(ISketchPoint)line.GetStartPoint2();var q=(ISketchPoint)line.GetEndPoint2();
       points=new[]{PointOnView(new[]{p.X,p.Y,p.Z},null,tx),PointOnView(new[]{q.X,q.Y,q.Z},null,tx)};
       kind="line";
      }else{
       Check(pc.IsBcurve(),"expected B-spline");points=CurveSample(pc,a,b,null,tx);kind="spline";
      }
      values.Add(new{kind,points});
    }
    return values.ToArray();
 }
 static void Render154(IModelDoc2 m,string root,string master,Process worker,int generation,bool inject){
   string model=m.GetPathName();
   var sheet=Path.Combine(root,Path.GetFileNameWithoutExtension(master)+"-sync-"+generation+".SLDDRW");
   File.Copy(master,sheet);
   Activate(m);
   Save(m,Path.Combine(home,"source.step"));
   var d=Open(sheet,3);
   int expected=0;string viewName=null,config=null;
   try{
    Rebuild(d);var dr=(IDrawingDoc)d;var v=Views(dr).Skip(1).First();Local(v.ReferencedDocument,model);
    config=v.ReferencedConfiguration;viewName=v.GetName2();
    Check(v.GetHiddenEdgeCount()==0&&v.GetDisplayMode2()==2&&config==m.ConfigurationManager.ActiveConfiguration.Name,"master has hidden edges, display or configuration changed");
    Report("views",ReadDrawing(d,model));Save(d,Path.Combine(home,"before.dxf"));
    var edges=Scan154(m,v,root);
    Ask154(worker,"plan",home,inject);
    var job=js.Deserialize<Plan154>(File.ReadAllText(Path.Combine(home,"plan.json")));
    expected=job.paths.Length;
    Check(expected>0&&expected<=80&&job.paths.Select(x=>x.index).Distinct().Count()==expected,"target count");
    Check(dr.ActivateView(viewName),"target view");
    d.ClearSelection2(true);
    foreach(var row in job.paths){
     var edge=edges[row.index];Check(v.SelectEntity(edge,true),"native edge selection");
    }
    Check(((ISelectionMgr)d.SelectionManager).GetSelectedObjectCount2(-1)==expected,"selection changed");
    dr.HideEdge();d.ClearSelection2(true);Rebuild(d);
    v=Views(dr).Skip(1).First();Check(v.GetHiddenEdgeCount()==expected,"hidden count");
    Save(d,Path.Combine(home,"missing.dxf"));
    var lm=(ILayerMgr)d.GetLayerManager();Check(lm.GetLayer(Managed154)==null,"managed layer present in source");
    var old=lm.GetCurrentLayer();lm.AddLayer(Managed154,"Associated review overlay, regenerate on model changes",0,0,1);
    var layer=(ILayer)lm.GetLayer(Managed154);layer.Visible=true;layer.Printable=true;lm.SetCurrentLayer(Managed154);
    var sm=d.SketchManager;bool prior=sm.AddToDB;
    try{
     Check(dr.ActivateView(viewName),"cannot activate");var tx=((ISketch)v.GetSketch()).ModelToSketchTransform;
     sm.AddToDB=true;
     foreach(var row in job.paths){
       var pts=row.paper.Select(p=>PtTx(p[0]/1000,p[1]/1000,tx)).ToArray();
       ISketchSegment seg;
       if(row.kind=="line")seg=sm.CreateLine(pts[0][0],pts[0][1],0,pts[1][0],pts[1][1],0);
       else seg=sm.CreateSpline2(pts.SelectMany(q=>new[]{q[0],q[1],0.0}).ToArray(),false);
       Check(seg!=null,"replacement failed");seg.Layer=Managed154;
     }
    }finally{sm.AddToDB=prior;dr.ActivateView("");lm.SetCurrentLayer(old);}
    Rebuild(d);Check(ReadManaged154(v).Length==expected,"staged count mismatch");Persist(d);
   }finally{Close(d);}
   var fresh=Open(sheet,3);
   try{
    Rebuild(fresh);var v=Views((IDrawingDoc)fresh).Skip(1).First();
    Local(v.ReferencedDocument,model);Check(viewName==v.GetName2()&&v.ReferencedConfiguration==config,"view changed");
    var lm=(ILayerMgr)fresh.GetLayerManager();var ly=(ILayer)lm.GetLayer(Managed154);
    Check(ly!=null&&ly.Visible&&ly.Printable,"layer hidden");
    var data=ReadManaged154(v);
    Check(v.GetHiddenEdgeCount()==expected&&data.Length==expected,"lost after reopen");
    Report("native",data);Report("reopened",ReadDrawing(fresh,model));
    Save(fresh,Path.Combine(home,"after.dxf"));Save(fresh,Path.Combine(home,"after.pdf"));
   }finally{Close(fresh);}
   Ask154(worker,"review",home,inject);
   Report("revision",new{generation,master=Hash(master),sheet=Path.GetFileName(sheet),hash=Hash(sheet),expected,viewName,config});
   Log("VERIFIED "+Path.GetFileName(sheet)+" managed="+expected);
 }
 static IModelDoc2[] Children154(IModelDoc2 m,Assemblage job,string root){
    if(job.members.Length==1){Local(m,Path.Combine(root,job.members[0].file));return new[]{m};}
    var a=(IAssemblyDoc)m;var all=Arr(a.GetComponents(true)).Cast<IComponent2>().ToArray();
    Check(all.Length==job.members.Length&&!a.HasUnloadedComponents(),"changed membership");
    var result=new List<IModelDoc2>();
    foreach(var row in job.members){
     var c=all.Single(q=>Path.GetFileName(q.GetPathName())==row.file);
     var p=(IModelDoc2)c.GetModelDoc2();Local(p,Path.Combine(root,row.file));
     Check(c.ReferencedConfiguration==row.configuration&&c.IsFixed()&&c.GetSuppression2()>0,"suppressed, moved or reconfigured");
     var data=(double[])c.Transform2.ArrayData;
     for(int k=0;k<13;k++)Near(data[k],Matrix(row)[k],"placement",1e-8);
     result.Add(p);
    }
    return result.ToArray();
 }
 static string Fingerprint154(IModelDoc2 m,Assemblage job,string root){
    var children=Children154(m,job,root);
    var vals=new List<string>();
    for(int i=0;i<children.Length;i++){
      var p=children[i];
      Check(p.ConfigurationManager.ActiveConfiguration.Name==job.members[i].configuration,"child configuration");
      var sf=(IScaleFeatureData)Tree(p).Single(t=>t.Name==Driver).GetDefinition();
      vals.Add(sf.IsUniform?sf.ScaleUniform.ToString("R"):String.Join(",",new[]{sf.ScaleX,sf.ScaleY,sf.ScaleZ}));
      var bodies=Arr(((IPartDoc)p).GetBodies2(0,false)).Cast<IBody2>().ToArray();
      Check(bodies.Length==1,"body count changed");
      vals.Add(bodies[0].GetFaceCount().ToString());
      vals.Add(Math.Round(V154(p),6).ToString("R"));
    }
    return String.Join("/",vals);
 }
 static void ResumeAfterChild(IModelDoc2 model){
    int e=0;var activated=(IModelDoc2)app.ActivateDoc3(model.GetTitle(),false,1,ref e);
    Check(activated!=null&&(e==0||e==2&&model.GetType()==2),"unexpected activation "+e);
    Local(activated,model.GetPathName());
    if(e==2)Log("Child changed. Rebuilding assembly after activation warning 2.");
    Rebuild(model);Check(model.Extension.NeedsRebuild2==0,"unresolved rebuild");
 }
 static void LiveJob(string src,string name,Process worker,bool inject,int stages){
    var folder=Path.Combine(src,name);var root=Path.Combine(outdir,name);
    Check(name==Path.GetFileName(name),"job id");
    var job=js.Deserialize<Assemblage>(File.ReadAllText(Path.Combine(folder,"job.json")));
    Check(job.name==name,"manifest");
    Directory.CreateDirectory(root);app.SetCurrentWorkingDirectory(root);
    foreach(var f in Directory.GetFiles(folder,"*.SLD*")){
      if(Path.GetFileName(f).StartsWith("~"))continue;
      File.Copy(f,Path.Combine(root,Path.GetFileName(f)));
    }
    var master=Path.Combine(root,name+".SLDDRW");
    var origin=Hash(master);
    string model=Path.Combine(root,job.members.Length==1?job.members[0].file:name+".SLDASM");
    if(job.members.Length>1)foreach(var row in job.members)Open(Path.Combine(root,row.file),1);
    var m=Open(model,job.members.Length==1?1:2,true);
    string anchor=Path.Combine(root,"Anchor-"+name+".SLDDRW");
    File.Copy(master,anchor);var anchorDoc=Open(anchor,3);
    Activate(m);Rebuild(m);var docs=Children154(m,job,root);
    home=root;
    var baseline=V154(m);Log("watching "+model+" docs="+app.GetDocumentCount());
    var feed=new Feed();
    try{
      feed.Bind(m);
      if(m.GetType()==2)foreach(var p in docs)feed.Bind(p);
      var driver=new[]{1.0,1.065,.965,1.0};
      string fingerprint=null;
      for(int k=0;k<stages;k++){
       int saved=feed.saves,rebuilt=feed.rebuild;
       double amount=driver[k];long start=Tick.ElapsedMilliseconds;
       if(k>0){
        foreach(var p in docs){
         var handle=(IModelDoc2)app.GetOpenDocumentByName(p.GetPathName());
         Check(handle!=null,"target not open");Scale154(handle,amount);Persist(handle);
        }
       }
       ResumeAfterChild(m);m.SetSaveFlag();Persist(m);
       Check(feed.Wait(4000),"no native change event");
       Log("CALLBACK "+name+" "+k+" saved="+(feed.saves-saved)+" rebuilt="+(feed.rebuild-rebuilt));
       Check(feed.saves>saved&&feed.rebuild>rebuilt,"missing post event");
       feed.queued=false;feed.work=true;
       try{
        string state=Fingerprint154(m,job,root);
        Check(fingerprint!=state,"unchanged shape");
        double volume=V154(m);
        Near(volume,baseline*Math.Pow(amount,3),"model volume",Math.Max(.001,baseline*.00005));
        Check(Hash(master)==origin,"master edited");
        home=Path.Combine(root,"r"+k);Directory.CreateDirectory(home);
        Report("event",new{revision=k,requested=amount,saves=feed.saves-saved,rebuilt=feed.rebuild-rebuilt,volume,baseline,state,debounced_ms=Tick.ElapsedMilliseconds-start});
        Render154(m,root,master,worker,k,inject);
        Log("After publish, open documents="+app.GetDocumentCount());
        Check(state==Fingerprint154(m,job,root)&&Hash(master)==origin,"changed during update");
        Index154(root,k,state);feed.passes++;fingerprint=state;
       }finally{feed.work=false;}
      }
      Activate(m);Rebuild(m);m.SetSaveFlag();Persist(m);Check(feed.Wait(4000),"save replay");
      Check(Fingerprint154(m,job,root)==fingerprint,"repeat changed");
      home=root;Report("trace",new{events=feed.events,rebuild=feed.rebuild,saved=feed.saves,revisions=feed.passes,coalesced=feed.busyCount,skippedDuplicate=true});
    }finally{feed.Dispose();}
    LocalClose();Log("LIVE PASS "+name);
 }
 static void Index154(string root,int generation,string state){
    var from=Path.Combine(root,"r"+generation,"revision.json");
    var info=js.Deserialize<Dictionary<string,object>>(File.ReadAllText(from));
    var current=Path.Combine(root,"latest.json");var temp=Path.Combine(root,Guid.NewGuid().ToString("N")+".tmp");
    info["fingerprint"]=state;File.WriteAllText(temp,js.Serialize(info));
    if(File.Exists(current))File.Replace(temp,current,null);else File.Move(temp,current);
 }
 static void Live154(string[] args){
  string path=Path.GetFullPath(args[2]);
  var ps=new ProcessStartInfo(Path.GetFullPath(args[3]),"-B \""+Path.GetFullPath(args[4])+"\"");
  ps.UseShellExecute=false;ps.RedirectStandardInput=true;ps.RedirectStandardOutput=true;ps.CreateNoWindow=true;
  using(var worker=Process.Start(ps)){
   try{
    foreach(string arg in args.Skip(5)){
      string[] row=arg.Split(':');
      try{LiveJob(path,row[0],worker,true,int.Parse(row[1]));}
      catch(Exception ex){Log("HOLD "+arg+" "+ex);LocalClose();}
    }
   }finally{worker.StandardInput.Close();worker.WaitForExit(4000);}
  }
 }
}
