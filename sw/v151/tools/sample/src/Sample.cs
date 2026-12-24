using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static string kind="Pilot";static IModelDoc2 m;
 static IEnumerable<IFeature> Tree(IModelDoc2 doc){
    for(var f=(IFeature)doc.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature())yield return f;
 }
 static string Label(bool cn,int r){return r==0?"阶梯式导向框":"中心窗口     /     四孔定位";}
 static IModelDoc2 New(string t,int size=0,double w=0,double h=0){
    string p=Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.CommonApplicationData),@"SOLIDWORKS\SOLIDWORKS 2025\templates",t);
    Check(File.Exists(p),"missing template");
    var doc=(IModelDoc2)app.NewDocument(p,size,w,h);Check(doc!=null,"template failed");return doc;
 }
 static void Place(IDisplayDimension d,string name,double x,double y,double sx,double ty){
   var a=(IAnnotation)d.GetAnnotation();
   var map=new Dictionary<string,double[]>{
    {"框架长度",new double[]{126,263}},{"框架宽度",new double[]{35,183}},
    {"凸台长度",new double[]{126,124}},{"凸台宽度",new double[]{208,183}},
    {"通窗长度",new double[]{126,133}},{"通窗宽度",new double[]{73,183}},
    {"安装孔距",new double[]{126,247}},{"安装排距",new double[]{49,183}},
    {"MountDia",new double[]{227,243}},{"底板厚度",new double[]{205,77}},
    {"凸台总高",new double[]{216,61}}
   };
   if(map.ContainsKey(name)){var p=map[name];Check(a.SetPosition2(p[0]/1000,p[1]/1000,0),"dimension "+name);}
 }
 static void Execute(string[] args){
   bool oldDimension=app.GetUserPreferenceToggle(10),oldScale=app.GetUserPreferenceToggle(86);
   try{
     app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
     first=true;us=false;code="CN-M";std=7;standard="GB";W=.420;H=.297;
     part=Path.Combine(outdir,"导向框.SLDPRT");sheet=Path.ChangeExtension(part,".SLDDRW");
     m=New("gb_part.prtdot");string title=m.GetTitle();
     try{
       Settings(m);Start();
       Begin();Rect(130,84,"框架长度","框架宽度");End("基体","底板厚度",16);
       Begin();Rect(92,54,"凸台长度","凸台宽度");End("上台阶","凸台总高",42);
       Begin();Rect(48,28,"通窗长度","通窗宽度");End("方形通窗",null,10,true,1);
       Begin();Rect(108,64,"安装孔距","安装排距",10);End("安装通孔",null,10,true,1);
       Check(m.ForceRebuild3(false),"rebuild");m.ShowNamedView2("",7);m.ViewZoomtofit2();
       Save(m,part);title=m.GetTitle();Draw();
     }finally{if(app.GetDocumentCount()>0)app.CloseDoc(title);}
   }finally{
     app.SetUserPreferenceToggle(10,oldDimension);
     app.SetUserPreferenceToggle(86,oldScale);
   }
 }
}
