using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
    static void Assemble190(){
        var files=new List<IModelDoc2>();IModelDoc2 a=null;
        var target=Local190(plan190.id,"SLDASM");
        try{
            foreach(var p in plan190.parts)files.Add(Read190(Local190(p.id,"SLDPRT"),1));
            a=New("gb_assembly.asmdot");Settings(a);
            var assembly=(IAssemblyDoc)a;
            for(int i=0;i<files.Count;i++){
                var file=files[i];var p=plan190.parts[i];var pos=p.offset;
                var c=(IComponent2)assembly.AddComponent5(file.GetPathName(),0,"",true,file.ConfigurationManager.ActiveConfiguration.Name,0,0,0);
                Check(c!=null,"component");
                if(c.IsFixed()){a.ClearSelection2(true);Check(c.Select4(false,null,false),"unfix");assembly.UnfixComponent();}
                a.ClearSelection2(true);
                var t=new double[]{1,0,0,0,1,0,0,0,1,pos[0]*.001,pos[1]*.001,pos[2]*.001,1,0,0,0};
                c.Transform2=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(t);
                Check(c.Select4(false,null,false),"locate");assembly.FixComponent();a.ClearSelection2(true);Check(c.IsFixed(),"rigid source placement");
            }
            Rebuild190(a);a.ViewZoomtofit2();Save(a,target);
        }finally{
            if(a!=null)Close(a);
            foreach(var x in files){if(app.GetDocumentCount()==0)break;try{Close(x);}catch(System.Runtime.InteropServices.COMException){}}
        }
        a=Read190(target,2);
        try{
            var seen=new HashSet<string>();var list=new List<object>();CheckSettings(a);
            foreach(IComponent2 c in (object[])((IAssemblyDoc)a).GetComponents(true)){
                string file=c.GetPathName();
                var p=plan190.parts.Single(q=>String.Equals(Local190(q.id,"SLDPRT"),file,StringComparison.OrdinalIgnoreCase));
                Check(c.IsFixed()&&seen.Add(p.id)&&!c.IsSuppressed(),"occurrence");
                var t=(double[])c.Transform2.ArrayData;
                for(int j=0;j<9;j++)Near(t[j],j%4==0?1:0,"rotation",1e-8);
                for(int j=0;j<3;j++)Near(t[9+j]*1000,p.offset[j],"location");
                list.Add(new{name=c.Name2,file=Path.GetFileName(file),transform=t,fixedPose=true,body=p.body,anchor=p.anchor});
            }
            Check(seen.Count==plan190.parts.Length,"missing occurrence");
            Save(a,Local190(plan190.id,"step"));
            Record(plan190.id+"-occurrences",new{approved=false,placement="SOURCE_POSE_ONLY",components=list});
        }finally{Close(a);}
    }
    static void Label190(IModelDoc2 doc,double x,double y,string value,double height){
        doc.ClearSelection2(true);var note=(INote)doc.InsertNote(value);Check(note!=null,"note");
        var a=(IAnnotation)note.GetAnnotation();var f=(ITextFormat)a.GetTextFormat(0);f.CharHeight=height;
        f.Bold=height>.004;f.TypeFaceName="Arial";a.SetTextFormat(0,false,f);a.SetPosition2(x,y,0);doc.ClearSelection2(true);
    }
    static Dictionary<string,double> Dims190(Part190 p){
        var q=new Dictionary<string,double>();
        if(p.kind=="profile")q.Add("Thickness@Blank",p.stock_mm[2]);
        else if(p.kind=="plate"){
            q.Add("Thickness@PlateBase",p.stock_mm[2]);q.Add("SpanX@PlateBaseSketch",p.stock_mm[0]);q.Add("SpanY@PlateBaseSketch",p.stock_mm[1]);
        }
        return q;
    }
    static void Draw190(string id,int type,double[] box){
        var file=Local190(id,type==2?"SLDASM":"SLDPRT");
        var drw=Local190(id,"SLDDRW");var model=Read190(file,type);IModelDoc2 doc=null;
        var expected=type==1?Dims190(plan190.parts[0]):new Dictionary<string,double>();
        try{
            var titles=(string[])model.GetModelViewNames();
            double w=.42,h=.297;int paper=8;
            doc=New("gb_a3.drwdot",paper,w,h);var dr=(IDrawingDoc)doc;
            var sh=(ISheet)dr.GetCurrentSheet();
            dr.SetupSheet6(sh.GetName(),paper,13,1,1,first,"",w,h,"Default",true,0,0,0,0,1,1);
            Settings(doc);
            Check(first?dr.Create1stAngleViews2(file):dr.Create3rdAngleViews2(file),"create views");
            double x=.119,y=first?.210:.090,top=first?.075:.215;
            double cap=Math.Min(155/Math.Max(box[0],box[2]),80/Math.Max(box[1],box[2]));
            double scale=new double[]{2,1,.8,.5,.4,.25,.2,.125,.1,.08,.05,.04,.02,.01}.First(z=>z<=cap+.000001);
            int i=0;
            foreach(var v in Views(dr)){
                v.UseSheetScale=0;v.ScaleDecimal=scale;v.SetDisplayMode3(false,1,false,true);
                v.Position=new double[]{i==2?.308:x,i==1?top:y};i++;
            }
            Check(i==3,"orthographic count");
            Rebuild190(doc);doc.ClearSelection2(true);
            if(type==1){
                Check(doc.Extension.SelectByID2(Views(dr).First().GetName2(),"DRAWINGVIEW",0,0,0,false,0,null,0),"select");
                var annotations=dr.InsertModelAnnotations4(0,32768|524288|8,true,true,true,true,false,false) as object[];
                Check(annotations!=null,"annotations");
                var placed=new HashSet<string>();
                foreach(var v in Views(dr)){
                    foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
                        var dim=(IDimension)dd.GetDimension2(0);var an=(IAnnotation)dd.GetAnnotation();
                        string key=String.Join("@",dim.FullName.Split('@').Take(2));
                        if(!expected.ContainsKey(key)||!placed.Add(key)){an.Visible=3;continue;}
                        var b=(double[])v.GetOutline();
                        if(key.StartsWith("SpanX"))an.SetPosition2((b[0]+b[2])/2,b[1]-.013,0);
                        else if(key.StartsWith("SpanY"))an.SetPosition2(b[0]-.013,(b[1]+b[3])/2,0);
                        else PlaceThickness190(v,dd,an,dim);
                    }
                }
                Check(placed.Count==expected.Count,"linked dimension count "+placed.Count);
            }
            doc.ClearSelection2(true);
            var iso=dr.CreateDrawViewFromModelView3(file,titles[7],.305,top,0);
            Check(iso!=null,"iso");iso.UseSheetScale=0;iso.ScaleDecimal=Math.Min(scale,.093/(box.Sum()*.001));iso.SetDisplayMode3(false,2,false,true);
            dr.ActivateView("");doc.ClearSelection2(true);
            Label190(doc,.016,.287,id.ToUpper()+"    /    "+(type==2?"ASSEMBLY":"PART"),.0045);
            Label190(doc,.205,.286,job.profile+"    /    A3    /    "+(us?"in":"mm")+"    /    "+(first?"FIRST":"THIRD")+" ANGLE    /    MAIN  "+scale.ToString("0.###")+":1",.0033);
            Label190(doc,.016,.015,(type==2?"FIXED SOURCE PLACEMENT    /    ":"NATIVE REBUILD    /    ")+job.sourceHash.Substring(0,12).ToUpper()+"    /    GEOMETRY REVIEW ONLY    /    NOT FOR RELEASE",.003);
            Rebuild190(doc);doc.ViewZoomtofit2();Save(doc,drw);
        }finally{if(doc!=null)Close(doc);if(app.GetDocumentCount()>0)Close(model);}
        InspectDrawing190(id,file,drw,expected);
    }
    static void PlaceThickness190(IView v,IDisplayDimension dd,IAnnotation an,IDimension dim){
        var b=(double[])v.GetOutline();
        bool vertical=b[2]-b[0]>b[3]-b[1];
        double paperLength=Math.Abs(dim.SystemValue*v.ScaleDecimal);
        bool outside=paperLength<.012;
        double cx=(b[0]+b[2])/2,cy=(b[1]+b[3])/2;
        double shift=outside?paperLength/2+.013:0;
        if(outside)dd.CenterText=false;
        double x=vertical?b[2]+.019:cx+shift;
        double y=vertical?cy+shift:b[3]+.018;
        Check(an.SetPosition2(x,y,0),"place thickness");
        Log("thickness sheet_mm="+(paperLength*1000)+" outside="+outside+" center="+dd.CenterText+" offset="+dd.OffsetText+" x="+x+" y="+y);
    }
    static void Relocate190(){
        var p=plan190.parts[0];
        string id=p.id;string root=System.Environment.GetEnvironmentVariable("TREE190_DRAWING");
        Check(Directory.Exists(root)&&plan190.parts.Length==1,"requires isolated single part");
        var model=Local190(id,"SLDPRT");var drw=Local190(id,"SLDDRW");
        string source=Path.Combine(root,Path.GetFileName(model));string sheet=Path.Combine(root,Path.GetFileName(drw));
        string previous=Hash190(source);string prior=Hash190(sheet);
        File.Copy(source,model,false);File.Copy(sheet,drw,false);
        var doc=Read190(drw,3);
        try{
            var dr=(IDrawingDoc)doc;CheckSettings(doc);int count=0;
            foreach(var v in Views(dr)){
                var link=(IModelDoc2)v.ReferencedDocument;
                Check(link!=null&&String.Equals(link.GetPathName(),model,StringComparison.OrdinalIgnoreCase),"external model");
                foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
                    var an=(IAnnotation)dd.GetAnnotation();if(an.Visible==3)continue;
                    var dim=(IDimension)dd.GetDimension2(0);
                    if(!dim.FullName.StartsWith("Thickness@")||Math.Abs(dim.SystemValue*v.ScaleDecimal)>=.012)continue;
                    Check(!an.IsDangling()&&!dd.GetOverride()&&dd.ShowDimensionValue,"untrusted dimension");
                    PlaceThickness190(v,dd,an,dim);count++;
                }
            }
            Check(count==1,"nonunique thickness");Rebuild190(doc);
            doc.SetSaveFlag();SafeSave190(doc);
        }finally{Close(doc);}
        InspectDrawing190(id,model,drw,Dims190(p));
        Check(Hash190(source)==previous&&Hash190(model)==previous&&Hash190(sheet)==prior,"source drift");
    }
    static void InspectDrawing190(string id,string file,string drw,Dictionary<string,double> expected){
        var doc=Read190(drw,3);
        try{
            var dr=(IDrawingDoc)doc;CheckSettings(doc);
            var views=Views(dr).ToArray();Check(views.Length==4,"lost view");
            var paper=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();Check((paper[4]!=0)==first,"angle");
            var labels=new List<object>();var frames=new List<double[]>();var seen=new HashSet<string>();
            foreach(var v in views){
                var link=(IModelDoc2)v.ReferencedDocument;
                Check(link!=null&&String.Equals(link.GetPathName(),file,StringComparison.OrdinalIgnoreCase),"reference");
                var rect=(double[])v.GetOutline();
                Check(rect[0]>0&&rect[1]>0&&rect[2]<paper[5]&&rect[3]<paper[6],"outside paper");
                foreach(var b in frames)Check(b[2]<rect[0]||b[0]>rect[2]||b[3]<rect[1]||b[1]>rect[3],"overlap");
                frames.Add(rect);
                var dimensions=new List<object>();
                foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
                    var an=(IAnnotation)dd.GetAnnotation();if(an.Visible==3)continue;
                    var dim=(IDimension)dd.GetDimension2(0);var key=String.Join("@",dim.FullName.Split('@').Take(2));
                    Check(expected.ContainsKey(key)&&seen.Add(key)&&an.Visible==1&&!an.IsDangling()&&!dd.GetOverride()&&dd.ShowDimensionValue,"unexpected or detached label");
                    var q=(IDimension)link.Parameter(key);Near(q.SystemValue*1000,expected[key],"model dim");Near(dim.SystemValue*1000,expected[key],"drawing dim");
                    var display=(IDisplayData)an.GetDisplayData();
                    var texts=Enumerable.Range(0,display.GetTextCount()).Select(j=>display.GetTextAtIndex(j)).ToArray();
                    var textPos=Enumerable.Range(0,display.GetTextCount()).Select(j=>display.GetTextPositionAtIndex(j)).ToArray();
                    var ink=Enumerable.Range(0,display.GetLineCount()).Select(j=>display.GetLineAtIndex(j)).ToArray();
                    if(key.StartsWith("Thickness@")&&Math.Abs(dim.SystemValue*v.ScaleDecimal)<.012){
                        bool vertical=rect[2]-rect[0]>rect[3]-rect[1];
                        var extension=ink.Cast<double[]>().Where(a=>a.Length>=7&&Math.Abs(a[vertical?2:1]-a[vertical?5:4])<1e-8&&Math.Abs(a[vertical?1:2]-a[vertical?4:5])>.001).ToList();
                        Check(extension.Count>=2&&textPos.Length==1,"short-dimension witnesses");
                        double witness=extension.Max(a=>a[vertical?2:1]);
                        double start=((double[])textPos[0])[vertical?1:0];
                        Check(start-witness>.002,"short dimension intersects witness");
                        Log("short dimension text start gap mm="+(start-witness)*1000);
                    }
                    dimensions.Add(new{id=key,textPos,ink,display=texts,mm=dim.SystemValue*1000,raw_m=dim.SystemValue,unitCode=dd.GetUseDocUnits()?doc.Extension.GetUserPreferenceInteger(47,0):dd.GetUnits(),position=an.GetPosition()});
                }
                labels.Add(new{name=v.GetName2(),dimensions,orientation=v.GetOrientationName(),outline=rect,scale=v.ScaleDecimal,position=v.Position,transform=(double[])v.ModelToViewTransform.ArrayData,configuration=v.ReferencedConfiguration});
            }
            Check(seen.Count==expected.Count,"missing dimension");
            Record(id+"-views",new{approved=false,profile=job.profile,projection=job.projection,source=Path.GetFileName(file),paper,views=labels});
            Save(doc,Local190(id,"dxf"));Save(doc,Local190(id,"pdf"));
        }finally{Close(doc);}
    }
}
