using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void Extents(IBody2 body,params double[] target){
    for(int i=0;i<6;i++){
       int j=i/2,dir=i%2==0?-1:1;double x,y,z;
       Check(body.GetExtremePoint(j==0?dir:0,j==1?dir:0,j==2?dir:0,out x,out y,out z),"bounds");
       Near((new[]{x,y,z})[j]*1000,target[i],"bound "+i);
    }
 }
 static void Geo(IModelDoc2 doc,double[] q,bool edit,int sks){
    var b=Solid(doc);int fc=b.GetFaceCount();
    double v=0,err=0;int testCount=0;
    var cyl=new Dictionary<IFace2,double[]>();
    foreach(IFace2 f in (object[])b.GetFaces()){
       var s=(ISurface)f.GetSurface();if(s.IsCylinder())cyl.Add(f,(double[])s.CylinderParams);
    }
    Action<int,double,double,double,double,double> hole=(axis,x,second,d,lo,hi)=>{
       var f=cyl.Where(o=>Math.Abs(o.Value[axis+3])>.999999&&Math.Abs(o.Value[0]*1000-x)<1e-4&&
            Math.Abs(o.Value[axis==2?1:2]*1000-second)<1e-4&&Math.Abs(o.Value[6]*2000-d)<1e-4).Select(o=>o.Key).SingleOrDefault();
       Check(f!=null,"cylinder "+d+" at "+x+" "+second);
       var zs=new List<double>();
       foreach(IEdge e in (object[])f.GetEdges()){
          var c=(ICurve)e.GetCurve();if(c.IsCircle())zs.Add(((double[])c.CircleParams)[axis]*1000);
       }
       Near(zs.Min(),lo,"cylinder start "+d);Near(zs.Max(),hi,"cylinder end "+d);
       testCount++;
    };
    Func<double,double,double> C=(d,h)=>Math.PI*d*d*h/4;
    double a=q[0],w=q[1],t=q[2];
    switch(kind){
       case "Shaft":
          Near(fc,8,"faces");Extents(b,-q[4]/2,q[4]/2,-q[4]/2,q[4]/2,0,w);
          hole(2,0,0,a,q[3],w);hole(2,0,0,t,q[5],q[3]);hole(2,0,0,q[4],0,q[5]);hole(2,0,0,q[6],0,w);
          v=C(a,w-q[3])+C(t,q[3]-q[5])+C(q[4],q[5])-C(q[6],w);break;
       case "Flange":
          Near(fc,12,"faces");Extents(b,-a/2,a/2,-a/2,a/2,0,q[3]);
          hole(2,0,0,a,0,w);hole(2,0,0,t,w,q[3]);hole(2,0,0,q[4],0,q[3]);
          for(int i=0;i<6;i++)hole(2,q[5]*Math.Sin(i*Math.PI/3),q[5]*Math.Cos(i*Math.PI/3),q[6],0,w);
          v=C(a,w)+C(t,q[3]-w)-C(q[4],q[3])-6*C(q[6],w);break;
       case "Gear":
          Near(fc,147,"faces");hole(2,0,0,t,0,w);
          Near(cyl.Values.Count(r=>Math.Abs(r[6]*2000-a)<.0001),24,"tip lands");
          Near(cyl.Values.Count(r=>Math.Abs(r[6]*1000-q[3])<.0001),24,"root spaces");
          err=Flanks(b);
          double alpha=Math.PI/9,rb=36*Math.Cos(alpha),half=Math.PI/48+Math.Tan(alpha)-alpha,u=Math.Sqrt(39*39/(rb*rb)-1);
          double area=Math.PI*q[3]*q[3]+24*((39*39-q[3]*q[3])*half-rb*rb*(2*u*u*u/3-(u*u+1)*Math.Atan(u)+u));
          v=area*w-C(t,w);break;
       case "Bearing":
          Near(fc,18,"faces");Extents(b,-a/2,a/2,-t/2,q[5]+q[3]/2,-w/2,w/2);
          hole(2,0,q[5],q[7],-q[6]/2,q[6]/2);
          foreach(int i in new[]{-1,1})foreach(int j in new[]{-1,1})hole(1,i*q[8]/2,j*q[9]/2,q[10],-t/2,t/2);
          v=a*w*t+q[3]*q[4]*(q[5]-t/2)+C(q[3],q[6]-q[4]/2)-C(q[7],q[6])-4*C(q[10],t);break;
       case "Case":
          Near(fc,16,"faces");Extents(b,-a/2,a/2,-w/2,w/2,-t,0);
          hole(2,0,0,q[6],-t,-q[5]);
          foreach(int i in new[]{-1,1})foreach(int j in new[]{-1,1})hole(2,i*q[7]/2,j*q[8]/2,q[9],-t,0);
          v=a*w*t-q[3]*q[4]*q[5]-C(q[6],t-q[5])-4*C(q[9],t);break;
    }
    double actual=doc.Extension.CreateMassProperty().Volume*1e9;
    if(kind=="Gear"){
       int status=0;
       var accurate=(double[])doc.Extension.GetMassProperties2(2,out status,false);
       Log("integration "+status+" "+String.Join(",",accurate.Take(6)));
       Check(status==0,"integration");actual=accurate[3]*1e9;
    }
    Near(actual,v,"volume",kind=="Gear"?.1:.001);
    Log("GEOMETRY|"+id+"|"+(edit?"edited":"original")+"|"+sks+"|"+fc+"|"+testCount+"|"+v+"|"+actual+"|"+err+"|"+String.Join(",",pp.Select(p=>p.path+"="+p.Value(edit))));
 }

}
