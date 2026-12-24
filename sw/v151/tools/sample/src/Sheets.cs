using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static string code,part,sheet,standard;
 static int std;
 static bool first,us;
 static double W,H;
 static void Settings(IModelDoc2 doc){
    var ext=doc.Extension;
    Log("set standard "+ext.SetUserPreferenceInteger(13,0,std)+" unit "+ext.SetUserPreferenceInteger(263,0,us?3:5));
    ext.SetUserPreferenceInteger(49,0,us?4:2);
    ext.SetUserPreferenceInteger(24,0,us?4:2);
    Log("standard "+ext.GetUserPreferenceInteger(13,0)+" system "+ext.GetUserPreferenceInteger(263,0)+" linear "+ext.GetUserPreferenceInteger(47,0));
    var cp=ext.get_CustomPropertyManager("");
    cp.Add3("MI_Profile",30,code,2);cp.Add3("MI_Standard",30,standard,2);
    cp.Add3("MI_Projection",30,first?"First angle":"Third angle",2);
 }
 static IEnumerable<IView> Views(IDrawingDoc dr){
    IView head=(IView)dr.GetFirstView();
    for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView())yield return v;
 }
 static void Note(IModelDoc2 doc,double x,double y,string content,double height){
    doc.ClearSelection2(true);
    var note=(INote)doc.InsertNote(content);Check(note!=null,"note");var an=(IAnnotation)note.GetAnnotation();
    var fmt=(ITextFormat)an.GetTextFormat(0);fmt.TypeFaceName=content.Any(c=>c>255)?"Microsoft YaHei":"Arial";fmt.Bold=height>.005;fmt.CharHeight=height;an.SetTextFormat(0,false,fmt);
    an.SetPosition2(x,y,0);
    doc.ClearSelection2(true);
 }
 static void Draw(){
    var modelViews=(string[])m.GetModelViewNames();Log("model views "+String.Join(",",modelViews));
    int paper=us?2:8;
    var doc=New("gb_a3.drwdot",paper,W,H);
    var dr=(IDrawingDoc)doc;
    try{
       var sh=(ISheet)dr.GetCurrentSheet();
       Log("setup "+dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",W,H,"Default",true,0,0,0,0,1,1));
       Settings(doc);
       Log("props "+String.Join(",",(double[])sh.GetProperties2()));
       bool made=first?dr.Create1stAngleViews2(part):dr.Create3rdAngleViews2(part);
       Check(made,"create views");
       doc.ForceRebuild3(false);
       int vi=0;double fx=.111,fy=first?.181:.110,sx=.244,ty=first?.056:.233,scale=1;
       switch(kind){
          case "Pilot": fx=.126;fy=.183;ty=.063;sx=.259;break;
          case "Shaft": fx=.063;fy=first?.228:.061;ty=first?.104:.184;sx=.202;break;
          case "Bearing": fx=.119;fy=first?.192:.093;ty=first?.065:.217;sx=.255;break;
          case "Gear": fy=first?.182:.106;ty=first?.071:.221;sx=.231;break;
          case "Case": fx=.133;fy=first?.188:.104;ty=first?.066:.222;sx=.261;break;
       }
       foreach(var v in Views(dr)){
          v.Position=new double[]{vi==2?sx:fx,vi==1?ty:fy};vi++;
          Log("view "+v.GetName2()+" "+v.GetOrientationName()+" "+String.Join(",",(double[])v.Position)+" box "+String.Join(",",(double[])v.GetOutline()));
          v.UseSheetScale=1;if(scale!=1)v.ScaleDecimal=scale;v.SetDisplayMode3(false,kind=="Gear"&&vi>1?2:1,false,true);
       }
       doc.ClearSelection2(true);
       doc.ForceRebuild3(false);
       Check(doc.Extension.SelectByID2(Views(dr).First().GetName2(),"DRAWINGVIEW",0,0,0,false,0,null,0),"select view");
       object[] anno=dr.InsertModelAnnotations4(0,32768|524288|8,true,true,true,true,false,false) as object[];
       Log("model dims "+(anno==null?0:anno.Length));
       foreach(var v in Views(dr)){
          var ds=v.GetDisplayDimensions() as object[];
          if(ds==null)continue;
          foreach(IDisplayDimension dd in ds){
             var d=(IDimension)dd.GetDimension2(0);
             Place(dd,d.Name,fx,fy,sx,ty);
             Log("dim "+v.GetName2()+" "+d.Name+" "+String.Join(",",(double[])((IAnnotation)dd.GetAnnotation()).GetPosition()));
          }
       }
       doc.ClearSelection2(true);
       var iso=dr.CreateDrawViewFromModelView3(part,modelViews[7],(W+.294)/2,H/2+.030,0);
       Check(iso!=null,"isometric");
       iso.UseSheetScale=0;iso.ScaleDecimal=kind=="Case"?.3333333333333333:kind=="Gear"?.8:.5;iso.SetDisplayMode3(false,2,false,true);
       Log("iso "+iso.GetOrientationName()+" "+String.Join(",",(double[])iso.GetOutline()));
       dr.ActivateView("");doc.ClearSelection2(true);
       Border(doc);
       doc.ForceRebuild3(false);doc.ViewZoomtofit2();
       Save(doc,sheet);
    }finally{Close(doc);}
 }
 static void Border(IModelDoc2 doc){
    var sk=doc.SketchManager;sk.AddToDB=true;
    Action<double,double,double,double> line=(a,b,c,d)=>{Check(sk.CreateLine(a,b,0,c,d,0)!=null,"frame");};
    try{
      line(.010,.010,W-.010,.010);line(.010,H-.010,W-.010,H-.010);
      line(.010,.010,.010,H-.010);line(W-.010,.010,W-.010,H-.010);
      line(.304,.010,.304,H-.010);line(.304,H-.052,W-.010,H-.052);
      line(.304,.099,W-.010,.099);line(.304,.046,W-.010,.046);
    }finally{sk.AddToDB=false;}
    bool cn=code=="CN-M";
    Note(doc,.312,H-.018,"MECHINK     /     0"+(8),.0033);Note(doc,W-.037,H-.018,code,.0033);
    Note(doc,.312,H-.031,Label(cn,0),.006);
    Note(doc,.312,.111,(cn?"轴测图     /     ":"ISOMETRIC     /     ")+(kind=="Case"?"1:3":kind=="Gear"?"4:5":"1:2"),cn?.005:.003);
    Note(doc,.312,.091,(code=="EN-M"?"EN (ISO)":standard)+"    /    "+(us?"ANSI B":"A3")+"    /    "+(us?"in":"mm"),.0054);
    Note(doc,.312,.076,cn?"第一角投影      /      比例  1:1":(first?"FIRST":"THIRD")+" ANGLE      /      SCALE  1:1",cn?.005:.0035);
    Note(doc,.312,.062,Label(cn,1),cn?.005:.003);
    Note(doc,.312,.038,cn?"设计审阅稿":"DESIGN REVIEW",.0054);
    Note(doc,.312,.023,"SW 2025      /      REV 01      /      SHEET 1 OF 1",.003);
 }
 public class ProfileRow {public string swBase{get;set;} public string unit{get;set;} public string view{get;set;} public int @enum{get;set;}}
}
