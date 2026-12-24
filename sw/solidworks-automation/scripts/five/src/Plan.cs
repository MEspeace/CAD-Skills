using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 class Parameter {
   internal string name,path;
   internal double normal,edited;
   internal Parameter(string feature,string label,double a,double b) {name=label;path=label+"@"+feature;normal=a;edited=b;}
   internal double Value(bool edit){return edit?edited:normal;}
 }
 static List<Parameter> pp=new List<Parameter>();
 static List<string> features=new List<string>();
 static void Plan(){
    pp.Clear();features.Clear();
    Action<string,string,double,double> p=(f,n,v,w)=>pp.Add(new Parameter(f,n,v,w));
    Action<string,string,double,double> s=(f,n,v,w)=>p(f+"Sketch",n,v,w);
    switch(kind){
      case "Shaft":
        features.AddRange(new[]{"Journal","Shoulder","Collar","OilPassage"});
        s("Journal","JournalDia",28,30);p("Journal","Overall",156,160);
        s("Shoulder","BodyDia",42,44);p("Shoulder","BodyReach",110,114);
        s("Collar","CollarDia",56,58);p("Collar","CollarLength",28,30);
        s("OilPassage","Bore",14,16);break;
      case "Flange":
        features.AddRange(new[]{"Disc","Hub","Passage","Bolt","BoltCircle"});
        s("Disc","OuterDia",144,148);p("Disc","Thickness",16,18);
        s("Hub","HubDia",76,80);p("Hub","Reach",34,36);
        s("Passage","Bore",42,44);s("Bolt","BoltRadius",56,58);s("Bolt","BoltDia",12,14);break;
      case "Gear":
        features.AddRange(new[]{"Blank","Passage","ToothSpace","Teeth24"});
        s("Blank","Outside",78,78);p("Blank","FaceWidth",24,28);s("Passage","Bore",24,28);
        s("ToothSpace","RootRadius",32.25,32.25);break;
      case "Bearing":
        features.AddRange(new[]{"Foot","Web","Housing","BearingBore","FeetHoles"});
        s("Foot","FootLength",156,160);s("Foot","FootWidth",60,62);p("Foot","FootThick",16,18);
        s("Web","WebWidth",80,82);s("Web","WebDepth",34,36);p("Web","AxisHeight",64,66);
        p("Housing","SeatWidth",48,50);s("BearingBore","SeatDia",52,54);
        s("FeetHoles","PitchX",126,128);s("FeetHoles","PitchZ",32,34);s("FeetHoles","MountDia",10,11);break;
      case "Case":
        features.AddRange(new[]{"Envelope","Pocket","BottomPort","RimHoles"});
        s("Envelope","Length",168,172);s("Envelope","Width",112,116);p("Envelope","Height",68,70);
        s("Pocket","PocketX",140,144);s("Pocket","PocketY",84,88);p("Pocket","PocketDepth",56,58);
        s("BottomPort","PortDia",42,46);
        s("RimHoles","PitchX",154,158);s("RimHoles","PitchY",98,102);s("RimHoles","MountDia",6,7);break;
    }
 }
 static string id;
 static void Drive(IModelDoc2 doc){
    foreach(var p in pp.Where(f=>f.normal!=f.edited)){
       var d=(IDimension)doc.Parameter(p.path);Check(d!=null&&!d.ReadOnly,"not editable "+p.path);
       Check(d.SetSystemValue3(p.edited/1000,1,null)==0,"set "+p.path);
    }
    Check(doc.ForceRebuild3(false),"edit rebuild");
 }
 static void Near(double a,double b,string field,double eps=.00002){Check(Math.Abs(a-b)<=eps,field+" got "+a+" expected "+b);}
 static void CheckSettings(IModelDoc2 doc){
    var ext=doc.Extension;Near(ext.GetUserPreferenceInteger(13,0),std,"standard");
    Near(ext.GetUserPreferenceInteger(263,0),us?3:5,"system");Near(ext.GetUserPreferenceInteger(47,0),us?3:0,"unit");
    string raw,r;bool yes,link;ext.get_CustomPropertyManager("").Get6("MI_Profile",false,out raw,out r,out yes,out link);Check(raw==code,"edition");
 }
 static void Verify(IModelDoc2 doc,bool edit){
    Check(doc.ForceRebuild3(false),"rebuild after open");
    CheckSettings(doc);
    var tree=Tree(doc).SkipWhile(f=>f.GetTypeName2()!="ProfileFeature").ToArray();
    var checks=features.SelectMany(f=>f=="BoltCircle"||f=="Teeth24"?new[]{f}:new[]{f+"Sketch",f}).ToArray();
    Check(tree.Where(f=>checks.Contains(f.Name)).Select(f=>f.Name).SequenceEqual(checks),"feature tree");
    int sketches=0;
    foreach(var f in tree.Where(f=>checks.Contains(f.Name))){
       bool warning;int e=f.GetErrorCode2(out warning);Check(e==0&&!warning,f.Name+" feature error="+e);
       if(f.Name.EndsWith("Sketch")){
          var sk=(ISketch)f.GetSpecificFeature2();Near(sk.GetConstrainedStatus(),3,"constraint "+f.Name);sketches++;
       }else if(f.Name=="Teeth24"||f.Name=="BoltCircle")Check(f.GetTypeName2()=="CirPattern","native array");
    }
    foreach(var p in pp)Near(((IDimension)doc.Parameter(p.path)).SystemValue*1000,p.Value(edit),p.path);
    var values=pp.Select(p=>p.Value(edit)).ToArray();
    Geo(doc,values,edit,sketches);
 }

}
