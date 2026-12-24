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
       int vi=0;double fy=first?.181:.110;
       foreach(var v in Views(dr)){
          v.Position=new double[]{vi==2?.282:.144,vi==1?(first?.070:.222):fy};vi++;
          Log("view "+v.GetName2()+" "+v.GetOrientationName()+" "+String.Join(",",(double[])v.Position)+" box "+String.Join(",",(double[])v.GetOutline()));
          v.UseSheetScale=1;v.SetDisplayMode3(false,1,false,true);
       }
       doc.ClearSelection2(true);
       doc.ForceRebuild3(false);
       object[] anno=dr.InsertModelAnnotations3(0,32768|524288,true,true,false,false) as object[];
       if(anno==null){
         Log("retry "+doc.Extension.SelectByID2(Views(dr).First().GetName2(),"DRAWINGVIEW",0,0,0,false,0,null,0));
         anno=dr.InsertModelAnnotations4(0,32768|524288|8,true,true,true,true,false,false) as object[];
       }
       Log("model dims "+(anno==null?0:anno.Length));
       foreach(var v in Views(dr)){
          var ds=v.GetDisplayDimensions() as object[];
          if(ds==null)continue;
          foreach(IDisplayDimension dd in ds){
             var d=(IDimension)dd.GetDimension2(0);
             if(d.Name=="HoleDia"){Log("prefix "+dd.GetText(1));((IAnnotation)dd.GetAnnotation()).SetPosition2(.255,fy+.050,0);}
             var a=(IAnnotation)dd.GetAnnotation();
             if(d.Name=="Length")a.SetPosition2(.144,fy+.084,0);
             if(d.Name=="PitchX")a.SetPosition2(.144,fy+.068,0);
             if(d.Name=="Width")a.SetPosition2(.025,fy,0);
             if(d.Name=="PitchY")a.SetPosition2(.040,fy,0);
             Log("dim "+v.GetName2()+" "+d.Name+" "+String.Join(",",(double[])((IAnnotation)dd.GetAnnotation()).GetPosition()));
          }
       }
       doc.ClearSelection2(true);
       var iso=dr.CreateDrawViewFromModelView3(part,modelViews[7],(W+.294)/2,H/2+.030,0);
       Check(iso!=null,"isometric");
       iso.UseSheetScale=0;iso.ScaleDecimal=.5;iso.SetDisplayMode3(false,2,false,true);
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
    Note(doc,.312,H-.018,"MECHINK     /     01",.0033);Note(doc,W-.037,H-.018,code,.0033);
    Note(doc,.312,H-.031,cn?"四孔安装板":"Four-hole plate",.007);
    Note(doc,.312,.111,cn?"轴测图     /     1:2":"ISOMETRIC     /     1:2",cn?.005:.003);
    Note(doc,.312,.091,(code=="EN-M"?"EN (ISO)":standard)+"    /    "+(us?"ANSI B":"A3")+"    /    "+(us?"in":"mm"),.0054);
    Note(doc,.312,.076,cn?"第一角投影      /      比例  1:1":(first?"FIRST":"THIRD")+" ANGLE      /      SCALE  1:1",cn?.005:.0035);
    Note(doc,.312,.062,cn?"四个通孔，孔组相对板中心对称":"4 THROUGH HOLES, CENTERED PATTERN",cn?.005:.003);
    Note(doc,.312,.038,cn?"设计审阅稿":"DESIGN REVIEW",.0054);
    Note(doc,.312,.023,"SW 2025      /      REV 01      /      SHEET 1 OF 1",.003);
 }
 public class ProfileRow {public string swBase{get;set;} public string unit{get;set;} public string view{get;set;} public int @enum{get;set;}}
 static void Execute(string[] args){
    var rows=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string,ProfileRow>>(File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"editions.json")));
    Check(args.Skip(1).All(x=>rows.ContainsKey(x)),"unknown edition");
    Check(rows.Keys.All(x=>System.Text.RegularExpressions.Regex.IsMatch(x,@"^[A-Z]{2,3}-M$")),"bad edition ID");
    foreach(var kv in rows){
    if(args.Length>1&&!args.Skip(1).Contains(kv.Key))continue;
    code=kv.Key;std=kv.Value.@enum;standard=kv.Value.swBase;first=kv.Value.view=="first";us=kv.Value.unit=="in";W=us?.4318:.42;H=us?.2794:.297;
    Log("START "+code);
    part=Path.Combine(outdir,code+".SLDPRT");sheet=Path.ChangeExtension(part,".SLDDRW");
    if(audit){
       ReopenSheet();
       m=Open(part,1);try{VerifyPart(m,original);}finally{Close(m);}
       m=Open(Path.Combine(outdir,"edits",code+"-edited.SLDPRT"),1);try{VerifyPart(m,changed);}finally{Close(m);}
       continue;
    }
    Guard(original);m=New("gb_part.prtdot");try{Settings(m);Build();Save(m,part);}finally{Close(m);}
    m=Open(part,1);VerifyPart(m,original);string title=m.GetTitle();Draw();if(app.GetDocumentCount()>0)app.CloseDoc(title);ReopenSheet();TestCopy();
    }
 }
}
