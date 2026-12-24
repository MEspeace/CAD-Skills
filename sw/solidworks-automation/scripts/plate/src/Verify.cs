using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static readonly string[] names={"Length@BaseProfile","Width@BaseProfile","Thickness@BasePlate","PitchX@HoleLayout","PitchY@HoleLayout","HoleDia@HoleLayout"};
 static readonly double[] original={180,110,12,140,70,12}, changed={200,124,16,156,80,16}, narrow={180,110,15,158,90,14};
 static void Guard(double[] p){
    Check(p.Length==6&&p.All(v=>v>0&&!double.IsInfinity(v))&&p[0]>p[3]+p[5]&&p[1]>p[4]+p[5]&&Math.Min(p[3],p[4])>p[5],"invalid dimensions or intersecting holes");
 }
 static void Drive(IModelDoc2 doc,double[] p){
    Guard(p);
    for(int i=0;i<names.Length;i++)
      Check(((IDimension)doc.Parameter(names[i])).SetSystemValue3(p[i]/1000,1,null)==0,"edit "+names[i]);
    VerifyPart(doc,p);
 }
 static void Near(double x,double expected,string info,double tol=1e-5){
    Check(Math.Abs(x-expected)<=tol,info+" expected "+expected+" got "+x);
 }
 static void VerifySettings(IModelDoc2 doc){
    var ext=doc.Extension;
    Near(ext.GetUserPreferenceInteger(13,0),std,"standard");
    Near(ext.GetUserPreferenceInteger(263,0),us?3:5,"system");
    Near(ext.GetUserPreferenceInteger(47,0),us?3:0,"linear");
    string v,r;bool resolved,linked;
    ext.get_CustomPropertyManager("").Get6("MI_Profile",false,out v,out r,out resolved,out linked);
    Check(v==code,"profile "+v);
 }
 static void VerifyPart(IModelDoc2 doc,double[] p){
    Check(doc.ForceRebuild3(false),"part rebuild");
    VerifySettings(doc);
    string[] features={"BaseProfile","BasePlate","HoleLayout","ThroughHoles"};
    var actual=Tree(doc).Where(f=>features.Contains(f.Name)).ToArray();
    Check(actual.Select(f=>f.Name).SequenceEqual(features),"feature order");
    Check(actual.Select(f=>f.GetTypeName2()).SequenceEqual(new[]{"ProfileFeature","Extrusion","ProfileFeature","ICE"}),"feature types");
    foreach(var f in actual){
       bool warned;
       Check(f.GetErrorCode2(out warned)==0&&!warned,"feature error "+f.Name);
       if(f.GetTypeName2()=="ProfileFeature")Check(((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus()==3,"constraint "+f.Name);
    }
    for(int i=0;i<p.Length;i++)Near(((IDimension)doc.Parameter(names[i])).SystemValue*1000,p[i],names[i]);
    var bodies=(object[])((IPartDoc)doc).GetBodies2(0,false);
    Check(bodies.Length==1,"solid count");var body=(IBody2)bodies[0];Check(body.GetFaceCount()==10,"face count");
    for(int i=0;i<3;i++)foreach(int sign in new[]{1,-1}){
       double x,y,z;Check(body.GetExtremePoint(i==0?sign:0,i==1?sign:0,i==2?sign:0,out x,out y,out z),"extreme");
       Near((new[]{x,y,z})[i]*1000,i==2?(sign==1?p[i]:0):sign*p[i]/2,"limits "+i);
    }
    var keys=new HashSet<string>();
    foreach(IFace2 face in (object[])body.GetFaces()){
       var s=(ISurface)face.GetSurface();if(!s.IsCylinder())continue;
       var a=(double[])s.CylinderParams;
       Near(Math.Abs(a[0])*1000,p[3]/2,"hole x");Near(Math.Abs(a[1])*1000,p[4]/2,"hole y");
       Near(Math.Abs(a[5]),1,"hole axis");Near(a[6]*2000,p[5],"hole dia");
       Check(keys.Add(Math.Sign(a[0])+","+Math.Sign(a[1])),"overlapping hole");
       var ends=new List<double>();
       foreach(IEdge edge in (object[])face.GetEdges()){
          var curve=(ICurve)edge.GetCurve();if(curve.IsCircle())ends.Add(((double[])curve.CircleParams)[2]*1000);
       }
       Near(ends.Min(),0,"through entry");Near(ends.Max(),p[2],"through exit");
    }
    Check(keys.Count==4,"4 through");
    double V=doc.Extension.CreateMassProperty().Volume*1e9;
    Near(V,(p[0]*p[1]-Math.PI*p[5]*p[5])*p[2],"volume",.001);
    Log("PART PASS "+code+" mm="+String.Join(",",p)+" minEdge_mm="+((Math.Min(p[0]-p[3],p[1]-p[4])-p[5])/2)+" fullyDefinedSketches=2 status=3 solids=1 faces=10 through=4 volume_mm3="+V);
 }
 static void TestCopy(){
    string dir=Path.Combine(outdir,"edits");Directory.CreateDirectory(dir);
    string fn=Path.Combine(dir,code+"-edited.SLDPRT");File.Copy(part,fn);
    var doc=Open(fn,1);
    try{
       Drive(doc,narrow);Drive(doc,changed);
       int e=0,w=0;Check(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"save edit "+e+" "+w);
    }finally{Close(doc);}
    doc=Open(fn,1);try{VerifyPart(doc,changed);}finally{Close(doc);}
 }
}
