using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static void Plate159(string key,double x,double y,double height,double bore){
   m=New("gb_part.prtdot");parts.Add(key,m);Start();
   Begin();Rect(x,y,"Length","Width");End("Block","Height",height);
   Begin();Rect(90,60,"PitchX","PitchY",7);End("Pattern",null,10,true,1);
   if(bore>0)Round("Opening","Bore",bore);
   Finish159(key);
 }
 static void Rod159(string key,double od,double id,double length){
   m=New("gb_part.prtdot");parts.Add(key,m);Start();
   Round("Turn","OD",od,"Length",length);
   if(id>0)Round("Opening","Bore",id);
   Finish159(key);
 }
 static void Finish159(string key){
   Settings(m);Force159(m);Solid(m);
   m.ViewZoomtofit2();Save(m,Path.Combine(home,key+".SLDPRT"));
 }
 static IComponent2 Put159(IModelDoc2 root,IModelDoc2 part,double x,double y,double z,int spin=0){
   Activate159(root);
   var a=(IAssemblyDoc)root;
   var component=(IComponent2)a.AddComponent5(part.GetPathName(),0,"",true,part.ConfigurationManager.ActiveConfiguration.Name,0,0,0);
   Check(component!=null,"insert "+part.GetTitle());
   Place159(root,component,x,y,z,spin);
   return component;
 }
 static void Place159(IModelDoc2 root,IComponent2 component,double x,double y,double z,int spin){
   var a=(IAssemblyDoc)root;
   root.ClearSelection2(true);
   if(component.IsFixed()){Check(component.Select4(false,null,false),"select release");a.UnfixComponent();root.ClearSelection2(true);}
   var b=Math.PI*spin/2;var c=Math.Cos(b);var s=Math.Sin(b);
   var data=new double[]{c,s,0,-s,c,0,0,0,1,x/1000,y/1000,z/1000,1,0,0,0};
   component.Transform2=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(data);
   Check(component.Select4(false,null,false),"select fix");a.FixComponent();root.ClearSelection2(true);
   Check(component.IsFixed(),"fixed placement");
 }
 static void Build159(){
   kind="Fixture";Plate159("Bed",130,92,8,24);Plate159("Block",110,78,18,40);
   Plate159("Cover",128,90,10,0);
   Rod159("Bush",39,24.5,18);Rod159("Stem",22,0,26);
   Rod159("Pin",6,0,39);Rod159("Washer",13,6.6,2);
   housing=New("gb_assembly.asmdot");Settings(housing);
   Put159(housing,parts["Bush"],0,0,8);Put159(housing,parts["Stem"],0,0,0);
   Force159(housing);Save(housing,Path.Combine(home,"Cartridge.SLDASM"));
   mechanism=New("gb_assembly.asmdot");Settings(mechanism);
   Put159(mechanism,parts["Bed"],0,0,0);Put159(mechanism,parts["Block"],0,0,8);Put159(mechanism,parts["Cover"],0,0,26);
   Put159(mechanism,housing,0,0,0,1);
   int k=0;
   foreach(int x in new[]{-45,45})foreach(int y in new[]{-30,30}){
      Put159(mechanism,parts["Pin"],x,y,0,k);Put159(mechanism,parts["Washer"],x,y,36,k);k++;
   }
   Force159(mechanism);mechanism.ViewZoomtofit2();Save(mechanism,Path.Combine(home,spec.name+".SLDASM"));
 }
 static void Draw159(){
   var titles=(string[])mechanism.GetModelViewNames();
   double W=us?.4318:.42,H=us?.2794:.297;
   int paper=us?2:8;
   print=New("gb_a3.drwdot",paper,W,H);var dr=(IDrawingDoc)print;var sh=(ISheet)dr.GetCurrentSheet();
   dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",W,H,"Default",true,0,0,0,0,1,1);Settings(print);
   var title=mechanism.GetPathName();
   int i=0;
   foreach(int j in new[]{1,1,7}){
      var v=(IView)dr.CreateDrawViewFromModelView3(title,titles[j],i==0?.122:.324,i==0?.159:i==1?.208:.081,0);
      Check(v!=null,"view");v.UseSheetScale=0;v.ScaleDecimal=i==0?1.5:i==1?1:.82;v.SetDisplayMode3(false,2,false,true);
      i++;
   }
   Force159(print);
   var view=Views(dr).First();print.ClearSelection2(true);
   Check(dr.ActivateView(view.GetName2()),"activate profile");
   ISketchSegment ring;var tool=print.SketchManager;
   tool.AddToDB=true;try{ring=tool.CreateCircleByRadius(0,0,0,.030);}finally{tool.AddToDB=false;}
   Check(ring!=null&&ring.Select4(false,null),"breakout contour");
   bool ok=dr.CreateBreakOutSection(spec.depth/1000);Log("BREAKOUT "+ok+" "+view.GetBreakOutSectionCount());
   dr.ActivateView("");print.ClearSelection2(true);Force159(print);print.ViewZoomtofit2();
   Check(ok&&view.GetBreakOutSectionCount()==1,"missing break-out section");
   foreach(IFaceHatch h in ((object[])view.GetFaceHatches()??new object[0])){
      if(h==null)continue;
      var fc=h.Face;var member=fc==null?null:(IComponent2)((IEntity)fc).GetComponent();
      string owner=member==null?"none":member.Name2;
      Log("hatch "+owner+" "+h.Angle+" "+h.Pattern);
      if(owner.Contains("Bush")){h.UseMaterialHatch=false;h.Angle=Math.PI/2;}
      if(owner.Contains("Stem")){h.UseMaterialHatch=false;h.Angle=Math.PI/6;}
   }
   dr.ActivateView("");print.ClearSelection2(true);
   Note159(.014,H-.008,"SPINDLE CASSETTE     /     "+spec.name,.005);
   Note159(.247,H-.008,spec.profile+"     /     "+(us?"in":"mm")+"     /     "+(first?"FIRST":"THIRD")+" ANGLE",.0032);
   Note159(.025,.250,"01    LOCAL CUT     3:2     /     DEPTH "+Number159(spec.depth),.0038);
   Note159(.259,.152,"02    UNCUT     1:1",.0030);
   Note159(.259,.013,"03    ISOMETRIC     0.82:1",.0030);
   Note159(.025,.067,"13 PART OCCURRENCES     /     2 ASSEMBLY LEVELS",.0032);
   statusNote=Note159(.025,.052,Status159(90),.0034);
   Note159(.025,.033,"UNIT TEST     /     SECTION THROUGH HOUSING, BUSH AND STEM",.0030);
   Note159(.025,.017,"1.5.9     /     DESIGN REVIEW ONLY     /     "+spec.hash.Substring(0,10),.003);
   Force159(print);
   Save(print,Path.Combine(home,spec.name+".SLDDRW"));
 }
 static void Inspect159(){
   var dr=(IDrawingDoc)print;
   var rows=new List<object>();CheckSettings(print);
   Check(Views(dr).Count()==3,"lost view");
   foreach(var v in Views(dr)){
      var link=(IModelDoc2)v.ReferencedDocument;
      Check(link!=null&&String.Equals(link.GetPathName(),mechanism.GetPathName(),StringComparison.OrdinalIgnoreCase),"foreign assembly");
      var depths=new List<double>();
      if(v.GetBreakOutSectionCount()>0){
        foreach(IFeature f in ((object[])v.GetBreakOutSections())){
          Log("cut feature "+f.Name+" "+f.GetTypeName2());
          var b=(IBrokenOutSectionFeatureData)f.GetDefinition();
          depths.Add(b.Depth*1000);Log("cut depth "+b.Depth*1000);
        }
      }
      rows.Add(new{view=v.GetName2(),orientation=v.GetOrientationName(),transform=(double[])v.ModelToViewTransform.ArrayData,outline=(double[])v.GetOutline(),mode=v.GetDisplayMode2(),scale=v.ScaleDecimal,position=(double[])v.Position,configuration=v.ReferencedConfiguration,depths,hatches=v.GetFaceHatchCount()});
   }
   Record("views",new{views=rows,properties=((ISheet)dr.GetCurrentSheet()).GetProperties2()});
   Save(print,Path.Combine(home,"sheet.dxf"));Save(print,Path.Combine(home,"sheet.pdf"));
 }

}
