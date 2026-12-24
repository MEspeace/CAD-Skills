using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
// Change a local controller in a pre-existing dual-configuration part.
// A verifiable equation grammar avoids guessing dependency ownership.
internal partial class Native {
 static string Norm(string s){return s.Replace("\t","").Replace(" ","");}
 static void MatchEq(IModelDoc2 m,Variant t,bool changed){
   var em=m.GetEquationMgr();Check(!em.LinkToFile&&em.GetCount()==2,"unsupported equation source");
   string left=Quoted(t.variable),right=Quoted(t.driven);
   var n=Enumerable.Range(0,2).Single(i=>em.get_GlobalVariable(i));
   var a=em.get_Equation(n).Split('=');var b=em.get_Equation(1-n).Split('=');
   Check(a.Length==2&&b.Length==2&&a[0].Trim()==left&&b[0].Trim()==right,"lhs");
   Check(a[1].Trim().ToLowerInvariant()==Literal((changed?t.final:t.initial)/t.multiplier,t),"unexpected controller literal");
   var rhs=b[1].Trim();
   Check(rhs.StartsWith(left,StringComparison.Ordinal)&&Norm(rhs.Substring(left.Length))=="*"+t.multiplier.ToString(System.Globalization.CultureInfo.InvariantCulture),"unknown formula");
   Check(em.GetConfigurationOption(n)==2&&em.GetConfigurationOption(1-n)==2,"not all-configuration equations");
 }
 static Dictionary<string,double> Snapshot(IModelDoc2 m){
   var dict=new Dictionary<string,double>();
   foreach(var f in Tree(m))foreach(var x in Marks(f)){
     var p=x.GetDimension2(0);if(p==null)continue;
     var key=Key(p);if(dict.ContainsKey(key))Near(dict[key],p.SystemValue,"ambiguous model dimension",1e-10);
     else dict.Add(key,p.SystemValue);
   }
   return dict;
 }
 static void EnsureOnly(IModelDoc2 m,Dictionary<string,double> old,Variant t,bool second){
   var next=Snapshot(m);Check(next.Count==old.Count&&next.ContainsKey(t.driven)&&next.ContainsKey(t.length),"dimension set");
   foreach(var pair in old){
     double value=pair.Key==t.driven?M(t.final,t):pair.Key==t.length&&second?M(t.changed,t):pair.Value;
     Near(next[pair.Key],value,pair.Key,t.unit=="in"?5e-10:1e-10);
   }
   MatchEq(m,t,true);
 }
 static void Update(string[] args){
  string manifest=Path.GetFullPath(args[2]);
  foreach(var t in js.Deserialize<Variant[]>(File.ReadAllText(manifest))){
   if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
   Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[a-zA-Z0-9_-]+$")&&t.original!=t.variant,"update identity");
   home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
   var source=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(manifest),t.file));Check(Hash(source)==t.hash&&Path.GetExtension(source).ToLowerInvariant()==".sldprt","revision");
   var p=Path.Combine(home,Path.GetFileName(source));File.Copy(source,p);
   var m=Open(p,1);Dictionary<string,double> a,b;
   try{
    Check(m.GetConfigurationCount()==2&&!m.Extension.HasDesignTable()&&Arr(m.GetDependencies2(false,false,false)).Length==0,"dependent model");
    Switch(m,t.original);MatchEq(m,t,false);Trace(m,"sourceA",t.original);a=Snapshot(m);
    Switch(m,t.variant);MatchEq(m,t,false);Trace(m,"sourceB",t.variant);b=Snapshot(m);
    Near(b[t.length],M(t.from,t),"wrong starting length");
    var d=Param(m,t.length);Check(!d.ReadOnly&&d.SetSystemValue3(M(t.changed,t),1,null)==0,"length change");
    Rebuild(m);UpdateEq(m,t);
    Trace(m,"updatedB",t.variant);EnsureOnly(m,b,t,true);
    Trace(m,"updatedA",t.original);EnsureOnly(m,a,t,false);Persist(m);
   }finally{Close(m);}
   m=Open(p,1);
   try{
    Trace(m,"resultA",t.original);EnsureOnly(m,a,t,false);Save(m,Path.Combine(home,"A.step"));
    Trace(m,"resultB",t.variant);EnsureOnly(m,b,t,true);Save(m,Path.Combine(home,"B.step"));
   }finally{Close(m);}
   Check(Hash(source)==t.hash,"input altered");Log("UPDATE OK "+t.name);
  }
 }
}
