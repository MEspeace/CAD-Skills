using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

internal partial class Native {
 static void Label160(double x,double y,string text,double size){
   print.ClearSelection2(true);var note=(INote)print.InsertNote(text);Check(note!=null,"title");
   var a=(IAnnotation)note.GetAnnotation();var f=(ITextFormat)a.GetTextFormat(0);
   f.CharHeight=size;f.Bold=size>.004;f.TypeFaceName="Arial";a.SetTextFormat(0,false,f);
   a.SetPosition2(x,y,0);print.ClearSelection2(true);
 }
 static void Angle160(){
    for(int attempt=0;attempt<4;attempt++){
      var v=Views((IDrawingDoc)print).First();
      var raw=(object[])v.GetFaceHatches()??new object[0];
      int hits=0;
      foreach(var item in raw){
        var hatch=(IFaceHatch)item;if(hatch==null||hatch.Face==null)continue;
        var face=hatch.Face;var b=(double[])face.GetBox();var radius=(b[3]-b[0])*500;
        Log("REGION "+hits+" radius="+radius+" z="+b[2]*1000+".."+b[5]*1000);
        if(Math.Abs(b[5]-b[2])>1e-7)continue;
        // Match the physical planar face, not the position of its COM wrapper.
        double area=face.GetArea()*1e6;
        var candidates=spec.rings.Where(t=>Math.Abs(t.outer-radius)<1e-4 && Math.Abs(Math.PI*(t.outer*t.outer-t.inner*t.inner)-area)<.001).ToList();
        Check(candidates.Count==1,"ambiguous hatch mapping");
        var picked=candidates.Single();
        Log("HATCH "+picked.member+" target="+picked.angle);
        hatch.UseMaterialHatch=false;hatch.Angle=(picked.angle-45)*Math.PI/180.0;
        hits++;
      }
      print.EditRebuild3();print.SetSaveFlag();Resave160(print);
      if(hits==spec.rings.Length)return;
      Force160(print);
    }
    throw new InvalidOperationException("missing section regions");
 }
 static void Make160(){
   var titles=(string[])mechanism.GetModelViewNames();
   double width=us?.4318:.42,height=us?.2794:.297;
   int paper=us?2:8;
   print=New("gb_a3.drwdot",paper,width,height);
   var dr=(IDrawingDoc)print;var sh=(ISheet)dr.GetCurrentSheet();
   dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",width,height,"Default",true,0,0,0,0,1,1);
   Settings(print);int i=0;
   foreach(var j in new[]{1,1,7}){
     var view=(IView)dr.CreateDrawViewFromModelView3(mechanism.GetPathName(),titles[j],i==0?.119:.322,i==0?.146:i==1?.206:.073,0);
     Check(view!=null,"view");view.UseSheetScale=0;view.ScaleDecimal=i==0?18:i==1?10:8;
     view.SetDisplayMode3(false,2,false,true);i++;
   }
   Force160(print);print.ClearSelection2(true);var cut=Views(dr).First();Check(dr.ActivateView(cut.GetName2()),"activate section");
   var tool=print.SketchManager;ISketchSegment profile;tool.AddToDB=true;
   try{profile=tool.CreateCircleByRadius(0,0,0,spec.window/1000);}finally{tool.AddToDB=false;}
   Check(profile!=null&&profile.Select4(false,null),"select section");
   Check(dr.CreateBreakOutSection(spec.depth/1000),"cut");
   dr.ActivateView("");print.ClearSelection2(true);
   Label160(.015,height-.008,"RING SET     /     "+spec.name,.005);
   Label160(.241,height-.008,spec.profile+"     /     "+(us?"in":"mm")+"     /     "+(first?"FIRST":"THIRD")+" ANGLE",.0034);
   Label160(.025,.251,"01    LOCAL CUT     18:1     /     DEPTH "+(us?(spec.depth/25.4).ToString("0.0000"):spec.depth.ToString("0.00")),.0037);
   Label160(.270,.148,"02    FRONT     10:1",.0032);
   Label160(.270,.017,"03    ISOMETRIC     8:1",.0032);
   Label160(.025,.038,"BORE TO OD     /     "+String.Join("    /    ",spec.rings.Select(t=>t.angle.ToString("0")+" deg")),.0032);
   Label160(.025,.022,"1.6.0     /     GEOMETRY REVIEW     /     "+spec.hash.Substring(0,10),.003);
   Force160(print);print.ViewZoomtofit2();Save(print,Path.Combine(home,spec.name+".SLDDRW"));Angle160();
 }
 static void Inspect160(){
   var dr=(IDrawingDoc)print;
   var frames=new List<object>();
   foreach(var v in Views(dr)){
      var target=(IModelDoc2)v.ReferencedDocument;
      Check(target!=null&&String.Equals(target.GetPathName(),mechanism.GetPathName(),StringComparison.OrdinalIgnoreCase),"drawing link");
      double depth=0;
      if(v.GetBreakOutSectionCount()>0){
         var f=(IFeature)((object[])v.GetBreakOutSections())[0];
         depth=((IBrokenOutSectionFeatureData)f.GetDefinition()).Depth*1000;
      }
      frames.Add(new{depth,view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=(double[])v.GetOutline(),mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,configuration=v.ReferencedConfiguration});
   }
   Record("views",new{views=frames,properties=((ISheet)dr.GetCurrentSheet()).GetProperties2()});
   Save(print,Path.Combine(home,"sheet.dxf"));Save(print,Path.Combine(home,"sheet.pdf"));
   Read160();
 }
 static void Read160(){
   var rows=new List<object>();
   foreach(IComponent2 c in (object[])((IAssemblyDoc)mechanism).GetComponents(true)){
      var link=(IModelDoc2)c.GetModelDoc2();
      Check(link!=null&&String.Equals(Path.GetDirectoryName(c.GetPathName()),home,StringComparison.OrdinalIgnoreCase),"member link");
      CheckSettings(link);
      var relations=new List<object>();
      foreach(IMate2 x in (object[])c.GetMates()??new object[0]){
         int n=x.GetMateEntityCount();
         var owners=Enumerable.Range(0,n).Select(k=>x.MateEntity(k).ReferenceComponent.Name2).ToArray();
         relations.Add(new{type=x.Type,owners});
      }
      Log(c.Name2+" fixed "+c.IsFixed()+" state "+c.GetConstrainedStatus()+" mates "+relations.Count);
      rows.Add(new{member=c.Name2,filename=Path.GetFileName(c.GetPathName()),fixedPlacement=c.IsFixed(),status=c.GetConstrainedStatus(),transform=(double[])c.Transform2.ArrayData,relations});
   }
   Record("assembly",rows);
 }
}
