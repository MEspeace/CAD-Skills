using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static MathTransform Placed(double turnDeg,double x){
    double a=turnDeg*Math.PI/180,c=Math.Cos(a),s=Math.Sin(a);
    return (MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(new[]{c,s,0,-s,c,0,0,0,1,x/1000,0,0,1,0,0,0});
 }
 // Turn of a component about its own Z axis. Position and tilt must be as designed.
 static double Turned(IComponent2 comp,double x){
    var t=(double[])comp.Transform2.ArrayData;
    Check(Math.Abs(t[9]*1000-x)+Math.Abs(t[10]*1000)+Math.Abs(t[11]*1000)<1e-5&&Math.Abs(t[8]-1)<1e-9,"gear position "+String.Join(",",t));
    return Math.Atan2(t[1],t[0])*180/Math.PI;
 }
 static IFeature[] Datums(IFeature first,Func<IFeature,IFeature> next){
    var all=new List<IFeature>();for(var f=first;f!=null;f=next(f))all.Add(f);
    return all.Where(f=>f.GetTypeName2()=="RefPlane").Take(3).Concat(all.Where(f=>f.Name=="GearAxis")).ToArray();
 }
 // type: 0 coincident, 5 distance, 6 angle, 10 gear. Selection mark 1.
 static IFeature Mate(string name,int type,IFeature a,IFeature b,double value=0,double other=0){
    m.ClearSelection2(true);Check(a.Select2(false,1)&&b.Select2(true,1),"select "+name);int status;
    double d=type==5?value/1000:0,g=type==6?value*Math.PI/180:0;
    var mate=((IAssemblyDoc)m).AddMate5(type,2,false,d,d,d,type==10?value:0,type==10?other:0,g,g,g,false,false,0,out status);
    m.ClearSelection2(true);Check(mate!=null&&status==1,"mate "+name+" status "+status);
    var f=(IFeature)mate;f.Name=name;return f;
 }
 static int Interferences(IComponent2[] comps,MathTransform[] at,out double volume){
    var mgr=((IAssemblyDoc)m).InterferenceDetectionManager;volume=0;
    try{
       mgr.TreatCoincidenceAsInterference=false;mgr.UseTransform=at!=null;
       if(at!=null)Check(mgr.SetComponentsAndTransforms(comps,at)==1,"interference placement");
       int n=mgr.GetInterferenceCount();
       if(n>0)foreach(IInterference i in (object[])mgr.GetInterferences())volume+=i.Volume*1e9;
       return n;
    }finally{mgr.Done();}
 }
 static int Clash(IComponent2[] comps,double a,double b,string label){
    double volume;int n=Interferences(comps,new[]{Placed(a,0),Placed(b,centre)},out volume);
    Log("CLASH|"+label+"|first at "+a.ToString("F4")+"|second at "+b.ToString("F4")+"|count "+n+"|volume "+volume.ToString("F5"));return n;
 }
 static IComponent2[] PairParts(){
    // Component order may change on reopening, so go by file name. The hands differ, so the names do.
    var all=((object[])((IAssemblyDoc)m).GetComponents(true)).Cast<IComponent2>().ToArray();
    Func<Helix,IComponent2> find=g=>all.SingleOrDefault(c=>Path.GetFileNameWithoutExtension(c.GetPathName())==g.Name);
    var comps=new[]{find(helix),find(mate)};
    Check(all.Length==2&&comps.All(c=>c!=null&&!c.IsSuppressed()),"two gears "+String.Join(",",all.Select(c=>c.GetPathName())));return comps;
 }

 static void HelicalPair(string first,string second){
    string file=Path.Combine(outdir,"Pair-Z"+helix.z+"-Z"+mate.z+".SLDASM");
    double theory=helix.Mid+mate.Mid,phase=180-180.0/mate.z,ratio=(double)helix.z/mate.z;
    if(!audit){
       var parts=new[]{Open(first,1),Open(second,1)};
       m=New("gb_assembly.asmdot");var asm=(IAssemblyDoc)m;
       foreach(string p in new[]{first,second})Check(asm.AddComponent5(p,0,"",false,"",0,0,0)!=null,"insert "+p);
       var comps=PairParts();
       foreach(var c in comps.Where(c=>c.IsFixed())){m.ClearSelection2(true);c.Select4(false,null,false);asm.UnfixComponent();}
       // Both parts have a tooth space on +X at z=0. The second gear turns so that a tooth points at it.
       comps[0].Transform2=Placed(0,0);comps[1].Transform2=Placed(phase,centre);m.ForceRebuild3(false);
       var world=Datums((IFeature)m.FirstFeature(),f=>(IFeature)f.GetNextFeature());
       var one=Datums((IFeature)comps[0].FirstFeature(),f=>(IFeature)f.GetNextFeature());
       var two=Datums((IFeature)comps[1].FirstFeature(),f=>(IFeature)f.GetNextFeature());
       Check(world.Length==3&&one.Length==4&&two.Length==4,"datums");
       Mate("Face1",0,one[0],world[0]);Mate("Axis1X",0,one[3],world[2]);Mate("Axis1Y",0,one[3],world[1]);
       Mate("Face2",0,two[0],world[0]);Mate("Axis2Y",0,two[3],world[1]);
       Mate("CentreDistance",5,two[3],world[2],centre);
       Log("before gear mate "+Turned(comps[0],0)+" "+Turned(comps[1],centre));
       Mate("GearRatio",10,one[3],two[3],helix.z,mate.z);
       Check(m.ForceRebuild3(false),"assembly rebuild");
       Near(Turned(comps[0],0),0,"first phase",1e-6);Near(Math.IEEERemainder(Turned(comps[1],centre)-phase,360),0,"second phase",1e-6);
       // Really turn the first gear by a temporary angle mate and read what the gear mate does to the second.
       double volume;
       foreach(double turn in new[]{5.0,2.0}){
          var drive=Mate("Drive",6,one[2],world[2],turn);Check(m.ForceRebuild3(false),"turn");
          double t1=Turned(comps[0],0),t2=Math.IEEERemainder(Turned(comps[1],centre)-phase,360);
          int n=Interferences(comps,null,out volume);
          Log("TURN|first "+t1.ToString("F6")+"|second "+t2.ToString("F6")+"|expected "+(-t1*ratio).ToString("F6")+"|interferences "+n);
          Check(Math.Abs(Math.Abs(t1)-turn)<1e-6&&Math.Abs(t2+t1*ratio)<1e-5&&n==0,"driven turn");
          m.ClearSelection2(true);Check(drive.Select2(false,0)&&m.Extension.DeleteSelection2(0),"remove drive");
       }
       comps[0].Transform2=Placed(0,0);comps[1].Transform2=Placed(phase,centre);Check(m.ForceRebuild3(false),"back to start");
       m.ShowNamedView2("",7);m.ViewZoomtofit2();
       // Parts that changed while mating must be saved too, or the assembly reopens with warning 32.
       foreach(IModelDoc2 d in parts){Log("part "+d.GetTitle()+" dirty="+d.GetSaveFlag());if(d.GetSaveFlag())Commit(d);}
       Save(m,file);
       Log("image "+m.SaveBMP(Path.ChangeExtension(file,".bmp"),1600,1200));
       parts=null;CloseMine(false);
    }
    m=Open(file,2);
    try{
       Check(m.ForceRebuild3(false),"assembly reopen");
       foreach(var f in Tree(m)){bool w;int e=f.GetErrorCode2(out w);Check(e==0&&!w,f.Name+" error "+e);}
       var comps=PairParts();double volume,t0=Turned(comps[0],0),s0=Turned(comps[1],centre),pitch=360.0/helix.z;
       int n=Interferences(comps,null,out volume);
       Log("PAIR|"+helix+"|with teeth="+mate.z+" hand="+mate.hand+"|centre "+centre+"|theory "+theory.ToString("F5")+"|phase "+s0.ToString("F5")+"|interferences "+n);
       Check(n==0,"interference as saved");
       foreach(double turn in new[]{5,-5,pitch/4,pitch/2,pitch*3/4})Check(Clash(comps,t0+turn,s0-turn*ratio,"meshing")==0,"interference after turning");
       // The same test must see a clash when only one gear turns.
       Check(Clash(comps,t0+pitch/8,s0,"control, one gear only")>0,"control found no clash");
    }finally{Close(m);m=null;}
 }
}
