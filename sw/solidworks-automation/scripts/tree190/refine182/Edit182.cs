using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

public partial class Restore182 {
 static void Change(string id,string key,double delta){
    var file=Local(id,"SLDPRT");var doc=Open(file,1);double target=0;
    try{
        var p=(IDimension)doc.Parameter(key);Need(p!=null&&!p.ReadOnly,"read driver "+key);
        target=p.SystemValue+delta*.001;
        Need(p.SetSystemValue3(target,1,null)==0,"edit "+key);
        Rebuild(doc);Save(doc);
    }finally{Close(doc);}
    doc=Open(file,1);
    try{
        var p=(IDimension)doc.Parameter(key);
        Need(p!=null&&!p.ReadOnly&&Math.Abs(p.SystemValue-target)<1e-8,"reopen driver "+key);
        Inspect(doc,id);Export(doc,Local(id,"step"));
    }finally{Close(doc);}
 }
 static void AdjustArcs(string id,string[] sketches){
    var file=Local(id,"SLDPRT");var doc=Open(file,1);
    var changed=new Dictionary<string,double>();
    try{
        foreach(var sketch in sketches){
            string key="CornerR01@"+sketch;
            var p=(IDimension)doc.Parameter(key);
            Need(p!=null&&!p.ReadOnly,"radius "+key);
            double value=p.SystemValue+.0001;
            Need(p.SetSystemValue3(value,1,null)==0,"edit "+key);
            changed.Add(key,value);Log("updated radius "+key+" mm="+value*1000);
        }
        Rebuild(doc);Save(doc);
    }finally{Close(doc);}
    doc=Open(file,1);
    try{
        foreach(var item in changed){
            var p=(IDimension)doc.Parameter(item.Key);
            Need(p!=null&&!p.ReadOnly&&Math.Abs(p.SystemValue-item.Value)<1e-8,"reopen "+item.Key);
        }
        Inspect(doc,id);Export(doc,Local(id,"step"));
    }finally{Close(doc);}
 }
 static void LoadRecipe(string id){
    var folderpath=System.Environment.GetEnvironmentVariable("TREE182_PLANS");
    Need(Directory.Exists(folderpath),"TREE182_PLANS required");
    recipe=json.Deserialize<AssemblyPlan>(File.ReadAllText(Path.Combine(folderpath,id+".json")));
    Need(recipe.id==id&&recipe.units=="mm","assembly plan");
    root=recipe.parts.Single(p=>p.kind=="plate");
    Need(recipe.parts.Count(p=>p.kind=="pin")==recipe.parts.Count(p=>p.kind=="sleeve")&&recipe.parts.Length>1,"stack pattern");
 }
 static void AdjustMates(string id){
    LoadRecipe(id);var sleeve=recipe.parts.First(p=>p.kind=="sleeve");
    Change(sleeve.id,"Length@Bush",1);
    var file=Local(id,"SLDASM");var doc=Open(file,2);
    try{BindComponents(doc);Rebuild(doc);Save(doc);}finally{Close(doc);}
    doc=Open(file,2);
    try{InspectAssembly(doc,id,1);}finally{Close(doc);}
 }
 static void ReadDraw(string id,string model){
    var file=Local(id,"SLDDRW");var doc=Open(file,3);
    try{
        Rebuild(doc);var dr=(IDrawingDoc)doc;var head=(IView)dr.GetFirstView();var views=new List<object>();
        bool changed=false;
        for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView()){
            foreach(IDisplayDimension dd in Values(v.GetDisplayDimensions())){
                var a=(IAnnotation)dd.GetAnnotation();if(a.Visible==3)continue;
                var d=(IDimension)dd.GetDimension2(0);double projected=d.SystemValue*v.ScaleDecimal;
                if(!d.FullName.StartsWith("Thickness@")||projected>=.012)continue;
                var b=(double[])v.GetOutline();var old=(double[])a.GetPosition();
                double outside=(b[1]+b[3])/2+projected/2+.013;
                if(Math.Abs(old[1]-outside)<1e-6)continue;
                Need(b[2]-b[0]>b[3]-b[1]&&!dd.GetOverride()&&dd.ShowDimensionValue&&!a.IsDangling(),"short dimension orientation");
                dd.CenterText=false;Need(a.SetPosition2(old[0],outside,0),"move short label");
                changed=true;
            }
        }
        if(changed)Rebuild(doc);
        foreach(var i in ((double[])((ISheet)dr.GetCurrentSheet()).GetProperties2()).Skip(4).Take(1))Need(i==1,"first angle");
        for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView()){
            var part=(IModelDoc2)v.ReferencedDocument;
            Need(part!=null&&part.GetPathName().Equals(model,StringComparison.OrdinalIgnoreCase),"foreign drawing reference");
            var dims=new List<object>();
            foreach(IDisplayDimension dd in Values(v.GetDisplayDimensions())){
                var a=(IAnnotation)dd.GetAnnotation();if(a.Visible==3)continue;
                Need(a.Visible==1&&!a.IsDangling()&&!dd.GetOverride()&&dd.ShowDimensionValue,"dangling or overridden");
                var d=(IDimension)dd.GetDimension2(0);var k=String.Join("@",d.FullName.Split('@').Take(2));
                var q=(IDimension)part.Parameter(k);Need(q!=null&&Eq(q.SystemValue*1000,d.SystemValue*1000),"dimension drift");
                var disp=(IDisplayData)a.GetDisplayData();
                var values=Enumerable.Range(0,disp.GetTextCount()).Select(j=>disp.GetTextAtIndex(j)).ToList();
                double num;Need(double.TryParse(String.Join("",values).Trim(),out num)&&Math.Abs(num-d.SystemValue*1000)<.005001,"display drift "+k);
                if(k.StartsWith("Thickness@")&&d.SystemValue*v.ScaleDecimal<.012){
                    var lines=Enumerable.Range(0,disp.GetLineCount()).Select(j=>(double[])disp.GetLineAtIndex(j)).Where(l=>Math.Abs(l[2]-l[5])<1e-8&&Math.Abs(l[1]-l[4])>.001).ToList();
                    Need(lines.Count>=2&&((double[])disp.GetTextPositionAtIndex(0))[1]-lines.Max(l=>l[2])>.002,"label gap");
                }
                dims.Add(new{id=k,mm=d.SystemValue*1000,raw_m=d.SystemValue,display=values,position=a.GetPosition(),unitCode=dd.GetUseDocUnits()?doc.Extension.GetUserPreferenceInteger(47,0):dd.GetUnits()});
            }
            views.Add(new{name=v.GetName2(),dimensions=dims,orientation=v.GetOrientationName(),outline=v.GetOutline(),scale=v.ScaleDecimal,position=v.Position,transform=(double[])v.ModelToViewTransform.ArrayData,configuration=v.ReferencedConfiguration,display_mode=v.GetDisplayMode2(),tangent_mode=v.GetDisplayTangentEdges2()});
        }
        Need(views.Count==4,"missing view");
        SaveJson(id+"-views",new{source=Path.GetFileName(model),views,approved=false,profile="CN-M",projection="first",paper=((ISheet)dr.GetCurrentSheet()).GetProperties2()});
        Save(doc);
    }finally{Close(doc);}
    doc=Open(file,3);
    try{
        Rebuild(doc);var dr=(IDrawingDoc)doc;var head=(IView)dr.GetFirstView();int count=0;
        for(var v=(IView)head.GetNextView();v!=null;v=(IView)v.GetNextView()){
           var part=(IModelDoc2)v.ReferencedDocument;
           Need(part!=null&&part.GetPathName().Equals(model,StringComparison.OrdinalIgnoreCase),"reopen drawing reference");count++;
        }
        Need(count==4,"drawing view count");
        Export(doc,Local(id,"dxf"));Export(doc,Local(id,"pdf"));
    }finally{Close(doc);}
 }
 static void FinalizeProfile(string id){
    var file=Local(id,"SLDPRT");var doc=Open(file,1);
    try{Inspect(doc,id);Export(doc,Local(id,"step"));}finally{Close(doc);}
    ReadDraw(id,file);
 }
 static void FinalizeAssembly(string id){
    LoadRecipe(id);
    foreach(var p in recipe.parts){
       var file=Local(p.id,"SLDPRT");var part=Open(file,1);
       try{
          part.ConfigurationManager.ActiveConfiguration.AddRebuildSaveMark=true;
          Rebuild(part);Save(part);
       }finally{Close(part);}
       part=Open(file,1);
       try{Inspect(part,p.id);Export(part,Local(p.id,"step"));}finally{Close(part);}
    }
    var source=Local(id,"SLDASM");var doc=Open(source,2);
    try{BindComponents(doc);Rebuild(doc);Save(doc);}finally{Close(doc);}
    doc=Open(source,2);
    try{InspectAssembly(doc,id,0);}finally{Close(doc);}
    ReadDraw(id,source);
    ReadDraw(root.id,Local(root.id,"SLDPRT"));
 }
}
