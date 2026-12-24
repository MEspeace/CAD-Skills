using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static double W,H,x,y,xs,yt;
 static void Create156(string name){
    string[] titles=(string[])m.GetModelViewNames();
    W=us?.4318:.42;H=us?.2794:.297;
    int paper=us?2:8;
    var doc=New("gb_a3.drwdot",paper,W,H);
    try{
       var dr=(IDrawingDoc)doc;var sh=(ISheet)dr.GetCurrentSheet();
       dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",W,H,"Default",true,0,0,0,0,1,1);
       Settings(doc);if(job.family=="adapter")Check(doc.Extension.SetUserPreferenceInteger(542,0,0),"section connector");Check(first?dr.Create1stAngleViews2(path):dr.Create3rdAngleViews2(path),"orthographic views");
       doc.ForceRebuild3(false);int i=0;x=.111;xs=.251;y=first?H-.092:.085;yt=first?.076:H-.073;
       foreach(var v in Views(dr)){
          v.UseSheetScale=0;v.ScaleDecimal=.5;v.SetDisplayMode3(false,1,false,true);
          v.Position=new double[]{i==2?xs:x,i==1?yt:y};i++;
       }
       Check(i==3,"three views");doc.ClearSelection2(true);doc.ForceRebuild3(false);
       Check(doc.Extension.SelectByID2(Views(dr).First().GetName2(),"DRAWINGVIEW",0,0,0,false,0,null,0),"select view");
       var anno=dr.InsertModelAnnotations4(0,32768|524288|8,true,true,true,true,false,false) as object[];
       Log("imported "+(anno==null?0:anno.Length));
       foreach(var v in Views(dr)){
          foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
              var d=(IDimension)dd.GetDimension2(0);
              Log("import "+v.GetName2()+" "+d.FullName);
              Place156(dd,d.Name);
          }
       }
       doc.ClearSelection2(true);
       var iso=dr.CreateDrawViewFromModelView3(path,titles[7],.321,yt,0);
       Check(iso!=null,"isometric");iso.UseSheetScale=0;iso.ScaleDecimal=.4;iso.SetDisplayMode3(false,2,false,true);
       doc.ClearSelection2(true);
       var front=Views(dr).First();
       Check(dr.ActivateView(front.GetName2()),"activate cutting view");
       var sm=doc.SketchManager;ISketchSegment segment;
       var offset=job.family=="adapter"?D("py")*.0005:0;
       var end=state.box[0]*.0005+.009;
       sm.AddToDB=true;try{segment=(ISketchSegment)sm.CreateLine(-end,offset,0,end,offset,0);}finally{sm.AddToDB=false;}
       Check(segment!=null&&segment.Select4(false,null),"create section line");
       var section=dr.CreateSectionViewAt5(.351,y,0,"A",1,null,0);
       Check(section!=null,"full section empty");
       section.Position=new double[]{.351,y};section.SetDisplayMode3(false,2,false,true);
       var sec=(IDrSection)section.GetSection();
       Check(sec!=null,"no cut info");Log("cut "+sec.GetLabel()+" line "+String.Join(",",(double[])sec.GetLineInfo()));
       dr.ActivateView("");doc.ClearSelection2(true);Title156(doc,name);Check(doc.ForceRebuild3(false),"drawing rebuild");
       doc.ViewZoomtofit2(); Save(doc,Path.Combine(home,name+".SLDDRW"));
    }finally{Close(doc);}
 }
 static void Note156(IModelDoc2 doc,double a,double b,string s,double size){
    doc.ClearSelection2(true);
    var note=(INote)doc.InsertNote(s);Check(note!=null,"title note");var an=(IAnnotation)note.GetAnnotation();
    var fmt=(ITextFormat)an.GetTextFormat(0);fmt.TypeFaceName="Arial";fmt.Bold=size>.004;fmt.CharHeight=size;
    an.SetTextFormat(0,false,fmt);an.SetPosition2(a,b,0);doc.ClearSelection2(true);
 }
 static void Title156(IModelDoc2 doc,string name){
    Note156(doc,.012,H-.008,"MECHANICAL    /    "+name.Replace('_',' '),.0044);
    Note156(doc,.229,H-.009,job.profile+"     /     "+(first?"FIRST":"THIRD")+" ANGLE     /     "+(us?"in":"mm")+"     /     1:2    ISO 2:5",.003);
    Note156(doc,.217,.013,"1.5.6     /     NATIVE REVIEW     /     FITS AND FINISH NOT SPECIFIED",.0026);
 }
 static void Place156(IDisplayDimension dd,string n){
    var ann=(IAnnotation)dd.GetAnnotation();
    Action<double,double> p=(a,b)=>{ann.SetPosition2(x+a*.001,y+b*.001,0);};
    Action<double,double> t=(a,b)=>{ann.SetPosition2(x+a*.001,yt+b*.001,0);};
    switch(n){
      case "RecessX":case "RecessY":ann.Visible=3;break;
      case "Length":p(0,55);break;
      case "Width":p(us?-79:-69,0);break;
      case "PitchX":p(0,42);break;
      case "PitchY":p(us?-56:-53,0);break;
      case "HubDia":p(-38,-43);break;
      case "CentralDia":p(38,-45);break;
      case "MountDia":p(78,31);break;
      case "RecessDia":p(us?62:52,55);break;
      case "Thickness":t(56,us?13:-1);break;
      case "TotalDepth":t(us?96:74,us?-12:0);break;
      case "SeatDepth":t(-58,10);break;
      case "Outside":p(58,-49);break;
      case "BoltRadius":p(-58,16);break;
      case "BoltDia":p(39,53);break;
      case "CavityLength":p(0,-43);break;
      case "CavityWidth":p(55,0);break;
      case "CavityDepth":t(-57,0);break;
      case "JournalDia":p(-38,39);break;
      case "ShoulderDia":p(-38,-39);break;
      case "CollarDia":p(38,39);break;
      case "Overall":t(57,0);break;
      case "ShoulderReach":t(42,16);break;
      case "CollarLength":t(28,34);break;
      default: throw new InvalidOperationException("unmapped dimension "+n);
    }
 }
 static void Inspect156(string name,bool resave){
    var file=Path.ChangeExtension(path,".SLDDRW");var doc=Open(file,3);string refname=null;
    try{
      var dr=(IDrawingDoc)doc;Check(doc.ForceRebuild3(false),"sheet re-open");CheckSettings(doc);
      var prop=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
      Check((prop[4]!=0)==first,"projection convention");var views=Views(dr).ToArray();Check(views.Length==5,"lost view");
      var cut=(IDrSection)views[4].GetSection();
      if(job.family=="adapter"){
         var coords=(double[])cut.GetLineInfo();
         var target=D("py")*.0005;
         if(resave && Math.Abs(coords[1]-target)>1e-8){
           Log("realign through pitch from "+coords[1]+" to "+target);
           for(int k=1;k<coords.Length;k+=3)coords[k]=target;
           Check(cut.SetLineInfo(coords),"update cut position");Check(doc.EditRebuild3()&&doc.ForceRebuild3(false),"cut rebuild");
           views=Views(dr).ToArray();
           cut=(IDrSection)views[4].GetSection();
           Log("line moved "+String.Join(",",(double[])cut.GetLineInfo()));
         }
      }
      Check(cut!=null&&!cut.GetDisplayOnlySurfaceCut()&&!cut.GetPartialSection(),"full section");
      double yy=job.family=="adapter"?D("py")*.0005:0;
      var line=(double[])cut.GetLineInfo();
      for(int k=1;k<line.Length;k+=3)Near(line[k]*1000,yy*1000,"section elevation");
      var rows=new List<object>();var bounds=new List<double[]>();
      foreach(var v in views){
        var model=(IModelDoc2)v.ReferencedDocument;
        Check(model!=null&&String.Equals(model.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"linked part");
        refname=model.GetTitle();
        double[] rect=(double[])v.GetOutline();
        Log("view: "+String.Join(",",rect)+" mode="+v.GetDisplayMode2());
        Check(rect[0]>0&&rect[1]>0&&rect[2]<prop[5]&&rect[3]<prop[6],"outside sheet");
        foreach(var b in bounds)Check(b[2]<rect[0]||b[0]>rect[2]||b[3]<rect[1]||b[1]>rect[3],"view overlap");
        bounds.Add(rect);
        var marks=new List<object>();var list=new List<object>();
        for(var cm=(ICenterMark)v.GetFirstCenterMark2();cm!=null;cm=cm.GetNext()){
          Check(marks.Count<64,"unexpected mark loop");
          Log("mark style "+cm.Style+" group "+cm.GroupCount+" size="+cm.Size+" vis="+cm.GetAnnotation().Visible+" pos="+String.Join(",",(double[])cm.GetPosition(0)));
          marks.Add(new {members=cm.GroupCount,style=cm.Style,size=cm.Size,position=cm.GetPosition(0),lines=cm.ShowLines,visible=cm.GetAnnotation().Visible,detached=cm.HasDetachCenterMark()});
        }
        foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
           var an=(IAnnotation)dd.GetAnnotation();var d=(IDimension)dd.GetDimension2(0);
           if(an.Visible==3){Check(d.Name=="RecessX"||d.Name=="RecessY","unexpected hidden dimension");continue;}
           Check(an.Visible==1&&!an.IsDangling()&&!dd.GetOverride()&&dd.ShowDimensionValue,"override/visibility "+d.Name);
           int actualUnit=dd.GetUseDocUnits()?doc.Extension.GetUserPreferenceInteger(47,0):dd.GetUnits();
           Check(actualUnit==(us?3:0),"units overridden "+d.Name);
           var key=String.Join("@",d.FullName.Split('@').Take(2));
           var actual=(IDimension)model.Parameter(key);
           Check(actual!=null && !dd.IsReferenceDim() && dims.ContainsKey(key),"not linked "+key);
           var trueValue=(double[])actual.GetSystemValue3(3,new[]{v.ReferencedConfiguration});
           Check(trueValue!=null&&trueValue.Length==1,"configuration value");
           Near(trueValue[0]*1000,dims[key],"actual model "+key);
           var display=(IDisplayData)an.GetDisplayData();
           string[] txt=Enumerable.Range(0,display.GetTextCount()).Select(k=>display.GetTextAtIndex(k)).ToArray();
           Log("dim "+d.FullName+" v"+an.Visible+" "+d.SystemValue+" "+String.Join(" | ",txt)+" pos="+String.Join(",",(double[])an.GetPosition()));
           list.Add(new {id=d.FullName,unitCode=actualUnit,linkedMM=trueValue[0]*1000,mm=d.SystemValue*1000,position=an.GetPosition(),prefix=dd.GetText(1),visible=an.Visible,manual=dd.GetOverride(),dangling=an.IsDangling(),txt=txt});
        }
        var sec=(IDrSection)v.GetSection();
        object section=null;
        if(sec!=null) {
           Log("post section "+sec.GetLabel()+" line "+String.Join(",",(double[])sec.GetLineInfo())+" arrow "+String.Join(",",(double[])sec.GetArrowInfo()));
           section=new {label=sec.GetLabel(),line=sec.GetLineInfo(),arrows=sec.GetArrowInfo(),surfaceOnly=sec.GetDisplayOnlySurfaceCut(),partial=sec.GetPartialSection(),reversed=sec.GetReversedCutDirection(),hatches=v.GetFaceHatchCount()};
        }
        rows.Add(new {section=section,view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=rect,mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,position=(double[])v.Position,configuration=v.ReferencedConfiguration,dimensions=list,marks=marks});
      }
      Record(resave?"resave":"views",new {part=Path.GetFileName(path),job.projection,job.profile,unit=reg.unit,properties=prop,views=rows});
      if(resave){Resave(doc);return;}
      m=(IModelDoc2)views[0].ReferencedDocument;Verify();
      Save(m,Path.Combine(home,name+".step"));Save(doc,Path.Combine(home,name+".dxf"));Save(doc,Path.Combine(home,name+".pdf"));
    }finally{Close(doc);if(refname!=null&&app.GetDocumentCount()>0)app.CloseDoc(refname);}
 }
}
