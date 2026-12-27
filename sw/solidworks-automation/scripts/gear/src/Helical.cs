using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static string mode;
 static Dictionary<string,string> fields;
 static Helix helix,mate;
 static double centre;

 // Runs before the output folder and SOLIDWORKS exist.
 static void ReadHelical(string[] args){
    if(args.Length<2||!args[1].StartsWith("helical"))return;
    mode=args[1];Helix.Need(new[]{"helical","helical-record","helical-pair"}.Contains(mode),"unknown command "+mode);
    fields=Helix.Fields(args.Skip(2).Where(a=>!a.StartsWith("--")),
       mode=="helical-pair"?new[]{"mate_teeth","mate_bore_mm","centre_mm"}:mode=="helical"?new[]{"from"}:new string[0]);
    helix=Helix.Parse(fields);
    if(fields.ContainsKey("from"))Helix.Need(File.Exists(fields["from"]),"no part "+fields["from"]);
    if(mode!="helical-pair")return;
    Helix.Need(helix.helix!=0,"a pair needs a helix angle");
    mate=helix.Mate(fields.ContainsKey("mate_teeth")?Helix.Int(fields,"mate_teeth"):helix.z,
       fields.ContainsKey("mate_bore_mm")?Helix.Num(fields,"mate_bore_mm"):helix.bore);
    // Slightly wider than theory, for backlash. Two decimals.
    double theory=helix.Mid+mate.Mid;
    centre=fields.ContainsKey("centre_mm")?Helix.Num(fields,"centre_mm"):Math.Ceiling((theory+.06*helix.mm)*100-1e-6)/100;
    Helix.Need(centre>theory&&centre<theory+.2*helix.mm,"centre distance must be a little above "+theory);
 }
 static void Records(){
    foreach(var g in new[]{helix,mate}.Where(g=>g!=null)){
       string file=g.WriteRecord(outdir);
       Log(file==null?"no record for helix angle 0":"RECORD "+file);
    }
 }

 static void HelicalRun(){
    var keep=New("gb_part.prtdot");
    try{
       if(mode=="helical")HelicalPart(helix,fields.ContainsKey("from")?fields["from"]:null);
       else{
          var a=HelicalPart(helix,null);var b=HelicalPart(mate,null);
          HelicalPair(a,b);
       }
    }finally{CloseMine(true);}
    Check(app.GetDocumentCount()==0,"no documents after job");
 }
 // Closing an assembly may close its parts too, so titles are read afresh each time.
 static void CloseMine(bool blank){
    m=null;
    while(true){
       var d=((object[])app.GetDocuments()??new object[0]).Cast<IModelDoc2>().OrderByDescending(q=>q.GetType()).FirstOrDefault(q=>q.GetPathName()==""?blank:q.GetPathName().StartsWith(outdir,StringComparison.OrdinalIgnoreCase));
       if(d==null)return;
       int n=app.GetDocumentCount();app.CloseDoc(d.GetTitle());Check(app.GetDocumentCount()<n,"close document");
    }
 }
 static string HelicalPart(Helix g,string from){
    string file=Path.Combine(outdir,g.Name+".SLDPRT");
    if(!audit){
       if(from==null){m=New("gb_part.prtdot");BuildHelical(g);}
       else{File.Copy(from,file);m=Open(file,1);EditHelical(g);}
       MeasureHelical(g,"built");
       if(from==null){m.ShowNamedView2("",7);m.ViewZoomtofit2();Save(m,file);}else Commit(m);
       Close(m);m=null;
    }
    m=Open(file,1);
    try{MeasureHelical(g,"reopened");}finally{Close(m);m=null;}
    return file;
 }
 static readonly string[] helixInputs={"NormalModuleMM","ToothCount","NormalPressureDeg","HelixDeg","FaceWidthMM","BoreMM"};
 static double[] Inputs(Helix g){return new[]{g.mm,g.z,g.deg,g.helix,g.width,g.bore};}
 static void EditHelical(Helix g){
    string raw,hand;bool known;
    m.Extension.get_CustomPropertyManager("").Get5("HelixHand",false,out raw,out hand,out known);
    Check(hand==(g.helix==0?"":g.hand),"hand and helix angle 0 are fixed when the part is built");
    var eq=m.GetEquationMgr();var v=Inputs(g);
    for(int i=0;i<v.Length;i++){
       Check(eq.get_Equation(i).StartsWith("\""+helixInputs[i]+"\""),"invalid input "+i);
       eq.set_Equation(i,"\""+helixInputs[i]+"\" = "+v[i].ToString("R"));
    }
    eq.EvaluateAll();Check(m.ForceRebuild3(false),"rebuild after edit");
 }
 static double[] SketchPoint(double x,double y,double z){
    var p=(IMathPoint)((IMathUtility)app.GetMathUtility()).CreatePoint(new[]{x/1000,y/1000,z/1000});
    return (double[])((IMathPoint)p.MultiplyTransform(sk.ModelToSketchTransform)).ArrayData;
 }

 static void BuildHelical(Helix g){
    Start();m.GetEquationMgr().AngularEquationUnits=1;
    var inputs=Inputs(g);for(int i=0;i<inputs.Length;i++)Add(helixInputs[i],inputs[i].ToString("R"));
    Add("CosHelix","cos('HelixDeg')");
    Add("TanT","tan('NormalPressureDeg') / 'CosHelix'");Add("TransversePressureDeg","atn('TanT')");
    Add("PitchR","'NormalModuleMM' * 'ToothCount' / 2 / 'CosHelix'");
    Add("Base","'PitchR' * cos('TransversePressureDeg')");
    Add("Outer","'PitchR' + 'NormalModuleMM'");
    Add("SlotPhase","pi / 2 / 'ToothCount' - 'TanT' + 'TransversePressureDeg' * pi / 180");
    Add("CurveEnd","sqr((('Outer' + 0.25 * 'NormalModuleMM') / 'Base') ^ 2 - 1)");
    Add("OffsetD","'NormalModuleMM' * 0.95");Add("TipRound","'NormalModuleMM' * 0.3");
    Add("FlatHalf","'NormalModuleMM' * pi / 4 - 'OffsetD' * tan('NormalPressureDeg') - 'TipRound' / cos('NormalPressureDeg')");
    Add("AngleCap","(90 - 'NormalPressureDeg') * pi / 180");
    Add("CurveStart","'TanT' - ('OffsetD' + 'TipRound' * sin('NormalPressureDeg')) / ('Base' * sin('TransversePressureDeg'))");
    Begin();Transfer("U",25.4,-5);
    var keys=new[]{"Rb","Sweep","Phase","StartT","Pitch","D","K","B","G","Cb"};
    var values=new[]{"Base","CurveEnd","SlotPhase","CurveStart","PitchR","OffsetD","TipRound","FlatHalf","AngleCap","CosHelix"};
    var ratios=new[]{"Sweep","Phase","StartT","G","Cb"};
    for(int i=0;i<keys.Length;i++)Transfer(keys[i],5+i*2,25+i*3);
    var sf=(IFeature)sk;m.ClearSelection2(true);sm.InsertSketch(true);sf.Name="Q";m.ClearSelection2(true);sf.Select2(false,0);m.BlankSketch();m.ClearSelection2(true);
    for(int i=0;i<keys.Length;i++)Add(keys[i]+"@Q","'"+values[i]+"' * 'U@Q'"+(ratios.Contains(keys[i])?"":" / 25.4"));
    m.ForceRebuild3(false);
    Begin();
    var outer=Circle(0,0,2*g.Tip);Rel(Center(outer),op,"COINCIDENT");Dim("Outside",outer,g.Tip*1.5,g.Tip);
    Transfer("RootDia",2*g.Root,g.Tip*.9);
    End("Blank","FaceWidth",g.width);
    Add("RootDia@BlankSketch","('PitchR' - 1.25 * 'NormalModuleMM') * 2 * 'U@Q' / 25.4");
    Add("Outside@BlankSketch","'Outer' * 2 * 'U@Q' / 25.4");
    Add("FaceWidth@Blank","'FaceWidthMM' * 'U@Q' / 25.4");
    m.ForceRebuild3(false);
    var seed=ToothSpace(g);
    Pattern(seed,2*g.Tip,g.z,"TeethArray");
    Add("D1@TeethArray","'ToothCount'");
    Round("Passage","Bore",g.bore);
    Add("Bore@PassageSketch","'BoreMM' * 'U@Q' / 25.4");
    Check(m.ForceRebuild3(false),"final rebuild");
    // Named axis for mates.
    m.ClearSelection2(true);
    var hole=((object[])Solid(m).GetFaces()).Cast<IFace2>().First(f=>{var s=(ISurface)f.GetSurface();return s.IsCylinder()&&Math.Abs(((double[])s.CylinderParams)[6]*2000-g.bore)<1e-5;});
    Check(((IEntity)hole).Select4(false,null)&&m.InsertAxis2(true),"gear axis");
    Tree(m).Last(f=>f.GetTypeName2()=="RefAxis").Name="GearAxis";m.ClearSelection2(true);
    var cp=m.Extension.get_CustomPropertyManager("");
    if(g.helix!=0)cp.Add3("HelixHand",30,g.hand,2);
    Dump();
 }
 // Transverse profile at z=0. Same curves as Gear(), with the rack tip stretched by 1/Cb along the pitch line.
 static IFeature ToothSpace(Helix g){
    IFeature path=null;
    if(g.helix!=0){
       Begin(2);
       double[] p0=SketchPoint(0,0,0),p1=SketchPoint(0,0,g.width);
       sm.AddToDB=true;var axis=(ISketchLine)sm.CreateLine(p0[0],p0[1],0,p1[0],p1[1],0);sm.AddToDB=false;Check(axis!=null,"path");
       Rel(axis.GetStartPoint2(),op,"COINCIDENT");Rel(axis,null,Math.Abs(p1[0]-p0[0])>Math.Abs(p1[1]-p0[1])?"HORIZONTAL2D":"VERTICAL2D");
       Dim("PathLength",axis,(p0[0]+p1[0])*500+8,(p0[1]+p1[1])*500+8);
       path=(IFeature)sk;m.ClearSelection2(true);sm.InsertSketch(true);path.Name="TwistPath";m.ClearSelection2(true);
       Add("PathLength@TwistPath","'FaceWidthMM' * 'U@Q' / 25.4");
    }
    Begin();
    string u="\"U@Q\"",phi="((\"StartT@Q\"+t*(\"Sweep@Q\"-\"StartT@Q\"))/"+u+")";
    string ang="("+phi+"+\"Phase@Q\"/"+u+")",rb="\"Rb@Q\"";
    string x=rb+"*(cos"+ang+"+"+phi+"*sin"+ang+")",y=rb+"*(sin"+ang+"-"+phi+"*cos"+ang+")";
    var up=Curve(x,y,1);var down=Curve(x,y,-1);
    string a="(t*\"G@Q\"/"+u+")",r="\"Pitch@Q\"",cb="(\"Cb@Q\"/"+u+")",h="(\"D@Q\"+\"K@Q\"*cos"+a+")";
    string xx="("+r+"-"+h+")",yy="("+h+"*"+cb+"*tan"+a+")",theta="(((\"B@Q\"+\"K@Q\"*sin"+a+")/"+cb+"-"+yy+")/"+r+")";
    string tx=xx+"*cos"+theta+"-"+yy+"*sin"+theta,ty=xx+"*sin"+theta+"+"+yy+"*cos"+theta;
    var top=Curve(tx,ty,1);var bot=Curve(tx,ty,-1);
    sm.AddToDB=true;
    var arc=(ISketchArc)sm.CreateArc(0,0,0,bot[0].X,bot[0].Y,0,top[0].X,top[0].Y,0,1);
    sm.AddToDB=false;Check(arc!=null,"root arc");
    Rel(bot[0],arc.GetStartPoint2(),"COINCIDENT");Rel(top[0],arc.GetEndPoint2(),"COINCIDENT");
    Rel(arc.GetCenterPoint2(),op,"VERTICALPOINTS2D");
    Join(up[1],down[1],false);
    if(path==null)return End("ToothSpace",null,10,true,1);
    var profile=(IFeature)sk;Log("sk ToothSpace constraint="+sk.GetConstrainedStatus());
    m.ClearSelection2(true);sm.InsertSketch(true);profile.Name="ToothSpaceSketch";m.ClearSelection2(true);
    Check(profile.Select2(false,1)&&path.Select2(true,4),"select profile and path");
    // 8 = constant twist along a straight path. Every section stays the z=0 profile, only turned.
    // The angle is always positive. D1ReverseTwistDir sets the hand, but reads back False either way,
    // so MeasureHelical takes the hand from actual coordinates.
    var data=(ISweepFeatureData)m.FeatureManager.CreateDefinition(18);
    data.TwistControlType=8;data.SetTwistAngle(Math.Abs(g.Twist));data.D1ReverseTwistDir=g.hand=="left";
    data.AlignWithEndFaces=true;data.MergeSmoothFaces=true;
    var cut=(IFeature)m.FeatureManager.CreateFeature(data);
    Check(cut!=null,"twisted cut");cut.Name="ToothSpace";
    IDimension turn=null;
    for(var dd=(IDisplayDimension)cut.GetFirstDisplayDimension();dd!=null;dd=(IDisplayDimension)cut.GetNextDisplayDimension(dd)){
       var d=(IDimension)dd.GetDimension2(0);if(!d.FullName.Contains("@ToothSpace"))continue;
       Check(turn==null,"one twist dimension");turn=d;
    }
    Check(turn!=null&&Math.Abs(turn.SystemValue-Math.Abs(g.Twist))<1e-9,"twist dimension");turn.Name="TwistAngle";
    Add("TwistAngle@ToothSpace","'FaceWidthMM' * tan('HelixDeg') / 'PitchR' * 180 / pi");
    Near(turn.SystemValue,Math.Abs(g.Twist),"twist equation",1e-9);
    m.ClearSelection2(true);return cut;
 }
}
