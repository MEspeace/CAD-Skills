using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static string Label(bool cn,int row){
    var labels=new[]{
      new[]{"阶梯空心轴","Stepped shaft","同轴通孔","AXIAL THROUGH BORE"},
      new[]{"带颈法兰","Hub flange","六孔均布","6 HOLES   /   EQUAL SPACING"},
      new[]{"直齿圆柱齿轮","Spur gear","模数 3   /   24 齿   /   20°","m 3 mm    /    24 TEETH    /    20°"},
      new[]{"整体式轴承座","Bearing pedestal","底座四孔对称","4 MOUNTING HOLES   /   SYMMETRIC"},
      new[]{"开口箱体","Open housing","口沿四孔对称","4 RIM HOLES   /   SYMMETRIC"}};
    return labels[Array.IndexOf(new[]{"Shaft","Flange","Gear","Bearing","Case"},kind)][row*2+(cn?0:1)];
 }
 static void Place(IDisplayDimension dd,string n,double x,double y,double sx,double ty){
    var ann=(IAnnotation)dd.GetAnnotation();
    Action<double,double> p=(a,b)=>{ann.SetPosition2(a/1000,b/1000,0);};
    x*=1000;y*=1000;ty*=1000;
    double dir=first?1:-1;
    switch(kind){
       case "Shaft":
         switch(n){
           case "Bore":p(x-35,y+dir*22);break;
           case "JournalDia":p(x+20,y+dir*36);break;
           case "BodyDia":p(x+42,y+dir*12);break;
           case "CollarDia":p(x-34,y-dir*28);break;
           case "Overall":p(150,ty);break;
           case "BodyReach":p(129,ty+23);break;
           case "CollarLength":p(108,ty+64);break;
         }break;
       case "Flange":
         switch(n){
           case "Bore":p(x+38,y-15);break;
           case "OuterDia":p(x+73,y+59);break;
           case "HubDia":p(x-47,y-70);break;
           case "BoltRadius":p(24,y+28);break;
           case "BoltDia":p(x+33,y+84);break;
           case "Thickness":p(202,ty+9*dir);break;
           case "Reach":p(222,ty);break;
         }break;
       case "Gear":
         switch(n){
           case "Outside":p(x+51,y+44);break;
           case "RootRadius":p(x+67,y-16);break;
           case "Bore":p(x-50,y+23);break;
           case "FaceWidth":p(177,ty);break;
         }break;
       case "Bearing":
         switch(n){
           case "WebWidth":p(x,ty+dir*9);break;
           case "FootThick":p(209,y-48);break;
           case "AxisHeight":p(65,y-16);break;
           case "SeatDia":p(x-51,y+42);break;
           
           case "FootLength":p(x,ty-dir*44);break;
           case "FootWidth":p(23,ty);break;
           case "WebDepth":p(x+94,ty);break;
           case "SeatWidth":p(265,ty);break;
           case "PitchX":p(x,ty+dir*43);break;
           case "PitchZ":p(x-52,ty);break;
           case "MountDia":p(x+105,ty+42);break;
         }break;
       case "Case":
         switch(n){
           case "Length":p(x,y+dir*82);break;
           case "Width":p(20,y);break;
           case "PocketX":p(x,y-dir*65);break;
           case "PocketY":p(80,y);break;
           case "PitchX":p(x,y+dir*68);break;
           case "PitchY":p(us?40:34,y);break;
           case "MountDia":p(x+112,y+74);break;
           case "PortDia":p(x+42,y+20);break;
           case "Height":p(258,ty);break;
           case "PocketDepth":p(237,ty-dir*6);break;
         }break;
    }
 }

}
