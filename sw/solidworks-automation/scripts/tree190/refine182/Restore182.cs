using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Security.Cryptography;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public partial class Restore182 {
    static ISldWorks app;
    static JavaScriptSerializer json=new JavaScriptSerializer{MaxJsonLength=64000000};
    static string folder;
    static void Need(bool cond,string msg){if(!cond)throw new InvalidOperationException(msg);}
    static void Log(string msg){Console.WriteLine(msg);Console.Out.Flush();}
    static string Hash(string p){using(var s=File.OpenRead(p))using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(s)).Replace("-","").ToLowerInvariant();}
    static void SaveJson(string name,object o){using(var stream=File.Open(Path.Combine(folder,name+".json"),FileMode.CreateNew))using(var w=new StreamWriter(stream,new System.Text.UTF8Encoding(false)))w.Write(json.Serialize(o));}
    static IEnumerable<IFeature> Tree(IModelDoc2 doc){for(IFeature f=(IFeature)doc.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature())yield return f;}
    static void Rebuild(IModelDoc2 doc){Need(doc.ForceRebuild3(false)&&doc.Extension.NeedsRebuild2==0,"failed rebuild "+doc.GetTitle());}
    static void Close(IModelDoc2 doc){if(doc!=null)app.CloseDoc(doc.GetTitle());}
    static IModelDoc2 Open(string file,int type){
        int e=0,w=0;var doc=(IModelDoc2)app.OpenDoc6(file,type,type==2?65:1,"",ref e,ref w);
        Need(doc!=null,"open "+file+" e="+e);
        try{
            Log("opened "+doc.GetTitle()+" w="+w);Need(e==0&&(w==0||w==32),"opening error");
            Need(Path.GetFullPath(doc.GetPathName()).Equals(file,StringComparison.OrdinalIgnoreCase),"identity");
            if(doc.Extension.NeedsRebuild2!=0||w==32)Rebuild(doc);
            return doc;
        }catch{Close(doc);throw;}
    }
    static void Save(IModelDoc2 doc){
        int e=0,w=0;doc.SetSaveFlag();
        Need(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"save "+e+" "+w);
    }
    static void Export(IModelDoc2 doc,string file){
        int e=0,w=0;Need(!File.Exists(file),"existing output");
        Need(doc.Extension.SaveAs3(file,0,1,null,null,ref e,ref w)&&e==0&&w==0,"export "+e+" "+w);
    }
    static string Local(string id,string ext){return Path.Combine(folder,id+"."+ext);}
    static object[] Values(object x){return x as object[]??new object[0];}
    static int[] Relations(ISketch sketch){
        var mgr=(ISketchRelationManager)sketch.RelationManager;
        var types=Values(mgr.GetRelations(0)).Cast<ISketchRelation>().Select(q=>q.GetRelationType()).ToArray();
        Need(types.Length==mgr.GetRelationsCount(0),"incomplete relation data");
        return types;
    }
    static Dictionary<string,double> Dimensions(IFeature f){
        var found=new Dictionary<string,double>();var t=(IDisplayDimension)f.GetFirstDisplayDimension();int n=0;
        while(t!=null){
            Need(++n<1000,"dimension enumeration");var d=(IDimension)t.GetDimension2(0);
            Need(d!=null,"unresolved dimension");
            if(!t.IsReferenceDim()&&!d.ReadOnly)found[d.FullName]=d.SystemValue;
            t=(IDisplayDimension)f.GetNextDisplayDimension(t);
        }
        return found;
    }
    static void Inspect(IModelDoc2 doc,string label){
        Rebuild(doc);var rows=new List<object>();
        foreach(var f in Tree(doc).Where(x=>x.GetTypeName2()=="ProfileFeature")){
            var sk=(ISketch)f.GetSpecificFeature2();var types=Relations(sk);
            int count=sk.GetConstrainedStatus();bool warn=false;int error=f.GetErrorCode2(out warn);
            var drivers=Dimensions(f);Log("check "+f.Name+" status="+count+" relations="+types.Length+" constraints="+String.Join(",",types.Distinct())+" drivers="+drivers.Count);
            Need(count==3&&error==0&&!warn,"invalid sketch "+f.Name);
            Need(!types.Intersect(new[]{17,70,71,72,74}).Any()&&drivers.Count>0,"fixed or driverless "+f.Name);
            rows.Add(new{sketch=f.Name,status=count,error,warn,relations=types,drivers});
        }
        Need(rows.Count>0,"no sketches");SaveJson(label+"-constraints",new{approved=false,rows});
    }
    static void Define(IModelDoc2 doc,string name,int mask){
        var f=Tree(doc).Single(z=>z.Name==name);doc.ClearSelection2(true);
        Need(f.Select2(false,0),"sketch select");doc.EditSketch();
        var sk=(ISketch)doc.GetActiveSketch2();Need(sk!=null,"edit");
        var mgr=doc.SketchManager;
        try{
            doc.ClearSelection2(true);
            var op=(ISketch)Tree(doc).First(z=>z.GetTypeName2()=="OriginProfileFeature").GetSpecificFeature2();
            var origin=(ISketchPoint)Values(op.GetSketchPoints2())[0];
            if(mask==-1){Explicit(doc,sk,origin);return;}
            int status=mgr.FullyDefineSketch(true,mask!=0,mask,true,1,origin,1,origin,1,1);
            Log("define "+name+" result="+status+" state="+sk.GetConstrainedStatus()+" relations="+Relations(sk).Length);
        }finally{doc.ClearSelection2(true);mgr.InsertSketch(true);}
        Rebuild(doc);
    }
    static void Constrain(string id,int mask){
        string part=Local(id,"SLDPRT");var doc=Open(part,1);
        try{
            var names=Tree(doc).Where(f=>f.GetTypeName2()=="ProfileFeature"&&((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus()==2).Select(f=>f.Name).ToList();
            Need(names.Count>0,"no underdefined sketch");
            foreach(string name in names)Define(doc,name,mask);
            Save(doc);
        }finally{Close(doc);}
        doc=Open(part,1);
        try{Inspect(doc,id);Export(doc,Local(id,"step"));}finally{Close(doc);}
    }
    static void Work(string source,string id,string mode){
        Need(System.Text.RegularExpressions.Regex.IsMatch(id,"^[a-zA-Z][a-zA-Z0-9_]{0,40}$"),"id");
        var before=new Dictionary<string,string>();
        foreach(var file in Directory.EnumerateFiles(source)){
            var ext=Path.GetExtension(file).ToUpperInvariant();var stem=Path.GetFileNameWithoutExtension(file);
            if(!new[]{".SLDPRT",".SLDASM",".SLDDRW"}.Contains(ext)||stem.EndsWith("_edit"))continue;
            Need(!stem.StartsWith("~"),"open source");
            before.Add(file,Hash(file));File.Copy(file,Path.Combine(folder,Path.GetFileName(file)),false);
        }
        Need(before.Count>0,"missing input");app.SetCurrentWorkingDirectory(folder);
        if(mode.StartsWith("define-"))Constrain(id,int.Parse(mode.Substring(7)));
        else if(mode=="mate")RecoverMates(id);
        else if(mode=="fault-mate")WrongStation(id);
        else if(mode=="stack-edit")AdjustMates(id);
        else if(mode.StartsWith("arc-edit:"))AdjustArcs(id,mode.Substring(9).Split(','));
        else if(mode=="final-profile")FinalizeProfile(id);
        else if(mode=="final-assembly")FinalizeAssembly(id);
        else throw new Exception("unsupported mode");
        Need(before.All(e=>Hash(e.Key)==e.Value),"source changed");
        SaveJson("sources",before.ToDictionary(e=>Path.GetFileName(e.Key),e=>e.Value));
    }
    [STAThread]public static int Main(string[] args){
        bool owned=false,auto=false,dim=false,restore=false;
        System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
        try{
            Need(args.Length>=4&&args.Length%4==0&&Process.GetProcessesByName("SLDWORKS").Length==0,"source id output mode, isolated SW required");
            app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
            Need(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"private session required");
            owned=true;app.CommandInProgress=true;Log("PID="+app.GetProcessID());
            auto=app.GetUserPreferenceToggle(86);dim=app.GetUserPreferenceToggle(10);restore=true;
            app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
            int failures=0;
            for(int i=0;i<args.Length;i+=4){
                Need(app.GetDocumentCount()==0&&!app.Visible,"session busy");
                folder=Path.GetFullPath(args[i+2]);Need(!Directory.Exists(folder),"fresh output");
                Directory.CreateDirectory(folder);
                try{Work(Path.GetFullPath(args[i]),args[i+1],args[i+3]);Log("DONE "+args[i+1]);}
                catch(Exception e){Log("HOLD "+e);failures++;}
            }
            return failures==0?0:1;
        }catch(Exception err){Log(err.ToString());return 1;}
        finally{
            if(owned){
                if(restore){app.SetUserPreferenceToggle(10,dim);app.SetUserPreferenceToggle(86,auto);}
                app.CommandInProgress=false;if(app.GetDocumentCount()==0&&!app.Visible){
                    var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);
                    GC.Collect();GC.WaitForPendingFinalizers();Log("exit "+proc.WaitForExit(20000));
                }
            }
        }
    }
}
