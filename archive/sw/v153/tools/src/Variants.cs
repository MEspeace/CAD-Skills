using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 #pragma warning disable 0649
 class Variant {public string name,file,hash,original,variant,length,driven,variable,unit;public double from,changed,initial,final,multiplier;}
 #pragma warning restore 0649
 static double M(double x,Variant t){Check(t.unit=="mm"||t.unit=="in","unit");return x*(t.unit=="mm"?.001:.0254);}
 static string Literal(double x,Variant t){return (M(x,t)*1000).ToString("0.########",System.Globalization.CultureInfo.InvariantCulture)+"mm";}
 static string Quoted(string s){Check(s.Length>0&&s.Length<=90&&s.IndexOfAny(new[]{'\"',';','\r','\n','='})<0,"name");return "\""+s+"\"";}
 static IDimension Param(IModelDoc2 m,string key){
   var d=(IDimension)m.Parameter(key);
   Check(d!=null&&Key(d)==key&&d.GetType()==0&&d.DrivenState==2,"length parameter "+key);return d;
 }
 static object[] Data(IModelDoc2 m){
   var found=new Dictionary<string,object>();
   foreach(var feat in Tree(m)){
    bool warn=false;int err=feat.GetErrorCode2(out warn);
    Check(err==0&&!warn,"feature warning "+feat.Name);
    foreach(var dim in Marks(feat)){
     var p=(IDimension)dim.GetDimension2(0);
     if(p==null)continue;
     var key=Key(p);
     if(!found.ContainsKey(key))found.Add(key,new{key,value=p.SystemValue,owner=((IFeature)p.GetFeatureOwner()).GetID(),type=p.GetType(),display=dim.Type2,driven=p.DrivenState,linked=dim.IsLinked,readOnly=p.ReadOnly});
    }
   }
   return found.Values.ToArray();
 }
 static void Switch(IModelDoc2 m,string name){
  if(m.ConfigurationManager.ActiveConfiguration.Name!=name)Check(m.ShowConfiguration2(name),"show configuration "+name);
  Check(m.ConfigurationManager.ActiveConfiguration.Name==name,"configuration drift");
  Rebuild(m);
 }
 static void Trace(IModelDoc2 m,string stage,string conf){
   Switch(m,conf);
   IEquationMgr em=m.GetEquationMgr();
   int error=0;double[] props=(double[])m.Extension.GetMassProperties2(2,out error,false);
   Check(error==0&&props!=null,"mass properties");
   var eqs=Enumerable.Range(0,em.GetCount()).Select(i=>new{text=em.get_Equation(i),value=em.get_Value(i),global=em.get_GlobalVariable(i),option=em.GetConfigurationOption(i)}).ToList();
   var dims=Data(m);
   Log(stage+" "+conf+" volume="+props[3]*1e9+" "+js.Serialize(eqs));
   Report(stage,new{conf,configs=(string[])m.GetConfigurationNames(),dims,eqs,volume=props[3]*1e9});
 }
 static void Equation(IModelDoc2 m,Variant t){
    var em=m.GetEquationMgr();Check(em.GetCount()==0&&!em.LinkToFile,"equations already present");
    var a=Quoted(t.variable)+" = "+Literal(t.initial/t.multiplier,t);
    var b=Quoted(t.driven)+" = "+Quoted(t.variable)+" * "+t.multiplier.ToString(System.Globalization.CultureInfo.InvariantCulture);
    int first=em.Add3(-1,a,true,2,null);Log("eq global="+first);
    int second=em.Add3(-1,b,true,2,null);Log("eq drive="+second);
    Log("eval="+em.EvaluateAll());Check(first>=0&&second>=0&&em.GetCount()==2,"equation creation failed");
    Rebuild(m);
 }
 static void UpdateEq(IModelDoc2 m,Variant t){
    var em=m.GetEquationMgr();Check(!em.LinkToFile&&em.GetCount()==2,"unexpected equations");
    int id=Enumerable.Range(0,em.GetCount()).Single(i=>em.get_GlobalVariable(i)&&em.get_Equation(i).Split('=')[0].Trim()==Quoted(t.variable));
    string value=Quoted(t.variable)+" = "+Literal(t.final/t.multiplier,t);
    var code=em.SetEquationAndConfigurationOption(id,value,2,null);
    Log("set="+code+" evaluated="+em.EvaluateAll());Rebuild(m);
 }
 static void CheckVariant(IModelDoc2 m,Variant t,string stage,string conf,bool final){
   Trace(m,stage,conf);
   Near(Param(m,t.length).SystemValue,M(conf==t.original?t.from:t.changed,t),"config dimension");
   var driven=(IDimension)m.Parameter(t.driven);
   Check(driven!=null&&Key(driven)==t.driven&&driven.GetType()==0&&driven.DrivenState==1,"equation target is not controlled");
   Near(driven.SystemValue,M(final?t.final:t.initial,t),"driven");
 }
 static void Variants(string[] args){
  string manifest=Path.GetFullPath(args[2]);
  foreach(var t in js.Deserialize<Variant[]>(File.ReadAllText(manifest))){
   if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
   Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[a-zA-Z0-9_-]+$"),"case name");
   home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
   string file=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(manifest),t.file));Check(Hash(file)==t.hash,"revision");
   string p=Path.Combine(home,Path.GetFileName(file));File.Copy(file,p);
   var m=Open(p,1);
   try{
    Check(m.GetConfigurationCount()==1&&!m.Extension.HasDesignTable()&&m.ConfigurationManager.ActiveConfiguration.Name==t.original,"source state");
    Trace(m,"source",t.original);
    Near(Param(m,t.length).SystemValue,M(t.from,t),"starting size");
    Near(Param(m,t.driven).SystemValue,M(t.initial,t),"initial equation size");
    var cfg=m.ConfigurationManager.AddConfiguration2(t.variant,"Local functional test","",0,"","",true);Check(cfg!=null,"add config");
    Switch(m,t.variant);
    var d=Param(m,t.length);Check(!d.ReadOnly&&d.SetSystemValue3(M(t.changed,t),1,null)==0,"length change");
    Rebuild(m);
    Equation(m,t);
    CheckVariant(m,t,"seedA",t.original,false);CheckVariant(m,t,"seedB",t.variant,false);
    Persist(m);
   }finally{Close(m);}
   m=Open(p,1);
   try{
    CheckVariant(m,t,"reopenA",t.original,false);CheckVariant(m,t,"reopenB",t.variant,false);
    UpdateEq(m,t);
    CheckVariant(m,t,"updatedB",t.variant,true);CheckVariant(m,t,"updatedA",t.original,true);
    Persist(m);
   }finally{Close(m);}
   m=Open(p,1);
   try{
    CheckVariant(m,t,"resultA",t.original,true);Save(m,Path.Combine(home,"A.step"));
    CheckVariant(m,t,"resultB",t.variant,true);Save(m,Path.Combine(home,"B.step"));
   }finally{Close(m);}
   Check(Hash(file)==t.hash,"input altered");
   Log("OK "+t.name);
  }
 }
}
