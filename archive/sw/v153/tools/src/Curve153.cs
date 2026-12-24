using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 class PlanCurve {public int index;public bool repair;public double previous;public double[][] paper;}
 class PlanFront {public string id,view;public double[] frame;public Dictionary<string,string> files;public PlanCurve[] curves;}
 #pragma warning restore 0649
 const string DrawLayer="SW153-PROFILE";
 static double[] PointOnView(double[] p,IMathTransform local,IMathTransform screen){
    var a=(IMathPoint)((IMathUtility)app.GetMathUtility()).CreatePoint(p);
    if(local!=null)a=(IMathPoint)a.MultiplyTransform(local);
    return ((double[])((IMathPoint)a.MultiplyTransform(screen)).ArrayData).Take(2).Select(x=>x*1000).ToArray();
 }
 static double[] Apply(double[] point,double[] m){
   if(m==null)return point;
   return Enumerable.Range(0,3).Select(k=>m[9+k]+m[12]*(point[0]*m[k]+point[1]*m[k+3]+point[2]*m[k+6])).ToArray();
 }
 static double[][] CurveSample(ICurve pc,double start,double end,IMathTransform local,IMathTransform screen){
    var a=local==null?null:(double[])local.ArrayData;var b=(double[])screen.ArrayData;
    return Enumerable.Range(0,101).Select(i=>Apply(Apply((double[])pc.Evaluate2(start+(end-start)*i/100.0,0),a),b).Take(2).Select(x=>x*1000).ToArray()).ToArray();
 }
 static double U(ICurve c,double[] p){return ((double[])c.GetClosestPointOn(p[0],p[1],p[2]))[3];}
 static double Diff(double[] a,double[] b){return Math.Max(Math.Abs(a[0]-b[0]),Math.Abs(a[1]-b[1]));}
 static bool Same(PlanCurve c,double[] a,double[] b){
    return (Diff(c.paper[0],a)<1e-5&&Diff(c.paper.Last(),b)<1e-5)||(Diff(c.paper.Last(),a)<1e-5&&Diff(c.paper[0],b)<1e-5);
 }
 static IView Front(IModelDoc2 doc,PlanFront job){
    var v=Views((IDrawingDoc)doc).Skip(1).Single(q=>q.GetName2()==job.view);
    var tx=(double[])v.ModelToViewTransform.ArrayData;
    Check(v.GetDisplayMode2()==2&&tx.Length==job.frame.Length,"wrong view");
    for(int j=0;j<tx.Length;j++)Near(tx[j],job.frame[j],"view changed",1e-9);
    return v;
 }
 static void CorrectCurves(string[] args){
    var job=js.Deserialize<PlanFront>(File.ReadAllText(args[3]));string root=Path.GetFullPath(args[2]);
    home=outdir;app.SetCurrentWorkingDirectory(home);
    foreach(var k in job.files){
      Check(k.Key==Path.GetFileName(k.Key)&&Hash(Path.Combine(root,k.Key))==k.Value,"source revision");
      File.Copy(Path.Combine(root,k.Key),Path.Combine(home,k.Key));
    }
    Check(job.id==Path.GetFileName(job.id),"name");
    string sheet=Path.Combine(home,job.id+".SLDDRW"),file=Path.ChangeExtension(sheet,".SLDASM");
    var doc=Open(sheet,3);
    try{
     Rebuild(doc);var dr=(IDrawingDoc)doc;var v=Front(doc,job);
     Local(v.ReferencedDocument,file);Check(v.GetHiddenEdgeCount()==0,"existing hidden edges");
     var model=(IAssemblyDoc)v.ReferencedDocument;
     var samples=new List<object>();var remaining=job.curves.ToList();var affected=new List<IEdge>();
     var screen=v.ModelToViewTransform;
     foreach(var c in Arr(v.GetVisibleComponents()).Cast<Component2>()){
       var comp=(IComponent2)c;
       var asm=Arr(model.GetComponents(true)).Cast<IComponent2>().Single(q=>comp.Name2.EndsWith("/"+q.Name2));
       Local((IModelDoc2)asm.GetModelDoc2(),Path.Combine(home,Path.GetFileName(asm.GetPathName())));
       var tr=asm.Transform2;
       foreach(var edge in Arr(v.GetVisibleEntities2(c,1)).Cast<IEdge>()){
         var pc=(ICurve)edge.GetCurve();if(pc==null||!pc.IsBcurve())continue;
         var p=(double[])((IVertex)edge.GetStartVertex()).GetPoint();var q=(double[])((IVertex)edge.GetEndVertex()).GetPoint();
         var a=PointOnView(p,tr,screen);var b=PointOnView(q,tr,screen);
         var link=remaining.Single(y=>Same(y,a,b));remaining.Remove(link);
         var pts=CurveSample(pc,U(pc,p),U(pc,q),tr,screen);
         Check(Diff(pts.First(),a)<.00001&&Diff(pts.Last(),b)<.00001,"bad native extent");
         samples.Add(new{component=comp.Name2,link.index,points=pts});
         if(link.repair)affected.Add(edge);
       }
     }
     Report("original_edges",samples);Check(remaining.Count==0&&affected.Count>0,"incomplete references");
     Log("Native samples "+samples.Count+" repairs "+affected.Count);
     Check(dr.ActivateView(v.GetName2()),"activate view");doc.ClearSelection2(true);
     foreach(var edge in affected)Check(v.SelectEntity(edge,true),"edge selection");
     int count=((ISelectionMgr)doc.SelectionManager).GetSelectedObjectCount2(-1);
     Log("selected "+count);Check(count==affected.Count,"selection count");
     dr.HideEdge();doc.ClearSelection2(true);Rebuild(doc);
     v=Front(doc,job);Log("hidden "+v.GetHiddenEdgeCount());
     Check(v.GetHiddenEdgeCount()==affected.Count,"unexpected hidden edges");
     var lm=(ILayerMgr)doc.GetLayerManager();Check(lm.GetLayer(DrawLayer)==null,"existing layer");
     var old=lm.GetCurrentLayer();lm.AddLayer(DrawLayer,"STEP validated B-splines. Regenerate on changes.",0,0,1);
     var layer0=(ILayer)lm.GetLayer(DrawLayer);layer0.Visible=true;layer0.Printable=true;lm.SetCurrentLayer(DrawLayer);
     var sm=doc.SketchManager;var prior=sm.AddToDB;
     try{
       Check(dr.ActivateView(v.GetName2()),"activate for splines");
       var tx=((ISketch)v.GetSketch()).ModelToSketchTransform;sm.AddToDB=true;
       foreach(var link in job.curves.Where(y=>y.repair)){
         double[] xyz=link.paper.SelectMany(z=>PtTx(z[0]/1000,z[1]/1000,tx).Take(2).Concat(new double[]{0})).ToArray();
         var seg=sm.CreateSpline2(xyz,false);Check(seg!=null,"native spline creation");seg.Layer=DrawLayer;
       }
     }finally{sm.AddToDB=prior;dr.ActivateView("");lm.SetCurrentLayer(old);}
     Rebuild(doc);Persist(doc);
    }finally{Close(doc);}
    Check(app.GetDocumentCount()==0,"open documents");
    var fresh=Open(sheet,3);
    try{
      Rebuild(fresh);var v=Front(fresh,job);Local(v.ReferencedDocument,file);
      var sk=(ISketch)v.GetSketch();var tr=sk.ModelToSketchTransform.IInverse();var samples=new List<object>();
      foreach(var seg in Arr(sk.GetSketchSegments()).Cast<ISketchSegment>().Where(x=>x.Layer==DrawLayer)){
       var pc=(ICurve)seg.GetCurve();bool closed=false,period=false;double a=0,b=0;
       Check(pc.IsBcurve()&&pc.GetEndParams(out a,out b,out closed,out period)&&!closed&&!seg.ConstructionGeometry,"not a visible open B-spline");
       samples.Add(CurveSample(pc,a,b,null,tr));
      }
      Report("restored",samples);Report("drawing",ReadDrawing(fresh,file));
      Log("after reopen "+samples.Count+" hidden="+v.GetHiddenEdgeCount());
      Check(v.GetHiddenEdgeCount()==samples.Count&&samples.Count==job.curves.Count(q=>q.repair),"lost spline");
      Save(fresh,Path.Combine(home,"drawing.dxf"));Save(fresh,Path.Combine(home,"drawing.pdf"));
    }finally{Close(fresh);}
    Check(app.GetDocumentCount()==0,"unclosed reference");
    foreach(var k in job.files)if(!k.Key.EndsWith(".SLDDRW",StringComparison.OrdinalIgnoreCase))
      Check(Hash(Path.Combine(home,k.Key))==k.Value,"unintended model write");
 }
}
