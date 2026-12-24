using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 public class Detail158 {
    public double[] center{get;set;}
    public double scale{get;set;}
    public double radius{get;set;}
 }
 static IModelDoc2 sheet;
 static string drawing;
 static void Note157(double a,double b,string text,double size){
   sheet.ClearSelection2(true);var note=(INote)sheet.InsertNote(text);Check(note!=null,"title");
   var an=(IAnnotation)note.GetAnnotation();var f=(ITextFormat)an.GetTextFormat(0);
   f.CharHeight=size;f.Bold=size>.0039;f.TypeFaceName="Arial";an.SetTextFormat(0,false,f);
   an.SetPosition2(a,b,0);sheet.ClearSelection2(true);
 }
 static void MakeSheet157(){
   var titles=(string[])m.GetModelViewNames();
   double W=us?.4318:.42,H=us?.2794:.297;
   int paper=us?2:8;sheet=New("gb_a3.drwdot",paper,W,H);
   var dr=(IDrawingDoc)sheet;var sh=(ISheet)dr.GetCurrentSheet();
   dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",W,H,"Default",true,0,0,0,0,1,1);
   Settings(sheet);Check(sheet.Extension.SetUserPreferenceInteger(542,0,0),"section preference");
   Check(first?dr.Create1stAngleViews2(path):dr.Create3rdAngleViews2(path),"orthographic");
   double x=.098,y=first?H-.085:.085,yt=first?.071:H-.071;
   int i=0;
   foreach(var v in Views(dr)){
     v.UseSheetScale=0;v.ScaleDecimal=sp.scale;v.SetDisplayMode3(false,1,false,true);
     v.Position=new double[]{i==2?.226:x,i==1?yt:y};i++;
   }
   Check(i==3,"three views");
   sheet.ClearSelection2(true);sheet.ForceRebuild3(false);
   Check(sheet.Extension.SelectByID2(Views(dr).First().GetName2(),"DRAWINGVIEW",0,0,0,false,0,null,0),"select");
   var all=dr.InsertModelAnnotations4(0,32768|524288|8,true,true,true,true,false,false) as object[];
   Log("Annotations "+(all==null?0:all.Length));
   // Group leaders point to the seed circle, not the centre of the entire pattern.
   var seeds=sp.holes.GroupBy(h=>h.diameter).Select((g,j)=>new {
       name="BoreDia"+(j+1)+"@Bores"+(j+1)+"Sketch",target=sp.leaders[j]
   }).ToDictionary(t=>t.name,t=>t.target);
   foreach(var v in Views(dr)){
     foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
       var d=(IDimension)dd.GetDimension2(0);var an=(IAnnotation)dd.GetAnnotation();
       string k=String.Join("@",d.FullName.Split('@').Take(2));
       if(!linked.ContainsKey(k)) {an.Visible=3;continue;}
       if(k==key157)an.SetPosition2(x+.069,yt+.005,0);
       else{
         var dest=seeds[k];
         an.SetPosition2(x+dest[0]*.001,y+dest[1]*.001,0);
       }
     }
   }
   sheet.ClearSelection2(true);
   var iso=dr.CreateDrawViewFromModelView3(path,titles[7],.352,yt,0);
   Check(iso!=null,"axon");iso.UseSheetScale=0;iso.ScaleDecimal=sp.scale*.8;iso.SetDisplayMode3(false,2,false,true);
   sheet.ClearSelection2(true);
   Check(dr.ActivateView(Views(dr).First().GetName2()),"front");
   var tool=sheet.SketchManager;ISketchSegment segment;
   double end=sp.extent[0]*.0005+.007/sp.scale;
   tool.AddToDB=true;try{segment=(ISketchSegment)tool.CreateLine(-end,sp.level*.001,0,end,sp.level*.001,0);}finally{tool.AddToDB=false;}
   Check(segment!=null&&segment.Select4(false,null),"cut segment");
   var section=dr.CreateSectionViewAt5(.343,y,0,"A",1,null,0);
   Check(section!=null,"section");section.Position=new double[]{.343,y};
   section.SetDisplayMode3(false,2,false,true);
   sheet.ClearSelection2(true);
   Check(dr.ActivateView(Views(dr).First().GetName2()),"front detail");
   var plan=sp.detail;
   ISketchSegment circle;
   tool.AddToDB=true;
   try{circle=tool.CreateCircleByRadius(plan.center[0]*.001,plan.center[1]*.001,0,plan.radius*.001);}
   finally{tool.AddToDB=false;}
   Check(circle!=null&&circle.Select4(false,null),"detail circle");
   var view=(IView)dr.CreateDetailViewAt4(.228,yt,0,3,plan.scale,1,"B",0,false,false,false,1);
   Check(view!=null,"detail view");
   view.SetDisplayMode3(false,2,false,true);
   dr.ActivateView("");sheet.ClearSelection2(true);
   Note157(.010,H-.007,"RECOVERED     /     "+sp.id,.0045);
   Note157(.215,H-.008,sp.profile+"    /    "+(first?"FIRST":"THIRD")+" ANGLE    /    "+(us?"in":"mm")+"    /    SCALE  "+sp.scale.ToString("0.####"),.003);
   Note157(.014,.011,"SOURCE    "+sp.sha256.Substring(0,12).ToUpper()+"    /    1.5.8    /    GEOMETRY REVIEW    /    TOLERANCES NOT SPECIFIED",.0026);
   Check(sheet.ForceRebuild3(false),"draw rebuild");sheet.ViewZoomtofit2();
   Save(sheet,drawing);
 }
 static void Inspect157(double thickness,bool export,bool fault){
   var dr=(IDrawingDoc)sheet;Check(sheet.ForceRebuild3(false),"rebuild sheet");CheckSettings(sheet);
   var prop=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
   Check((prop[4]!=0)==first,"angle");
   var views=Views(dr).ToArray();Check(views.Length==6,"view count");
   var rows=new List<object>();var names=new List<string>();
   foreach(var v in views){
      var link=(IModelDoc2)v.ReferencedDocument;
      Check(link!=null&&String.Equals(link.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"reference");
      var features=new List<object>();var rect=(double[])v.GetOutline();
      foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
         var d=(IDimension)dd.GetDimension2(0);var an=(IAnnotation)dd.GetAnnotation();
         string k=String.Join("@",d.FullName.Split('@').Take(2));
         if(an.Visible==3)continue;
         Check(linked.ContainsKey(k)&&!dd.IsReferenceDim()&&!an.IsDangling()&&an.Visible==1&&!dd.GetOverride()&&dd.ShowDimensionValue,"dimension link");
         var actual=(IDimension)link.Parameter(k);
         var val=(double[])actual.GetSystemValue3(3,new[]{v.ReferencedConfiguration});
         Check(val!=null&&val.Length==1,"config value");Near(val[0]*1e3,linked[k],"actual "+k);
         var show=(IDisplayData)an.GetDisplayData();
         var txt=Enumerable.Range(0,show.GetTextCount()).Select(j=>show.GetTextAtIndex(j)).ToArray();
         var unit=dd.GetUseDocUnits()?sheet.Extension.GetUserPreferenceInteger(47,0):dd.GetUnits();
         Log("read "+k+" "+String.Join("|",txt)+" in "+v.GetName2());
         features.Add(new {id=d.FullName,mm=d.SystemValue*1e3,linkedMM=val[0]*1e3,position=an.GetPosition(),prefix=dd.GetText(1),txt=txt,unitCode=unit,visible=an.Visible,manual=dd.GetOverride(),dangling=an.IsDangling()});
         names.Add(k);
      }
      var s=(IDrSection)v.GetSection();object sec=null;
      if(s!=null){
         Check(!s.GetDisplayOnlySurfaceCut()&&!s.GetPartialSection(),"partial");
         var line=(double[])s.GetLineInfo();
         for(int j=1;j<line.Length;j+=3)Near(line[j]*1e3,sp.level,"cut plane");
         sec=new{line,arrows=s.GetArrowInfo(),hatches=v.GetFaceHatchCount(),label=s.GetLabel(),reversed=s.GetReversedCutDirection()};
      }
      var detail=(IDetailCircle)v.GetDetail();
      rows.Add(new{detail=detail==null?null:detail.GetLabel(),circle=v.GetDetailCircleCount(),section=sec,view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=rect,mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,position=v.Position,configuration=v.ReferencedConfiguration,dimensions=features});
   }
   Check(fault?!names.Contains(key157):names.Count==linked.Count&&linked.Keys.All(t=>names.Contains(t)),"dimension set");
   var tree=Tree(m).Where(t=>t.Name.StartsWith("Blank")||t.Name.StartsWith("Bores")||t.Name.StartsWith("Slot")).Select(t=>t.Name).ToArray();
   var cfg=m.ConfigurationManager.ActiveConfiguration.Name;
   Record("views",new{part=Path.GetFileName(path),sp.profile,sp.projection,sp.sha256,unit=reg.unit,properties=prop,views=rows,thickness,diameter=Diameter(),tree,cfg});
   if(export){Save(m,Path.Combine(home,"body.step"));Save(sheet,Path.Combine(home,"sheet.dxf"));Save(sheet,Path.Combine(home,"sheet.pdf"));}
 }
}
