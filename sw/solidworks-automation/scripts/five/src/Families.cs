using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static string kind;
 static string[] types={"Bearing","Shaft","Flange","Gear","Case"};
 static void Build(){
    Start();
    switch(kind){
       case "Shaft":
          Round("Journal","JournalDia",28,"Overall",156);
          Round("Shoulder","BodyDia",42,"BodyReach",110);
          Round("Collar","CollarDia",56,"CollarLength",28);
          Round("OilPassage","Bore",14);break;
       case "Flange":
          Round("Disc","OuterDia",144,"Thickness",16);
          Round("Hub","HubDia",76,"Reach",34);
          Round("Passage","Bore",42);
          var seed=Round("Bolt","BoltDia",12,null,10,1,56,"BoltRadius",us?"6X ":"6-");
          Pattern(seed,42,6,"BoltCircle");break;
       case "Gear":
          Round("Blank","Outside",78,"FaceWidth",24);
          Round("Passage","Bore",24);
          Gear();break;
       case "Bearing":
          Begin(1);Rect(156,60,"FootLength","FootWidth");End("Foot","FootThick",16,false,6);
          Begin(1);Rect(80,34,"WebWidth","WebDepth");End("Web","AxisHeight",64);
          Seat();
          Begin(1);Rect(126,32,"PitchX","PitchZ",10);End("FeetHoles",null,10,true,9);break;
       case "Case":
          Begin();Rect(168,112,"Length","Width");End("Envelope","Height",68);
          Begin();Rect(140,84,"PocketX","PocketY");End("Pocket","PocketDepth",56,true);
          Round("BottomPort","PortDia",42);
          Begin();Rect(154,98,"PitchX","PitchY",6);End("RimHoles",null,10,true,1);break;
    }
    m.ClearSelection2(true);Check(m.ForceRebuild3(false),"rebuild");
    m.ShowNamedView2("",7);m.ViewZoomtofit2();
    var mp=(IMassProperty2)m.Extension.CreateMassProperty2();mp.AccuracyLevel=2;mp.Recalculate();
    Log("high="+mp.Volume*1e9);Log("volume="+m.Extension.CreateMassProperty().Volume*1e9+" faces="+Solid(m).GetFaceCount());
    Log("tree "+String.Join(" ",Tree(m).SkipWhile(f=>f.GetTypeName2()!="ProfileFeature").Select(f=>f.Name+"/"+f.GetTypeName2())));
 }

}
