using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 class Spec {
    public readonly double mm,deg;
    public readonly int z;
    public Spec(double module,int count,double pressure){mm=module;z=count;deg=pressure;}
    public double Alpha {get{return deg*Math.PI/180;}}
    public double Mid {get{return .5*mm*z;}}
    public double Tip {get{return Mid+mm;}}
    public double Root {get{return Mid-1.25*mm;}}
    public double Base {get{return Mid*Math.Cos(Alpha);}}
    public double Gap {get{return Math.PI/(2*z)-Math.Tan(Alpha)+Alpha;}}

    public double D {get{return .95*mm;}}
    public double K {get{return .30*mm;}}
    public double B {get{return mm*Math.PI/4-D*Math.Tan(Alpha)-K/Math.Cos(Alpha);}}
    public double G {get{return Math.PI/2-Alpha;}}
    public double Start {get{return Math.Tan(Alpha)-(D+K*Math.Sin(Alpha))/(Mid*Math.Sin(Alpha)*Math.Cos(Alpha));}}
    public double JoinR {get{return Base*Math.Sqrt(1+Start*Start);}}
    public double XY(double ang,bool phase){
       double x=Mid-D-K*Math.Cos(ang),y=D*Math.Tan(ang)+K*Math.Sin(ang);
       return phase?(B-D*Math.Tan(ang))/Mid+Math.Atan2(y,x):Math.Sqrt(x*x+y*y);
    }
    public double Tangent(double beta){return Math.PI/2-beta+(B-D*Math.Tan(beta))/Mid;}
    public double Fillet(double r){
       double a=0,b=G;
       for(int i=0;i<42;i++){double q=(a+b)/2;if(XY(q,false)<r)a=q;else b=q;}
       return XY((a+b)/2,true);
    }
    public double Inv(double r){
       double t=Math.Sqrt(Math.Max(0,r*r/(Base*Base)-1));
       return Gap+t-Math.Atan(t);
    }
    public double Volume{
       get{
         double area=Math.PI*(Root*Root-144),rad=Root,angle=B/Mid;
         for(int i=1;i<=16000;i++){
           bool fillet=i<=8000;
           double beta=G*i/8000,r=fillet?XY(beta,false):JoinR+(Tip-JoinR)*(i-8000)/8000;
           double q=fillet?XY(beta,true):Inv(r);
           area+=(Math.PI-z*(angle+q)*.5)*(r*r-rad*rad);rad=r;angle=q;
         }
         return area*24;
       }
    }
    public override string ToString(){return mm+" / "+z+" / "+deg;}
 }
 static Spec source=new Spec(3,24,20),target=new Spec(2.5,28,22.5);
 static void Near(double a,double b,string field,double eps=.00002){Check(Math.Abs(a-b)<=eps,field+" got "+a+" expected "+b);}

}
