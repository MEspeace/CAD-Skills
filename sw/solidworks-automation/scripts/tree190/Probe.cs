using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native{
    // Intrusive trials use only the self-authored Anchor test fixture and fresh copies.
    static void Alter190(Part190 p,string suffix,Dictionary<string,double> updates,string folder){
        var id=p.id+"_"+suffix;
        string copy=Local190(id,"SLDPRT");
        File.Copy(Path.Combine(folder,p.id+".SLDPRT"),copy,false);
        m=Open(copy,1);
        try{
            foreach(var q in updates)Driver190(q.Key,q.Value);
            Rebuild190(m);SafeSave190(m);
        }finally{Close(m);}
        m=Open(copy,1);
        try{
            foreach(var q in updates)Near(((IDimension)m.Parameter(q.Key)).SystemValue*1000,q.Value,"reopen "+q.Key);
            Inspect190(p,id,true);
        }finally{Close(m);}
    }
    static void Probe190(){
        Check(plan190.id=="Anchor"&&plan190.parts.Length==7,"expected Anchor fixture");
        string root=System.Environment.GetEnvironmentVariable("TREE190_ANCHOR");
        Check(Directory.Exists(root),"fixture root");var p=plan190.parts[0];
        Check(p.id=="AnchorP01"&&p.operations.Length==9,"test shape");
        var shifts=new Dictionary<string,double>();
        shifts["PosX@P04_throughSketch"]=74.1;
        Alter190(p,"Drift",shifts,root);
        shifts.Clear();
        shifts["PosX@P08_slot_x_WebSketch"]=50;shifts["SpanX@P08_slot_x_WebSketch"]=38;
        shifts["PosX@P08_slot_x_StartSketch"]=50;shifts["PosX@P08_slot_x_EndSketch"]=88;
        Alter190(p,"SlotOK",shifts,root);
        shifts.Clear();
        shifts["SpanX@P08_slot_x_WebSketch"]=38;shifts["PosX@P08_slot_x_EndSketch"]=89;
        Alter190(p,"SlotOff",shifts,root);
        string target=Local190("Anchor","SLDASM");
        foreach(var member in plan190.parts)File.Copy(Path.Combine(root,member.id+".SLDPRT"),Local190(member.id,"SLDPRT"),false);
        File.Copy(Path.Combine(root,"Anchor.SLDASM"),target,false);
        var a=Read190(target,2);
        try{
            var asm=(IAssemblyDoc)a;
            var pieces=((object[])asm.GetComponents(true)).Cast<IComponent2>().ToList();
            Check(pieces.Count==7&&pieces.All(c=>Path.GetDirectoryName(c.GetPathName()).Equals(home,StringComparison.OrdinalIgnoreCase)),"wrong source folder");
            var moved=pieces.Single(c=>Path.GetFileNameWithoutExtension(c.GetPathName())=="AnchorP05");
            Check(moved.Select4(false,null,false),"select probe");asm.UnfixComponent();a.ClearSelection2(true);
            var tr=(double[])moved.Transform2.ArrayData;tr[11]+=.00005;
            moved.Transform2=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(tr);
            Check(moved.Select4(false,null,false),"fix probe");asm.FixComponent();a.ClearSelection2(true);
            Rebuild190(a);SafeSave190(a);
        }finally{Close(a);}
        a=Read190(target,2);
        try{
            var x=((object[])((IAssemblyDoc)a).GetComponents(true)).Cast<IComponent2>().Single(c=>Path.GetFileNameWithoutExtension(c.GetPathName())=="AnchorP05");
            Near(((double[])x.Transform2.ArrayData)[11]*1000,34.05,"pose probe");Save(a,Local190("Shifted","step"));
        }finally{Close(a);}
    }
}
