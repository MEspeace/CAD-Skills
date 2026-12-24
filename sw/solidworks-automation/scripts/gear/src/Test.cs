using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {


 static string Label(bool cn,int row){return row==0?(cn?"参数化直齿轮":"Spur gear"):"m  $PRPSHEET:\"ModuleMM\" mm   /   Z  $PRPSHEET:\"ToothCount\"   /   $PRPSHEET:\"PressureDeg\" deg";}
 static void Place(IDisplayDimension dd,string name,double x,double y,double sx,double ty){
   var an=(IAnnotation)dd.GetAnnotation();
   switch(name){
    case "Outside":an.SetPosition2(x+.057,y+.045,0);break;
    case "RootDia":an.SetPosition2(x+.072,y-.016,0);break;
    case "Bore":an.SetPosition2(x-.052,y+.025,0);break;
    case "FaceWidth":an.SetPosition2(.177,ty,0);break;
    default:an.Visible=3;break;
   }
 }
 static void Dump(){
   var e=m.GetEquationMgr();
   Log("EqCount "+e.GetCount()+" angle="+e.AngularEquationUnits+" Auto="+e.AutomaticRebuild+" Solve="+e.AutomaticSolveOrder);
   for(int i=0;i<e.GetCount();i++)Log("Eq"+i+" "+e.get_Equation(i)+" val="+e.get_Value(i)+" status="+e.Status+" global="+e.get_GlobalVariable(i));
   foreach(var f in Tree(m).Where(q=>q.Name.Contains("Sketch")||q.Name=="TeethArray")){
     for(var dd=(IDisplayDimension)f.GetFirstDisplayDimension();dd!=null;dd=(IDisplayDimension)f.GetNextDisplayDimension(dd)){
         var d=(IDimension)dd.GetDimension2(0);Log("READ "+d.FullName+" = "+d.SystemValue);
     }
   }
 }

 static void Add(string name,string expression){
    var eq=m.GetEquationMgr();var st="\""+name+"\" = "+expression.Replace('\'','"');
    int index=eq.Add2(-1,st,true);
    Check(index>=0,"equation "+st); Log(st+" --> "+eq.get_Value(index));
 }
 static void Transfer(string n,double d,double u){
    var c=Circle(0,0,d);Rel(Center(c),op,"COINCIDENT");
    c.ConstructionGeometry=true;Dim(n,c,u,u/3);
 }

 static void Build(){
    Start();m.GetEquationMgr().AngularEquationUnits=1;
    Add("ModuleMM","3");Add("ToothCount","24");Add("PressureDeg","20");
    Add("PitchR","'ModuleMM' * 'ToothCount' / 2");
    Add("Base","'PitchR' * cos('PressureDeg')");
    Add("Outer","'PitchR' + 'ModuleMM'");
    Add("SlotPhase","pi / 2 / 'ToothCount' - tan('PressureDeg') + 'PressureDeg' * pi / 180");
    Add("CurveEnd","sqr((('Outer' + 0.25 * 'ModuleMM') / 'Base') ^ 2 - 1)");
    Add("OffsetD","'ModuleMM' * 0.95");Add("TipRound","'ModuleMM' * 0.3");
    Add("FlatHalf","'ModuleMM' * pi / 4 - 'OffsetD' * tan('PressureDeg') - 'TipRound' / cos('PressureDeg')");
    Add("AngleCap","(90 - 'PressureDeg') * pi / 180");
    Add("CurveStart","tan('PressureDeg') - ('OffsetD' + 'TipRound' * sin('PressureDeg')) / ('Base' * sin('PressureDeg'))");
    Begin();Transfer("U",25.4,-5);
    var keys=new[]{"Rb","Sweep","Phase","StartT","Pitch","D","K","B","G"};
    var values=new[]{"Base","CurveEnd","SlotPhase","CurveStart","PitchR","OffsetD","TipRound","FlatHalf","AngleCap"};
    for(int i=0;i<keys.Length;i++)Transfer(keys[i],5+i*2,25+i*3);
    var sf=(IFeature)sk;m.ClearSelection2(true);sm.InsertSketch(true);sf.Name="Q";m.ClearSelection2(true);sf.Select2(false,0);m.BlankSketch();m.ClearSelection2(true);
    for(int i=0;i<keys.Length;i++)Add(keys[i]+"@Q","'"+values[i]+"' * 'U@Q'"+(i==1||i==2||i==3||i==8?"":" / 25.4"));
    m.ForceRebuild3(false);
    Begin();
    var outer=Circle(0,0,78);Rel(Center(outer),op,"COINCIDENT");Dim("Outside",outer,60,38);
    Transfer("RootDia",64.5,35);
    End("Blank","FaceWidth",24);Add("RootDia@BlankSketch","'ModuleMM' * ('ToothCount' - 2.5) * 'U@Q' / 25.4");
    Add("Outside@BlankSketch","'Outer' * 2 * 'U@Q' / 25.4");
    Gear();
    Add("D1@TeethArray","'ToothCount'");
    Round("Passage","Bore",24);
    Check(m.ForceRebuild3(false),"final rebuild");Dump();
 }
 static void Properties(){
    var cp=m.Extension.get_CustomPropertyManager("");
    foreach(string n in new[]{"ModuleMM","ToothCount","PressureDeg"}){
       var raw="\""+n+"@"+Path.GetFileName(m.GetPathName())+"\"";
       Log("adding "+n+" "+cp.Add3(n,30,raw,2));string q,r;bool known,ln;
       Log("read "+cp.Get6(n,false,out q,out r,out known,out ln)+" "+q+" => "+r+" known="+known);
    }
 }

 static void Commit(IModelDoc2 doc){
    int err=0,warn=0;Check(doc.Save3(1,ref err,ref warn)&&err==0&&warn==0,"save "+err+" / "+warn);
 }
 static void Change(int row,double value){
    string name=new[]{"ModuleMM","ToothCount","PressureDeg"}[row];
    var eq=m.GetEquationMgr();Check(eq.get_Equation(row).StartsWith("\""+name+"\""),"invalid input "+row);
    eq.set_Equation(row,"\""+name+"\" = "+value);eq.EvaluateAll();
    Log("edit ctrlQ "+m.ForceRebuild3(false));
 }
 static string Stem(string folder){
    var path=Path.Combine(outdir,folder,code);if(!audit)Directory.CreateDirectory(path);
    return Path.Combine(path,"Gear-"+code+".SLDPRT");
 }
 static void OnlyDrawing(string folder,Spec spec){
    part=Stem(folder);sheet=Path.ChangeExtension(part,".SLDDRW");
    SheetCheck(spec,folder,false,!audit);
    Check(app.GetDocumentCount()==1,"drawing closed cleanly");
 }
 static void ReleaseModel(string expected){
    var docs=((object[])app.GetDocuments()).Cast<IModelDoc2>().ToArray();
    var selected=docs.SingleOrDefault(d=>String.Equals(d.GetPathName(),expected,StringComparison.OrdinalIgnoreCase));
    if(selected==null)return;
    string current=selected.GetTitle();
    m=null;GC.Collect();GC.WaitForPendingFinalizers();
    Log("closing "+current+" dirty="+selected.GetSaveFlag());
    app.CloseDoc(current);
    Log("closed "+current+" count="+app.GetDocumentCount());
 }
 static void Series(){
    string path=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Master.SLDPRT");
    part=Stem("Original");sheet=Path.ChangeExtension(part,".SLDDRW");
    var original=part;
    if(!audit){
       if(File.Exists(path)){File.Copy(path,part);m=Open(part,1);}
       else{m=New("gb_part.prtdot");Build();m.ShowNamedView2("",7);m.ViewZoomtofit2();Save(m,part);}
       try{
          Settings(m);Check(m.ForceRebuild3(false),"preset");Properties();Commit(m);Draw();
       }finally{if(app.GetDocumentCount()>1)ReleaseModel(part);}
       Check(app.GetDocumentCount()==1,"after model creation");
    }
    OnlyDrawing("Original",source);
    if(!audit){
       part=Stem("Modified");string cp=Path.ChangeExtension(part,".SLDDRW");
       File.Copy(original,part);File.Copy(sheet,cp);sheet=cp;
       Check(app.ReplaceReferencedDocument(sheet,original,part),"new drawing link");
       m=Open(part,1);
       try{
          if(us)Cycles(source,"Start",3);
          Change(2,22.5);Validate(new Spec(3,24,22.5),"PressureOnly",5);
          Change(0,2.5);Validate(new Spec(2.5,24,22.5),"ModuleOnly",5);
          Change(1,28);if(us)Cycles(target,"End",3);Commit(m);
          SheetCheck(target,"Update",true,false);
       }finally{if(app.GetDocumentCount()>1)ReleaseModel(part);}
    }
    OnlyDrawing("Modified",target);
    Log("PASS "+code+" "+DateTime.Now);
 }
 static void Execute(string[] args){
    var keep=New("gb_part.prtdot");Log("Anchor "+keep.GetTitle());
    try{
    var rows=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string,ProfileRow>>(File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"editions.json")));
    Check(args.Skip(1).All(x=>rows.ContainsKey(x)),"invalid preset");
    foreach(var pair in rows){
       if(args.Length>1&&!args.Contains(pair.Key))continue;
       code=pair.Key;Check(System.Text.RegularExpressions.Regex.IsMatch(code,@"^[A-Z]{2,3}-M$"),"profile name");
       var p=pair.Value;std=p.@enum;standard=p.swBase;us=p.unit=="in";first=p.view=="first";W=us?.4318:.42;H=us?.2794:.297;
       Log("START "+code+" "+DateTime.Now);Series();
    }
    }finally{if(app.GetDocumentCount()==1&&((IModelDoc2)app.ActiveDoc).GetTitle()==keep.GetTitle())Close(keep);}
    Check(app.GetDocumentCount()==0,"no documents after job");
 }
}
