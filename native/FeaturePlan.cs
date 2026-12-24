using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 public class State { public Dictionary<string,double> mm{get;set;} public double volume{get;set;} public double[] box{get;set;} }
 public class Job { public string id{get;set;} public string family{get;set;} public string profile{get;set;} public string projection{get;set;} public string sourceHash{get;set;} public State[] states{get;set;} }
 public class Region { public string swBase{get;set;} public string unit{get;set;} public string view{get;set;} public int @enum{get;set;} }
 static JavaScriptSerializer json=new JavaScriptSerializer();
 static string kind;static bool us,first;
 static Job job;static State state;static Region reg;
 static List<string> tree;static Dictionary<string,double> dims;
 static List<string> driven;static string path,home;
 static void Near(double a,double b,string key,double tol=.00002){
    Check(!Double.IsNaN(a)&&Math.Abs(a-b)<=tol,key+" actual "+a+" expected "+b);
 }
 static double D(string key){return state.mm[key];}
 static void Record(string name,object data){
    var file=Path.Combine(home,name+".json");Check(!File.Exists(file),"record exists");
    File.WriteAllText(file,json.Serialize(data),new System.Text.UTF8Encoding(false));
 }
 static void Feature(string id,string dim,string key){
    tree.Add(id+"Sketch");tree.Add(id);if(dim!=null)dims.Add(dim+"@"+id,D(key));
 }
 static void Size(string id,string name,string field){dims.Add(name+"@"+id+"Sketch",D(field));}
 static void Plan(){
    tree=new List<string>();dims=new Dictionary<string,double>();driven=new List<string>();
    if(job.family=="shaft"){
      Feature("Journal","Overall","length");Size("Journal","JournalDia","journal");
      Feature("Shoulder","ShoulderReach","reach");Size("Shoulder","ShoulderDia","shoulder");
      Feature("Collar","CollarLength","stop");Size("Collar","CollarDia","collar");
    }else{
      Feature("Base","Thickness","thick");
      if(job.family=="flange")Size("Base","Outside","outer");
      else{Size("Base","Length","length");Size("Base","Width","width");}
      if(job.family=="tray"){
        Feature("Cavity","CavityDepth","pocket_z");Size("Cavity","CavityLength","pocket_x");Size("Cavity","CavityWidth","pocket_y");
      }else{
        Feature("Hub",null,null);Size("Hub","HubDia","hub");
        dims.Add("TotalDepth@Hub",D("thick")+D("rise"));driven.Add("TotalDepth@Hub");
      }
    }
    Feature("BoreCut",null,null);Size("BoreCut","CentralDia","bore");
    if(job.family=="flange"){
      Feature("BoltCut",null,null);Size("BoltCut","BoltDia","mount");
      dims.Add("BoltRadius@BoltCutSketch",D("pcd")/2);tree.Add("BoltCircle");
    }else if(job.family!="shaft"){
      Feature("MountCut",null,null);Size("MountCut","PitchX","px");Size("MountCut","PitchY","py");Size("MountCut","MountDia","mount");
      if(job.family=="adapter"){
        Feature("Recess","SeatDepth","seat");Size("Recess","RecessX","px");Size("Recess","RecessY","py");Size("Recess","RecessDia","counter");
        driven.Add("RecessX@RecessSketch");driven.Add("RecessY@RecessSketch");
      }
    }
 }
 static string Q(string name){return "\""+name+"\"";}
 static void Link(){
    if(driven.Count==0)return;
    var em=m.GetEquationMgr();Check(em.GetCount()==0&&!em.LinkToFile,"unexpected equations");
    var text=new List<string>();
    text.Add(Q("RiseMM")+" = "+D("rise").ToString("0.########")+"mm");
    text.Add(Q("TotalDepth@Hub")+" = "+Q("Thickness@Base")+" + "+Q("RiseMM"));
    if(job.family=="adapter"){
       text.Add(Q("RecessX@RecessSketch")+" = "+Q("PitchX@MountCutSketch"));
       text.Add(Q("RecessY@RecessSketch")+" = "+Q("PitchY@MountCutSketch"));
    }
    foreach(var t in text)Check(em.Add2(-1,t,true)>=0,"equation "+t);
    em.EvaluateAll();Check(em.GetCount()==text.Count,"equation count");
 }
 static void Make(){
    Start();
    if(job.family=="shaft"){
        Round("Journal","JournalDia",D("journal"),"Overall",D("length"));
        Round("Shoulder","ShoulderDia",D("shoulder"),"ShoulderReach",D("reach"));
        Round("Collar","CollarDia",D("collar"),"CollarLength",D("stop"));
    }else{
        if(job.family=="flange")Round("Base","Outside",D("outer"),"Thickness",D("thick"));
        else{Begin();Rect(D("length"),D("width"),"Length","Width");End("Base","Thickness",D("thick"));}
        if(job.family=="tray"){
            Begin();Rect(D("pocket_x"),D("pocket_y"),"CavityLength","CavityWidth");End("Cavity","CavityDepth",D("pocket_z"),true);
        }else Round("Hub","HubDia",D("hub"),"TotalDepth",D("rise")+D("thick"));
    }
    Round("BoreCut","CentralDia",D("bore"));
    if(job.family=="flange"){
        int count=(int)D("count");
        var seed=Round("BoltCut","BoltDia",D("mount"),null,10,1,D("pcd")/2,"BoltRadius",count+(us?"X ":"-"));
        Pattern(seed,D("bore"),count,"BoltCircle");
    }else if(job.family!="shaft"){
        Begin();Rect(D("px"),D("py"),"PitchX","PitchY",D("mount"));End("MountCut",null,10,true,1);
        if(job.family=="adapter"){
           Begin();Rect(D("px"),D("py"),"RecessX","RecessY",D("counter"),"RecessDia");End("Recess","SeatDepth",D("seat"),true);
        }
    }
    Link();Check(m.ForceRebuild3(false),"model rebuild");m.ShowNamedView2("",7);m.ViewZoomtofit2();
 }
 static void Edit(Dictionary<string,double> before){
    var em=m.GetEquationMgr();
    foreach(var d in dims){
       if(driven.Contains(d.Key)||Math.Abs(before[d.Key]-d.Value)<1e-8)continue;
       var x=(IDimension)m.Parameter(d.Key);Check(x!=null&&!x.ReadOnly&&x.SetSystemValue3(d.Value/1000,1,null)==0,"change "+d.Key);
    }
    if(driven.Count>0){
       if(D("rise")!=job.states[0].mm["rise"]){
          int index=Enumerable.Range(0,em.GetCount()).Single(i=>em.get_GlobalVariable(i)&&em.get_Equation(i).Contains(Q("RiseMM")));
          em.set_Equation(index,Q("RiseMM")+" = "+D("rise").ToString("0.########")+"mm");
       }
       em.EvaluateAll();
    }
    Check(m.ForceRebuild3(false),"rebuild edited");m.ViewZoomtofit2();
 }
 static void Verify(){
    Check(m.ForceRebuild3(false),"reopen rebuild");CheckSettings(m);var part=Solid(m);
    var found=Tree(m).Where(f=>tree.Contains(f.Name)).ToArray();
    Log("features "+String.Join(", ",found.Select(t=>t.Name)));
    Check(found.Select(x=>x.Name).SequenceEqual(tree),"tree order");
    foreach(var f in found){
      bool warn;int err=f.GetErrorCode2(out warn);Check(err==0&&!warn,"feature "+f.Name+" "+err);
      if(f.Name.EndsWith("Sketch"))Check(((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus()==3,"underdefined "+f.Name);
      if(f.Name=="BoltCircle")Check(f.GetTypeName2()=="CirPattern","missing pattern");
    }
    var measured=new Dictionary<string,double>();
    foreach(var d in dims){
      var p=(IDimension)m.Parameter(d.Key);Check(p!=null,d.Key);
      Near(p.SystemValue*1000,d.Value,d.Key);measured.Add(d.Key,p.SystemValue*1000);
    }
    var em=m.GetEquationMgr();Check(em.GetCount()==(driven.Count>0?driven.Count+1:0),"lost equation");
    var eq=Enumerable.Range(0,em.GetCount()).Select(i=>em.get_Equation(i)).ToArray();
    var mass=(IMassProperty2)m.Extension.CreateMassProperty2();mass.AccuracyLevel=2;mass.Recalculate();
    var vol=mass.Volume*1e9;Near(vol,state.volume,"volume",Math.Max(.005,vol*1e-6));
    var bounds=new List<double>();for(int i=0;i<3;i++){
       var vals=new List<double>();
       foreach(var sign in new[]{-1,1}){
          double a,b,c;Check(part.GetExtremePoint(i==0?sign:0,i==1?sign:0,i==2?sign:0,out a,out b,out c),"extreme");
          vals.Add(new[]{a,b,c}[i]*1000);
       }
       Near(vals[1]-vals[0],state.box[i],"size");bounds.AddRange(vals);
    }
    Record("model",new {job.id,job.profile,job.projection,job.sourceHash,unit=reg.unit,features=tree,sketches=tree.Count(x=>x.EndsWith("Sketch")),fullyDefined=true,dimensions=measured,equations=eq,bounds,volume=vol,faces=part.GetFaceCount()});
 }
 static void RunAll(string input,string cards){
    var jobs=json.Deserialize<Job[]>(File.ReadAllText(input));
    var regions=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(cards));
    foreach(Job j in jobs){
      Check(System.Text.RegularExpressions.Regex.IsMatch(j.id,"^[A-Za-z][A-Za-z0-9_-]{0,19}$"),"id");
      job=j;reg=regions[job.profile];us=reg.unit=="in";first=job.projection=="first";kind=job.family=="tray"?"Case":job.family;
      string original=null;Dictionary<string,double> saved=null;
      for(int i=0;i<job.states.Length;i++){
        string name=job.id+(i==0?"_A":"_B");
        home=Path.Combine(outdir,name);Directory.CreateDirectory(home);
        path=Path.Combine(home,name+".SLDPRT");Log("BEGIN "+name);app.SetCurrentWorkingDirectory(home);
        state=job.states[i];Plan();
        if(i==0){
          m=New("gb_part.prtdot");
          try{Make();Settings(m);Save(m,path);}finally{Close(m);}
          original=path;saved=dims;
        }else{
          File.Copy(original,path);m=Open(path,1);
          try{Edit(saved);int e=0,w=0;Check(m.Save3(1,ref e,ref w)&&e==0&&w==0,"edit save "+e+" "+w);}finally{Close(m);}
        }
        m=Open(path,1);
        try{Verify();Save(m,Path.ChangeExtension(path,".step"));DrawSheet(name);}finally{if(app.GetDocumentCount()>0)Close(m);}
        InspectSheet(name);
        Check(app.GetDocumentCount()==0,"remaining docs");Log("VERIFIED "+name);
      }
    }
 }
}
