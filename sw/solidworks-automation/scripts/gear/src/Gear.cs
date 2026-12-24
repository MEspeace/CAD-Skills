using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {


 static ISketchPoint[] Curve(string x,string y,int sign){
    Log("curve "+x+" | "+y);
    sm.AddToDB=true;var s=sm.CreateEquationSpline2(x,(sign<0?"-1*(":"(")+y+")","","0","1",false,0,0,0,true,true);
    sm.AddToDB=false;Check(s!=null,"spline");
    Rel(s,null,"FIXED");var pts=((object[])s.GetPoints2()).Cast<ISketchPoint>().ToArray();
    foreach(var p in pts)Log("pt "+p.X+","+p.Y);
    return pts;
 }
 static void Gear(){
    Begin();
    string u="\"U@Q\"",phi="((\"StartT@Q\"+t*(\"Sweep@Q\"-\"StartT@Q\"))/"+u+")";
    string ang="("+phi+"+\"Phase@Q\"/"+u+")",rb="\"Rb@Q\"";
    string x=rb+"*(cos"+ang+"+"+phi+"*sin"+ang+")",y=rb+"*(sin"+ang+"-"+phi+"*cos"+ang+")";
    var up=Curve(x,y,1);var down=Curve(x,y,-1);
    string g="(t*\"G@Q\"/"+u+")",r="\"Pitch@Q\"",d="\"D@Q\"",k="\"K@Q\"",b="\"B@Q\"";
    string theta="(("+b+"-"+d+"*tan"+g+")/"+r+")",xx="("+r+"-"+d+"-"+k+"*cos"+g+")",yy="("+d+"*tan"+g+"+"+k+"*sin"+g+")";
    string tx=xx+"*cos"+theta+"-"+yy+"*sin"+theta,ty=xx+"*sin"+theta+"+"+yy+"*cos"+theta;
    var top=Curve(tx,ty,1);var bot=Curve(tx,ty,-1);
    sm.AddToDB=true;
    var arc=(ISketchArc)sm.CreateArc(0,0,0,bot[0].X,bot[0].Y,0,top[0].X,top[0].Y,0,1);
    sm.AddToDB=false;Check(arc!=null,"root arc");
    Rel(bot[0],arc.GetStartPoint2(),"COINCIDENT");Rel(top[0],arc.GetEndPoint2(),"COINCIDENT");
    Rel(arc.GetCenterPoint2(),op,"VERTICALPOINTS2D");
    Join(up[1],down[1],false);
    var seed=End("ToothSpace",null,10,true,1);Pattern(seed,78,24,"TeethArray");m.ForceRebuild3(false);
 }

 // The two endpoint sets at the common tangent are paired by axial end, tooth gap and side.
 static double Flanks(IBody2 b, Spec spec,int samples){
    int fillets=0,flanks=0;double maxFlank=0,maxFillet=0,joinPos=0,rootPos=0,joinAngle=0,rootAngle=0,tanJump=0,gap=0;
    var ends=new Dictionary<string,double[]>();
    var matched=new HashSet<string>();double pitch=2*Math.PI/spec.z;
    foreach(IEdge e in (object[])b.GetEdges()){
       var c=(ICurve)e.GetCurve();if(c.IsCircle()||c.IsLine())continue;
       var pp=(double[])e.GetCurveParams2();
       double r0=1000*Math.Sqrt(pp[0]*pp[0]+pp[1]*pp[1]),r1=1000*Math.Sqrt(pp[3]*pp[3]+pp[4]*pp[4]);
       double q0=((double[])c.GetClosestPointOn(pp[0],pp[1],pp[2]))[3],q1=((double[])c.GetClosestPointOn(pp[3],pp[4],pp[5]))[3];
       if(fillets+flanks<1)Log("edge "+String.Join(",",pp.Take(8))+" --> "+q0+","+q1+" radii "+r0+","+r1);
       bool isTip=Math.Max(r0,r1)>(spec.JoinR+spec.Tip)/2;
       if(isTip)flanks++;else fillets++;
       for(int i=0;i<samples;i++){
         double[] v=(double[])c.Evaluate2(q0+(q1-q0)*i/(samples-1),1);
         double r=Math.Sqrt(v[0]*v[0]+v[1]*v[1])*1000;
         double bearing=Math.Atan2(v[1],v[0]),phi=Math.IEEERemainder(bearing,pitch);
         double angle=Math.Abs(phi),theta=bearing-phi;
         int sign=Math.Sign(phi);
         if(isTip)maxFlank=Math.Max(maxFlank,r*Math.Abs(angle-spec.Inv(r)));
         else maxFillet=Math.Max(maxFillet,r*Math.Abs(angle-spec.Fillet(r)));
         if(i>0&&i<samples-1)continue;
         double tangent=Math.Atan2(v[4],v[3]);
         if(!isTip&&r<(spec.Root+spec.JoinR)/2){
            rootPos=Math.Max(rootPos,Math.Abs(r-spec.Root));
            rootAngle=Math.Max(rootAngle,Math.Abs(Math.IEEERemainder(tangent-bearing-Math.PI/2,Math.PI)));
         }else if(isTip&&r>(spec.JoinR+spec.Tip)/2)Near(r,spec.Tip,"tip",.001);
         else{
             var key=(v[2]>.012?"H":"L")+(((int)Math.Round(theta/pitch)+spec.z)%spec.z)+"_"+sign;
             double jet=theta+sign*(spec.Start+spec.Gap);
             joinAngle=Math.Max(joinAngle,Math.Abs(Math.IEEERemainder(tangent-jet,Math.PI)));
             joinPos=Math.Max(joinPos,Math.Abs(r-spec.JoinR));
             if(ends.ContainsKey(key)){
                var a=ends[key];Check(matched.Add(key)&&((a[3]>0)!=isTip),"common tangent pair "+key);
                tanJump=Math.Max(tanJump,Math.Abs(Math.IEEERemainder(a[2]-tangent,Math.PI)));
                gap=Math.Max(gap,1000*Math.Sqrt(Math.Pow(v[0]-a[0],2)+Math.Pow(v[1]-a[1],2)));
             }else ends[key]=new[]{v[0],v[1],tangent,isTip?1:-1};
         }
       }
    }
    string row=String.Join("|",new object[]{flanks,fillets,matched.Count,maxFlank,maxFillet,gap,joinPos,rootPos,joinAngle*180/Math.PI,rootAngle*180/Math.PI,tanJump*180/Math.PI});
    Log("PROFILE|"+row);
    Check(flanks==4*spec.z&&fillets==flanks&&matched.Count==flanks,"edge count");
    Check(maxFlank<.002&&maxFillet<.002&&gap<.001&&joinPos<.001&&rootPos<.001,"profile position");
    Check(Math.Max(tanJump,Math.Max(joinAngle,rootAngle))<Math.PI/180*.5,"tangency");
    return Math.Max(maxFlank,maxFillet);
 }
 static void Join(ISketchPoint p,ISketchPoint q,bool radial){
    sm.AddToDB=true;
    var line=(ISketchLine)sm.CreateLine(p.X,p.Y,0,q.X,q.Y,0);sm.AddToDB=false;
    Rel(p,line.GetStartPoint2(),"COINCIDENT");Rel(q,line.GetEndPoint2(),"COINCIDENT");
    if(radial)Rel(op,line,"COINCIDENT");
 }

}
