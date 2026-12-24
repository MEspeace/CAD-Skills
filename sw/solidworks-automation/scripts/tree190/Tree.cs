using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Threading;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using SolidWorks.Interop.sldworks;
public class Run190{[STAThread] public static int Main(string[] args){return Native.Main190(args);}}
internal partial class Native {
    public class Part190 {
        public string id,kind,anchor;
        public double[] stock_mm,offset;
        public Cut170[] operations;
        public Spec157 profile;
        public int body;
        public double height,d,head,other,volume_mm3;
    }
    public class Plan190 {
        public string schema,id,source,units,profile,projection;
        public Part190[] parts;
    }
    static Plan190 plan190;
    static string Hash190(string p){
        using(var f=File.OpenRead(p))using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant();
    }
    static string Local190(string id,string ext){
        Check(System.Text.RegularExpressions.Regex.IsMatch(id,"^[A-Za-z][A-Za-z0-9_]{0,30}$"),"unsafe id");
        return Path.Combine(home,id+"."+ext);
    }
    static void Rebuild190(IModelDoc2 doc){
        Check(doc.ForceRebuild3(false)&&doc.Extension.NeedsRebuild2==0,"rebuild "+doc.GetTitle());
    }
    static void SafeSave190(IModelDoc2 doc){
        int e=0,w=0;Check(doc.Save3(1,ref e,ref w)&&e==0&&w==0,"save "+e+" "+w);
    }
    static void Build190(Part190 p) {
        kind="Case";
        if(p.kind=="plate")Generate170(new Recipe170{stock_mm=p.stock_mm,operations=p.operations});
        else if(p.kind=="profile"){
            Configure157(p.profile,reg);BuildPart157();return;
        }else{
            Start();
            if(p.kind=="pin"){
                Round("Stem","StemDia",p.d,"Length",p.height);
                Round("PinHead","HeadDia",p.other,"HeadHeight",p.head);
            }else{
                Check(p.kind=="sleeve","unsupported member");
                Round("Bush","OuterDia",p.d,"Length",p.height);
                Round("BushBore","InsideDia",p.other);
            }
        }
        Settings(m);Rebuild190(m);
    }
    static void Inspect190(Part190 p,string id,bool edited){
        CheckSettings(m);Rebuild190(m);
        var solid=Solid(m);int sketchCount=0,under=0;
        var features=new List<object>();var dims190=new Dictionary<string,double>();
        foreach(var f in Tree(m)){
            string typ=f.GetTypeName2();
            Check(!typ.StartsWith("Imported"),"imported body only");
            if(!(f.Name.EndsWith("Sketch")||typ=="Boss"||typ=="Cut"||typ=="Extrusion"||typ=="BossThin"||typ=="ICE"||typ=="ProfileFeature"))continue;
            bool warn=false;int error=f.GetErrorCode2(out warn);
            Check(error==0&&!warn,"feature issue "+f.Name);
            int constraint=0;
            if(f.Name.EndsWith("Sketch")){
                sketchCount++;
                constraint=((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus();
                if(constraint!=3){under++;Check(p.kind=="profile"&&constraint==2,"constraint "+constraint);}
            }
            features.Add(new{name=f.Name,type=typ,constraint,error,warn});
            var disp=(IDisplayDimension)f.GetFirstDisplayDimension();int n=0;
            while(disp!=null){
                Check(++n<500,"dimension loop");
                IDimension q=(IDimension)disp.GetDimension2(0);
                if(q!=null)dims190[q.FullName]=q.SystemValue;
                disp=(IDisplayDimension)f.GetNextDisplayDimension(disp);
            }
        }
        Check(sketchCount>=1&&dims190.Count>=1,"empty native tree");
        var props=(IMassProperty2)m.Extension.CreateMassProperty2();props.AccuracyLevel=2;props.Recalculate();
        double vol=props.Volume*1e9;
        if(!edited)Near(vol,p.volume_mm3,"volume",Math.Max(.002,p.volume_mm3*.0000005));
        Save(m,Local190(id,"step"));
        Record(id+"-tree",new{id,p.kind,p.body,p.offset,p.volume_mm3,volume=vol,approved=false,edited,sketchCount,under,features,dims190,faces=solid.GetFaceCount()});
    }
    static void Driver190(string key,double value){
        var q=(IDimension)m.Parameter(key);
        Check(q!=null&&!q.ReadOnly,"dimension "+key);
        Check(q.SetSystemValue3(value*.001,1,null)==0,"edit "+key);Near(q.SystemValue*1000,value,key);
    }
    static void Modify190(Part190 p){
        bool plate=p.kind=="plate";
        string id=p.id+"_edit";string copy=Local190(id,"SLDPRT");
        File.Copy(Local190(p.id,"SLDPRT"),copy,false);
        string key=plate?"Thickness@PlateBase":"Thickness@Blank";
        double target=p.stock_mm[2]+1;
        m=Open(copy,1);
        try{Driver190(key,target);Rebuild190(m);SafeSave190(m);}finally{Close(m);}
        m=Open(copy,1);
        try{Near(((IDimension)m.Parameter(key)).SystemValue*1000,target,"postedit");
            Inspect190(p,id,true);
        }finally{Close(m);}
    }
    static IModelDoc2 Read190(string file,int type){
        int e=0,w=0;
        var doc=(IModelDoc2)app.OpenDoc6(file,type,type==2?65:1,"",ref e,ref w);
        if(doc==null)throw new Exception("open failed "+file+" "+e+" / "+w);
        try{
            Log("reopen "+doc.GetTitle()+" error="+e+" warnings="+w);
            Check(e==0&&(w==0||w==32),"load issue");
            Rebuild190(doc);
            return doc;
        }catch{Close(doc);throw;}
    }
    static void Run190case(string mode){
        foreach(var p in plan190.parts){
            string file=Local190(p.id,"SLDPRT");
            Log("reconstruct "+file);
            m=New("gb_part.prtdot");
            try{Build190(p);m.ViewZoomtofit2();Save(m,file);}finally{Close(m);}
            m=Open(file,1);
            try{Inspect190(p,p.id,false);}finally{Close(m);}
            if(p.kind=="plate"||p.kind=="profile")Modify190(p);
        }
        if(mode=="parts")return;
        if(plan190.parts.Length>1)Assemble190();
        var plate=plan190.parts[0];
        Draw190(plate.id,1,plate.stock_mm);
        if(plan190.parts.Length>1)Draw190(plan190.id,2,new double[]{plate.stock_mm[0],plate.stock_mm[1],plan190.parts.Max(q=>q.offset[2])});
    }
    public static int Main190(string[] args){
        Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;bool owned=false,restore=false,dim=false,auto=false;
        try{
            Check(args.Length==5,"plan source output editions parts|all");
            plan190=json.Deserialize<Plan190>(File.ReadAllText(args[0]));
            Check(plan190.schema=="step-tree/1"&&plan190.units=="mm"&&plan190.source==Hash190(args[1]),"invalid or stale source");
            Check(args[4]=="all"||args[4]=="parts"||args[4]=="probe"||args[4]=="place","mode");
            reg=json.Deserialize<Dictionary<string,Region>>(File.ReadAllText(args[3]))[plan190.profile];
            us=reg.unit=="in";first=plan190.projection=="first";Check(first||plan190.projection=="third","projection");
            job=new Job{id=plan190.id,profile=plan190.profile,projection=plan190.projection,sourceHash=plan190.source};
            outdir=home=Path.GetFullPath(args[2]);Check(!Directory.Exists(home),"fresh output required");
            Check(Process.GetProcessesByName("SLDWORKS").Length==0,"another SW session is running");
            foreach(string file in new[]{"gb_part.prtdot","gb_a3.drwdot","gb_assembly.asmdot"})Check(File.Exists(Template(file)),"template "+file);
            Directory.CreateDirectory(home);
            app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.33",true));
            Check(app.GetDocumentCount()==0&&!app.UserControl&&!app.Visible&&app.RevisionNumber().StartsWith("33."),"not an isolated SW 2025 session");
            owned=true;Log("isolated PID "+app.GetProcessID());app.CommandInProgress=true;
            auto=app.GetUserPreferenceToggle(86);dim=app.GetUserPreferenceToggle(10);restore=true;
            app.SetUserPreferenceToggle(10,false);app.SetUserPreferenceToggle(86,false);
            app.SetCurrentWorkingDirectory(home);
            if(args[4]=="probe")Probe190();else if(args[4]=="place")Relocate190();else Run190case(args[4]);
            Check(Hash190(args[1])==plan190.source,"source changed");Check(app.GetDocumentCount()==0,"document remains open");return 0;
        }catch(Exception e){Log(e.ToString());return 1;}
        finally{
            if(owned){
                if(restore){app.SetUserPreferenceToggle(10,dim);app.SetUserPreferenceToggle(86,auto);}
                app.CommandInProgress=false;
                Log("exit check docs="+app.GetDocumentCount()+" visible="+app.Visible+" user="+app.UserControl);
                if(app.GetDocumentCount()==0&&!app.Visible){
                    var proc=Process.GetProcessById(app.GetProcessID());app.ExitApp();Marshal.FinalReleaseComObject(app);app=null;
                    GC.Collect();GC.WaitForPendingFinalizers();Log("Exit "+proc.WaitForExit(20000));
                }else Log("retained active session");
            }
        }
    }
}
