using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void Gear(){
    Begin();
    double alpha=Math.PI/9,rb=36*Math.Cos(alpha),a=Math.PI/48-Math.Tan(alpha)+alpha;
    string rad=rb.ToString("F12"),u="(t+"+a.ToString("F12")+")";
    string x=rad+"*(cos"+u+"+t*sin"+u+")",y=rad+"*(sin"+u+"-t*cos"+u+")";
    var s=sm.CreateEquationSpline2(x,y,"","0.0001","0.66",false,0,0,0,true,true);
    Check(s!=null,"equation "+x+" "+y);
    var other=sm.CreateEquationSpline2(x,"-1*"+y,"","0.0001","0.66",false,0,0,0,true,true);
    Check(other!=null,"lower curve");
    Log("splineStatus "+sk.GetConstrainedStatus());
    Rel(s,null,"FIXED");Rel(other,null,"FIXED");
    Log("anchorStatus "+sk.GetConstrainedStatus());
    var up=((object[])s.GetPoints2()).Cast<ISketchPoint>().ToArray();
    var down=((object[])other.GetPoints2()).Cast<ISketchPoint>().ToArray();
    double rx=.03225*Math.Cos(a),ry=.03225*Math.Sin(a);
    sm.AddToDB=true;
    var arc=(ISketchArc)sm.CreateArc(0,0,0,rx,-ry,0,rx,ry,0,1);
    sm.AddToDB=false;
    Rel(arc.GetCenterPoint2(),op,"COINCIDENT");
    Dim("RootRadius",arc,19,13);
    Join(up[1],down[1],false);
    Join(up[0],(ISketchPoint)arc.GetEndPoint2(),true);
    Join(down[0],(ISketchPoint)arc.GetStartPoint2(),true);
    var seed=End("ToothSpace",null,10,true,1);
    Pattern(seed,24,24,"Teeth24");
    m.ForceRebuild3(false);
 }
 static double Flanks(IBody2 b){
    double alpha=Math.PI/9,rb=36*Math.Cos(alpha),a=Math.PI/48-Math.Tan(alpha)+alpha;
    int n=0;double err=0;
    foreach(IEdge e in (object[])b.GetEdges()){
       var c=(ICurve)e.GetCurve();if(c.IsCircle()||c.IsLine())continue;
       var pp=(double[])e.GetCurveParams2();
       for(int i=0;i<=24;i++){
         double[] v=(double[])c.Evaluate2(pp[6]+(pp[7]-pp[6])*i/24,0);
         double r=Math.Sqrt(v[0]*v[0]+v[1]*v[1])*1000;
         double t=Math.Sqrt(Math.Max(0,r*r/(rb*rb)-1));
         double angle=Math.Abs(Math.IEEERemainder(Math.Atan2(v[1],v[0]),Math.PI/12));
         err=Math.Max(err,r*Math.Abs(angle-(a+t-Math.Atan(t))));

       }
       n++;
    }
    Log("flankEdges="+n+" max="+err);Check(n==96&&err<.001,"involute sample");return err;
 }
 static void Join(ISketchPoint p,ISketchPoint q,bool radial){
    sm.AddToDB=true;
    var line=(ISketchLine)sm.CreateLine(p.X,p.Y,0,q.X,q.Y,0);sm.AddToDB=false;
    Rel(p,line.GetStartPoint2(),"COINCIDENT");Rel(q,line.GetEndPoint2(),"COINCIDENT");
    if(radial)Rel(op,line,"COINCIDENT");
 }

}
