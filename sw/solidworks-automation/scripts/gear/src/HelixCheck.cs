using System;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 // Angle of a point measured from the centre line of its nearest tooth space at that height.
 static double FromGap(Helix g,double x,double y,double z){
    return Math.IEEERemainder(Math.Atan2(y,x)-g.Twist*z*1000/g.width,2*Math.PI/g.z);
 }
 static void MeasureHelical(Helix g,string stage){
    Check(m.ForceRebuild3(false),"rebuild "+stage);
    var eq=m.GetEquationMgr();var want=Inputs(g);
    for(int i=0;i<want.Length;i++)Near(eq.get_Value(i),want[i],helixInputs[i],1e-9);
    int errors=0,open=0;
    foreach(var f in Tree(m)){
       bool warning;int e=f.GetErrorCode2(out warning);
       if(e!=0||warning){errors++;Log("feature "+f.Name+" error="+e+" warning="+warning);}
       if(f.GetTypeName2()=="ProfileFeature"&&((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus()!=3){open++;Log("sketch "+f.Name+" not fully defined");}
    }
    Check(errors==0&&open==0,"features "+errors+" sketches "+open);
    var b=Solid(m);Near(b.GetFaceCount(),6*g.z+3,"faces");
    int tips=0,holes=0;double dTip=0;
    foreach(IFace2 f in (object[])b.GetFaces()){
       var s=(ISurface)f.GetSurface();if(!s.IsCylinder())continue;
       var c=(double[])s.CylinderParams;double d=c[6]*2000;
       Check(Math.Abs(c[0])+Math.Abs(c[1])<1e-9&&Math.Abs(Math.Abs(c[5])-1)<1e-9,"axis");
       if(Math.Abs(d-2*g.Tip)<1e-4){tips++;dTip=d;}
       else if(Math.Abs(d-2*g.Root)>1e-4){Near(d,g.bore,"bore",1e-4);holes++;}
    }
    Near(holes,1,"holes");Near(tips,g.z,"tips");
    var ends=((object[])b.GetFaces()).Cast<IFace2>().Select(f=>(ISurface)f.GetSurface()).Where(s=>s.IsPlane()).Select(s=>(double[])s.PlaneParams).ToArray();
    Check(ends.Length==2&&ends.All(p=>Math.Abs(Math.Abs(p[2])-1)<1e-12),"two flat ends");
    Near(ends.Min(p=>p[5])*1000,0,"bottom",1e-6);Near(ends.Max(p=>p[5])*1000,g.width,"top",1e-6);

    // Actual edge points on both end faces, and the actual run of each tip corner along the width.
    double low=0,high=0,turnMin=1e9,turnMax=-1e9,run=0;int nLow=0,nHigh=0,corners=0;
    foreach(IEdge e in (object[])b.GetEdges()){
       var c=(ICurve)e.GetCurve();if(c.IsCircle())continue;
       var pp=(double[])e.GetCurveParams2();
       double q0=((double[])c.GetClosestPointOn(pp[0],pp[1],pp[2]))[3],q1=((double[])c.GetClosestPointOn(pp[3],pp[4],pp[5]))[3];
       bool end=Math.Abs(pp[2]-pp[5])<1e-9;
       double r=1000*Math.Sqrt(pp[0]*pp[0]+pp[1]*pp[1]);
       if(!end&&Math.Abs(r-g.Tip)>1e-3)continue;
       // The root arc of a twisted cut may come back as a spline edge.
       bool rootEdge=end&&Math.Max(Math.Abs(r-g.Root),Math.Abs(1000*Math.Sqrt(pp[3]*pp[3]+pp[4]*pp[4])-g.Root))<.002;
       double a0=Math.Atan2(pp[1],pp[0]),last=0;
       for(int i=0;i<=12;i++){
          var v=(double[])c.Evaluate2(q0+(q1-q0)*i/12,0);r=1000*Math.Sqrt(v[0]*v[0]+v[1]*v[1]);
          if(end){
             double dev=rootEdge?Math.Abs(r-g.Root):r*Math.Abs(Math.Abs(FromGap(g,v[0],v[1],v[2]))-g.Half(r));
             if(v[2]*1000<g.width/2)low=Math.Max(low,dev);else high=Math.Max(high,dev);
          }else{
             last+=Math.IEEERemainder(Math.Atan2(v[1],v[0])-a0-last,2*Math.PI);
             run=Math.Max(run,r*Math.Abs(last-g.Twist*(v[2]-pp[2])*1000/g.width));
          }
       }
       if(rootEdge)continue;
       if(end){if(pp[2]*1000<g.width/2)nLow++;else nHigh++;}
       else{
          if(corners++==0){
             var v=(pp[2]<pp[5]?pp.Take(6):pp.Skip(3).Take(3).Concat(pp.Take(3))).Select(q=>(q*1000).ToString("F4"));
             Log("CORNER|bottom x,y,z then top x,y,z|"+String.Join(",",v));
          }
          last*=Math.Sign(pp[5]-pp[2])*180/Math.PI;turnMin=Math.Min(turnMin,last);turnMax=Math.Max(turnMax,last);
       }
    }
    Near(nLow,4*g.z,"profile edges at z=0");Near(nHigh,4*g.z,"profile edges at the far face");Near(corners,2*g.z,"tip corners");

    double rootMin=1e9,rootMax=0;
    // Between the ends (the twisted root is a spline face, so it is sampled too): distance from exact points to the nearest tooth face.
    var faces=((object[])b.GetFaces()).Cast<IFace2>().Where(f=>{var s=(ISurface)f.GetSurface();return !s.IsPlane()&&(!s.IsCylinder()||Math.Abs(((double[])s.CylinderParams)[6]*1000-g.Root)<1e-4);})
       .Select(f=>new{f,box=(double[])f.GetBox()}).ToArray();
    var inner=new List<string>();double mid=0;
    foreach(double part in new[]{0,.25,.5,.75,1}){
       double worst=0,z=g.width*part;
       for(int k=0;k<g.z;k+=Math.Max(1,g.z/6))foreach(int side in new[]{-1,1})for(int i=0;i<12;i++){
          double r=g.Root+(g.Tip-g.Root)*i/12,t=2*Math.PI*k/g.z+g.Twist*part+(i==0?0:side*g.Half(r));
          double x=r*Math.Cos(t)/1000,y=r*Math.Sin(t)/1000,best=1,near=0;
          foreach(var f in faces){
             if(x<f.box[0]-1e-3||x>f.box[3]+1e-3||y<f.box[1]-1e-3||y>f.box[4]+1e-3)continue;
             var q=(double[])f.f.GetClosestPointOn(x,y,z/1000);
             double gap=Math.Sqrt(Math.Pow(q[0]-x,2)+Math.Pow(q[1]-y,2)+Math.Pow(q[2]-z/1000,2));
             if(gap<best){best=gap;near=2000*Math.Sqrt(q[0]*q[0]+q[1]*q[1]);}
          }
          worst=Math.Max(worst,best*1000);
          if(i==0){rootMin=Math.Min(rootMin,near);rootMax=Math.Max(rootMax,near);}
       }
       mid=Math.Max(mid,worst);inner.Add(worst.ToString("G4"));
    }
    int status;var mass=(double[])m.Extension.GetMassProperties2(2,out status,false);Check(status==0,"mass properties");
    double volume=mass[3]*1e9,theory=g.Volume,twist=g.Twist*180/Math.PI;
    Log(String.Join("|",new object[]{"HELIX",stage,g,"volume",volume.ToString("F4"),theory.ToString("F4"),"tip",dTip.ToString("F6"),(2*g.Tip).ToString("F6"),"root",rootMin.ToString("F6"),rootMax.ToString("F6"),(2*g.Root).ToString("F6"),
      "twist",turnMin.ToString("F6"),turnMax.ToString("F6"),twist.ToString("F6"),"lead",g.Lead.ToString("F4"),
      "profile z0",low.ToString("G4"),"faces at 0,1/4,1/2,3/4,1",String.Join(",",inner),"far",high.ToString("G4"),"corner run",run.ToString("G4"),"area",(mass[4]*1e6).ToString("F3"),"centroid",String.Join(",",mass.Take(3).Select(v=>(v*1000).ToString("F5")))}));
    // SOLIDWORKS builds a twisted cut from spline faces. A few micrometres are its own approximation.
    double limit=g.helix==0?.002:.01,slip=limit/g.Tip*180/Math.PI;
    Near(dTip,2*g.Tip,"tip",1e-5);Near(rootMin,2*g.Root,"root",limit);Near(rootMax,2*g.Root,"root",limit);
    Check(Math.Max(Math.Max(low,high),Math.Max(mid,run))<limit,"profile position");
    Near(turnMin,twist,"twist",slip);Near(turnMax,twist,"twist",slip);
    Near(volume,theory,"volume",theory*.0001);
    if(g.helix!=0||g.width!=24||g.bore!=24)return;
    // Helix angle 0 must be the existing spur gear: same volume formula, same edge checks.
    var spur=new Spec(g.mm,g.z,g.deg);
    Log("SPUR|volume "+spur.Volume.ToString("F4")+"|profile "+Flanks(b,spur,5).ToString("G4"));
    Near(volume,spur.Volume,"spur volume",spur.Volume*.0001);
 }
}
