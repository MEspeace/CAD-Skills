using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 class Gap{public int view;public double[] start,end,frame;public double mm;public string config;}
 class Target{public string name,file,part_hash,drw_hash;public Gap[] gaps;}
 #pragma warning restore 0649
 static double[] PtTx(double x,double y,IMathTransform tx){
  var m=(IMathUtility)app.GetMathUtility();var p=(IMathPoint)m.CreatePoint(new[]{x,y,0.0});
  return (double[])((IMathPoint)p.MultiplyTransform(tx)).ArrayData;
 }
 static object Segment(ISketchSegment s,ISketch sk){
  Check(!s.ConstructionGeometry,"construction edge");var l=(ISketchLine)s;
  var a=(ISketchPoint)l.GetStartPoint2();var b=(ISketchPoint)l.GetEndPoint2();
  var t=sk.ModelToSketchTransform.IInverse();
  return new{start=PtTx(a.X,a.Y,t),end=PtTx(b.X,b.Y,t)};
 }
 const string layer="SW152-CHECK";
 static object ReadDrawing(IModelDoc2 d,string p){
  var dr=(IDrawingDoc)d;
  Check(!dr.IsDetailingMode()&&!d.IsOpenedViewOnly()&&dr.GetSheetCount()==1,"drawing state");
  var views=new List<object>();
  foreach(var v in Views(dr).Skip(1)){
   Local(v.ReferencedDocument,p);
   var dims=new List<object>();
   foreach(var dd in Arr(v.GetDisplayDimensions()).Cast<IDisplayDimension>()){
     var an=(IAnnotation)dd.GetAnnotation();if(an.Visible==3)continue;
     var a=dd.GetDimension2(0);
     Check(a!=null&&!an.IsDangling()&&!dd.GetOverride()&&dd.ShowDimensionValue,"invalid dimensions");
     dims.Add(new{key=Key(a),si=a.SystemValue,prefix=dd.GetText(1),text=Rendered(an)});
   }
   var seg=Arr(((ISketch)v.GetSketch()).GetSketchSegments()).Cast<ISketchSegment>().Where(t=>t.Layer==layer).Select(t=>Segment(t,(ISketch)v.GetSketch())).ToArray();
   views.Add(new {view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=(double[])v.GetOutline(),mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,dims,configuration=v.ReferencedConfiguration,segments=seg});
  }
  return new{unit=d.Extension.GetUserPreferenceInteger(47,0),views};
 }
 static void Patch(IModelDoc2 d,Target t,bool update=false){
  var dd=(IDrawingDoc)d;var lm=(ILayerMgr)d.GetLayerManager();
  Check((lm.GetLayer(layer)!=null)==update,"unexpected witness layer state");
  var old=lm.GetCurrentLayer();
  if(!update)Log("AddLayer="+lm.AddLayer(layer,"Reviewed visible gap. Recheck on geometry changes.",0,0,1));
  var target=(ILayer)lm.GetLayer(layer);Check(target!=null,"new review layer");target.Visible=true;target.Printable=true;lm.SetCurrentLayer(layer);
  var vs=Views(dd).Skip(1).ToList();var sm=d.SketchManager;
  bool prior=sm.AddToDB;
  try{
   foreach(var group in t.gaps.GroupBy(a=>a.view)){
    var v=vs[group.Key];var data=(double[])v.ModelToViewTransform.ArrayData;
    Check(dd.ActivateView(v.GetName2()),"activate view");
    Log(v.GetName2()+" position "+String.Join(",",(double[])v.Position)+" sketch "+String.Join(",",(double[])((ISketch)v.GetSketch()).ModelToSketchTransform.ArrayData));
    sm.AddToDB=true;
    foreach(var l in group){
      Check(l.mm>0&&l.mm<=1,"out of range");
      Check(v.ReferencedConfiguration==l.config&&data.Length==l.frame.Length,"configuration");for(int j=0;j<data.Length;j++)Near(data[j],l.frame[j],"view changed",1e-9);
      var tx=((ISketch)v.GetSketch()).ModelToSketchTransform;
      var a=PtTx(l.start[0]/1000,l.start[1]/1000,tx);
      var b=PtTx(l.end[0]/1000,l.end[1]/1000,tx);
      var s=sm.CreateLine(a[0],a[1],0,b[0],b[1],0);
      Check(s!=null,"line insertion");s.Layer=layer;Near(s.GetLength()*1000/((double[])tx.ArrayData)[12],l.mm,"line length");
    }
    sm.AddToDB=prior;d.ClearSelection2(true);
   }
  }finally{sm.AddToDB=prior;dd.ActivateView("");lm.SetCurrentLayer(old);}
 }
 static void ValidatePatch(IModelDoc2 d,Target t){
    var vs=Views((IDrawingDoc)d).Skip(1).ToArray();
    for(int i=0;i<vs.Length;i++){
      var sk=(ISketch)vs[i].GetSketch();
      var segments=Arr(sk.GetSketchSegments()).Cast<ISketchSegment>().Where(x=>x.Layer==layer).ToArray();
      var todo=t.gaps.Where(g=>g.view==i).ToList();
      Check(segments.Length==todo.Count,"segment count after reopen");
      foreach(var seg in segments){
       var l=(ISketchLine)seg;var a=(ISketchPoint)l.GetStartPoint2();var z=(ISketchPoint)l.GetEndPoint2();
       var tx=sk.ModelToSketchTransform.IInverse();
       var p=PtTx(a.X,a.Y,tx);var q=PtTx(z.X,z.Y,tx);
       var g=todo.Single(v=>Math.Abs(v.start[0]-p[0]*1000)<1e-5&&Math.Abs(v.start[1]-p[1]*1000)<1e-5&&Math.Abs(v.end[0]-q[0]*1000)<1e-5&&Math.Abs(v.end[1]-q[1]*1000)<1e-5);
       todo.Remove(g);
      }
    }
 }
 static void Repair(string[] args){
  string source=Path.GetFullPath(args[2]);
  foreach(var t in js.Deserialize<Target[]>(File.ReadAllText(source))){
   if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
   Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[A-Za-z0-9_-]+$"),"case ID");
   home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);
   string original=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(source),t.file)),doc=Path.ChangeExtension(original,".SLDDRW");
   Check(Hash(original)==t.part_hash&&Hash(doc)==t.drw_hash,"changed input");
   string p=Path.Combine(home,Path.GetFileName(original)),f=Path.Combine(home,Path.GetFileName(doc));
   File.Copy(original,p);File.Copy(doc,f);
   app.SetCurrentWorkingDirectory(home);
   var m=Open(p,1);
   try{
    Save(m,Path.Combine(home,"source.step"));
    var d=Open(f,3);
    try{
     Rebuild(d);Report("before",ReadDrawing(d,p));
     if(args[1]=="source"){
       Save(d,Path.Combine(home,"before.dxf"));Save(d,Path.Combine(home,"before.pdf"));
     }else{
       Check(t.gaps!=null&&t.gaps.Length>0&&t.gaps.Length<=4096,"patch data");
       Patch(d,t);Rebuild(d);Report("patched",ReadDrawing(d,p));Persist(d);
     }
    }finally{Close(d);}
   }finally{if(app.GetDocumentCount()>0)app.CloseDoc(Path.GetFileName(p));}
   if(args[1]=="source"){Check(app.GetDocumentCount()==0,"open document");continue;}
   var fresh=Open(f,3);
   try{
     Rebuild(fresh);Report("after",ReadDrawing(fresh,p));
     ValidatePatch(fresh,t);
     var target=(ILayer)((ILayerMgr)fresh.GetLayerManager()).GetLayer(layer);
     Check(target.Printable&&target.Visible,"hidden patch layer");
     Save(fresh,Path.Combine(home,"after.dxf"));Save(fresh,Path.Combine(home,"after.pdf"));
   }finally{Close(fresh);}
   Check(app.GetDocumentCount()==0,"open document");Check(Hash(p)==t.part_hash&&Hash(original)==t.part_hash&&Hash(doc)==t.drw_hash,"changed model");Log("OK "+t.name);
  }
 }
}
