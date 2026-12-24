using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static ISketchManager sm;
 static ISketch sk;
 static ISketchPoint op;
 static IFeature[] planes;
 static void Start(){
    planes=Tree(m).Where(f=>f.GetTypeName2()=="RefPlane").Take(3).ToArray();
    var orig=(ISketch)Tree(m).First(f=>f.GetTypeName2()=="OriginProfileFeature").GetSpecificFeature2();
    op=(ISketchPoint)((object[])orig.GetSketchPoints2())[0];sm=m.SketchManager;
 }
 static void Begin(int plane=0){
    m.ClearSelection2(true);Check(planes[plane].Select2(false,0),"plane");
    sm.InsertSketch(true);sk=(ISketch)m.GetActiveSketch2();Check(sk!=null,"sketch");sm.AddToDB=false;
 }
 static void Pick(object obj,bool add){
    Check(obj is ISketchPoint?((ISketchPoint)obj).Select4(add,null):((ISketchSegment)obj).Select4(add,null),"pick");
 }
 static void Rel(object a,object b,string kind){
    m.ClearSelection2(true);Pick(a,false);if(b!=null)Pick(b,true);m.SketchAddConstraints("sg"+kind);m.ClearSelection2(true);
 }
 static void Dim(string name,object a,double x,double y,object b=null,string multi=null){
    m.ClearSelection2(true);Pick(a,false);if(b!=null)Pick(b,true);
    var dd=(IDisplayDimension)m.AddDimension2(x/1000,y/1000,0);
    Check(dd!=null,"dimension "+name);
    var d=(IDimension)dd.GetDimension2(0);d.Name=name;
    if(multi!=null)dd.SetText(1,multi+"<MOD-DIAM>");
    Log("param "+d.Name+"="+d.SystemValue*1000);
    m.ClearSelection2(true);
 }
 static IFeature End(string feature,string depthName,double h,bool cut=false,int cond=0){
    var sf=(IFeature)sk;
    Log("sk "+feature+" constraint="+sk.GetConstrainedStatus());
    m.ClearSelection2(true);sm.InsertSketch(true);sf.Name=feature+"Sketch";
    m.ClearSelection2(true);Check(sf.Select2(false,0),"select sketch");
    double length=h/1000;
    var fm=m.FeatureManager;
    var f=(IFeature)(cut?fm.FeatureCut4(cond!=9,false,true,cond==9?1:cond,cond==9?1:0,length,length,false,false,false,false,0,0,false,false,false,false,false,true,true,false,false,false,0,0,false,false):
       fm.FeatureExtrusion2(true,false,false,cond,0,length,0,false,false,false,false,0,0,false,false,false,false,true,true,true,0,0,false));
    Check(f!=null,"build "+feature);f.Name=feature;
    if(depthName!=null){
        var d=(IDimension)m.Parameter("D1@"+feature);Check(d!=null,"depth "+feature);d.Name=depthName;
        Log("param "+d.Name+"="+d.SystemValue*1000);
    }
    m.ClearSelection2(true);return f;
 }
 static ISketchSegment Circle(double x,double y,double dia){
    sm.AddToDB=true;var c=(ISketchSegment)sm.CreateCircleByRadius(x/1000,y/1000,0,dia/2000);sm.AddToDB=false;
    Check(c!=null,"circle");return c;
 }
 static ISketchPoint Center(ISketchSegment c){return (ISketchPoint)((ISketchArc)c).GetCenterPoint2();}
 static IFeature Round(string name,string diam,double d,string depth=null,double h=10,int cond=0,double offset=0,string offname=null,string multi=null){
    Begin();
    var c=Circle(0,offset,d);
    if(offset==0)Rel(Center(c),op,"COINCIDENT");
    else{
       Rel(Center(c),op,"VERTICALPOINTS2D");
       Dim(offname,Center(c),-d*.5-16,offset/2,op);
    }
    Dim(diam,c,d*.5+14,offset+d*.35,null,multi);
    return End(name,depth,h,depth==null,depth==null&&cond==0?1:cond);
 }
 static IBody2 Solid(IModelDoc2 doc){
    var bodies=(object[])((IPartDoc)doc).GetBodies2(0,false);
    Check(bodies!=null&&bodies.Length==1,"one body");return (IBody2)bodies[0];
 }
 static void Pattern(IFeature seed,double referenceDia,int count,string name){
    m.ClearSelection2(true);
    var face=((object[])Solid(m).GetFaces()).Cast<IFace2>().First(f=>{
        var s=(ISurface)f.GetSurface();return s.IsCylinder()&&Math.Abs(((double[])s.CylinderParams)[6]*2000-referenceDia)<1e-5;});
    var data=(ISelectData)((ISelectionMgr)m.SelectionManager).CreateSelectData();data.Mark=1;
    Check(((IEntity)face).Select4(false,(SelectData)data),"select axis");Check(seed.Select2(true,4),"select seed");
    var pat=(IFeature)m.FeatureManager.FeatureCircularPattern4(count,2*Math.PI,false,"",true,true,false);
    Check(pat!=null,"circular pattern");pat.Name=name;m.ClearSelection2(true);
 }


}
