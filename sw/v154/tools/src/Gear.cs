using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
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
}
