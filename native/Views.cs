using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static IEnumerable<IView> Views(IDrawingDoc dr){
    var head=(IView)dr.GetFirstView();for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView())yield return v;
 }
 static void Settings(IModelDoc2 doc){
    var ext=doc.Extension;
    ext.SetUserPreferenceInteger(13,0,reg.@enum);ext.SetUserPreferenceInteger(263,0,us?3:5);
    ext.SetUserPreferenceInteger(49,0,us?4:2);ext.SetUserPreferenceInteger(24,0,us?4:2);
    var cp=ext.get_CustomPropertyManager("");
    cp.Add3("MI_Profile",30,job.profile,2);cp.Add3("MI_Standard",30,reg.swBase,2);
    cp.Add3("MI_Projection",30,job.projection,2);cp.Add3("MI_Requirement",30,job.sourceHash,2);
 }
 static void CheckSettings(IModelDoc2 doc){
    var ext=doc.Extension;
    Near(ext.GetUserPreferenceInteger(13,0),reg.@enum,"base standard");
    Near(ext.GetUserPreferenceInteger(263,0),us?3:5,"unit system");Near(ext.GetUserPreferenceInteger(47,0),us?3:0,"linear units");
    string raw,res;bool yes,link;
    foreach(var pair in new[]{new[]{"MI_Profile",job.profile},new[]{"MI_Projection",job.projection},new[]{"MI_Requirement",job.sourceHash}}){
      ext.get_CustomPropertyManager("").Get6(pair[0],false,out raw,out res,out yes,out link);Check(raw==pair[1],"property "+pair[0]);
    }
 }
 static void VerifyMoved(string input,string cards,string copy){
    var jobs=json.Deserialize<Job[]>(File.ReadAllText(input));
    var regions=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(cards));
    foreach(var j in jobs){
       Check(System.Text.RegularExpressions.Regex.IsMatch(j.id,"^[A-Za-z][A-Za-z0-9_-]{0,19}$"),"identifier");
       job=j;reg=regions[j.profile];us=reg.unit=="in";first=job.projection=="first";kind=j.family=="tray"?"Case":j.family;
       for(int i=0;i<j.states.Length;i++){
          var name=j.id+(i==0?"_A":"_B");var origin=Path.GetFullPath(Path.Combine(copy,name));
          home=Path.Combine(outdir,name);Directory.CreateDirectory(home);
          state=j.states[i];Plan();path=Path.Combine(origin,name+".SLDPRT");
          app.SetCurrentWorkingDirectory(origin);InspectSheet(name,origin);
          Check(app.GetDocumentCount()==0,"remaining files");Log("MOVED "+name);
       }
    }
 }
 static double Scale(){
    var q=state.box;
    double factor=Math.Min(1,Math.Min(163/Math.Max(q[0],q[2]),112/Math.Max(q[1],q[2])));
    return new double[]{1,.8,.6666666666666666,.5,.4,.3333333333333333,.25,.2,.1,.05,.02,.01}.First(a=>a<=factor+.000001);
 }
 static void DrawSheet(string name){
    string[] titles=(string[])m.GetModelViewNames();
    double W=us?.4318:.42,H=us?.2794:.297;
    int paper=us?2:8;
    var doc=New("gb_a3.drwdot",paper,W,H);
    try{
       var dr=(IDrawingDoc)doc;var sh=(ISheet)dr.GetCurrentSheet();
       dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",W,H,"Default",true,0,0,0,0,1,1);
       Settings(doc);Check(first?dr.Create1stAngleViews2(path):dr.Create3rdAngleViews2(path),"orthographic views");
       doc.ForceRebuild3(false);int i=0;double y=first?H*.74:H*.26;
       foreach(var v in Views(dr)){
          v.UseSheetScale=0;v.ScaleDecimal=Scale();v.SetDisplayMode3(false,1,false,true);
          v.Position=new double[]{i==2?W*.75:W*.25,i==1?H-y:y};i++;
       }
       Check(i==3,"three views");
       var iso=dr.CreateDrawViewFromModelView3(path,titles[7],W*.75,H-y,0);
       Check(iso!=null,"isometric");iso.UseSheetScale=0;iso.ScaleDecimal=Scale()*.65;iso.SetDisplayMode3(false,2,false,true);
       dr.ActivateView("");doc.ClearSelection2(true);Check(doc.ForceRebuild3(false),"drawing rebuild");
       doc.ViewZoomtofit2(); Save(doc,Path.Combine(home,name+".SLDDRW"));
    }finally{Close(doc);}
 }
 static void InspectSheet(string name,string source=null){
    var file=Path.Combine(source??home,name+".SLDDRW");
    var doc=Open(file,3);string refname=null;
    try{
      var dr=(IDrawingDoc)doc;Check(doc.ForceRebuild3(false),"sheet re-open");CheckSettings(doc);
      var prop=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
      Check((prop[4]!=0)==first,"projection convention");var views=Views(dr).ToArray();Check(views.Length==4,"lost view");
      var rows=new List<object>();var bounds=new List<double[]>();
      foreach(var v in views){
        var model=(IModelDoc2)v.ReferencedDocument;
        Check(model!=null&&String.Equals(model.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"linked part");
        refname=model.GetTitle();
        double[] rect=(double[])v.GetOutline();
        Log("view: "+String.Join(",",rect)+" mode="+v.GetDisplayMode2());
        Check(rect[0]>0&&rect[1]>0&&rect[2]<prop[5]&&rect[3]<prop[6],"outside sheet");
        foreach(var b in bounds)Check(b[2]<rect[0]||b[0]>rect[2]||b[1]>rect[3]||b[3]<rect[1],"view overlap");
        bounds.Add(rect);
        rows.Add(new {view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=rect,mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,position=(double[])v.Position,configuration=v.ReferencedConfiguration});
      }
      double[] front=(double[])views[0].Position,top=(double[])views[1].Position,side=(double[])views[2].Position;
      Near(front[0],top[0],"front alignment");Near(front[1],side[1],"side alignment");
      Check((front[1]>top[1])==first&&front[0]<side[0],"view placement");
      Record("views",new {part=Path.GetFileName(path),job.projection,job.profile,unit=reg.unit,properties=prop,views=rows});
      if(source==null){Save(doc,Path.Combine(home,name+".dxf"));Save(doc,Path.Combine(home,name+".pdf"));}
      else {m=(IModelDoc2)views[0].ReferencedDocument;Verify();}
    }finally{Close(doc);if(refname!=null&&app.GetDocumentCount()>0)app.CloseDoc(refname);}
 }
}
