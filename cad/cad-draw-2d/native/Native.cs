using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Autodesk.AutoCAD.Runtime;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using App=Autodesk.AutoCAD.ApplicationServices.Core.Application;
using Cad14Table=Autodesk.AutoCAD.DatabaseServices.Table;

namespace CadReview14 {
 public class Frame { public double[] at; public string text; public bool right; }
 public class Stroke180 {public bool across182;public string action;public string handle;public string layer;public string oldText;public string newText;public double[][] points;}
 public class Job {public double[] plotOrigin181;public string[] managedLayers181;public bool probe181;public bool census180;public Stroke180[] changes180;public int[] paper; public string tableStyle; public double rowHeight; public double tableFont; public double scale; public Frame[] frames; public string[][] rows; public double[] table; public double[] widths; }
 public class Commands {
    static Database DB{get{return App.DocumentManager.MdiActiveDocument.Database;}}
    static Autodesk.AutoCAD.EditorInput.Editor Ed{get{return App.DocumentManager.MdiActiveDocument.Editor;}}
    static string Root{get{return Path.GetDirectoryName(DB.Filename);}}
    static JavaScriptSerializer Json=new JavaScriptSerializer(){MaxJsonLength=16777216};
    static Point3d Pt(double[] p){return new Point3d(p[0],p[1],0);}
    static double[] Rect(Entity e){
        var a=e.GeometricExtents;return new double[]{a.MinPoint.X,a.MinPoint.Y,a.MaxPoint.X,a.MaxPoint.Y};
    }
    static Job Read(){return Json.Deserialize<Job>(File.ReadAllText(Path.Combine(Root,"plan.json"),Encoding.UTF8));}
    static void Add(Transaction tr, BlockTableRecord space,Entity e){
        space.AppendEntity(e);tr.AddNewlyCreatedDBObject(e,true);
    }
    static void Fail(System.Exception ex){Ed.WriteMessage("\nMC14_ERROR "+ex.ToString()+"\n");}
    [CommandMethod("MC14CREATE")] public void Generate(){
        try{
            var job=Read();
            using(var tr=DB.TransactionManager.StartTransaction()){
                var space=(BlockTableRecord)tr.GetObject(DB.CurrentSpaceId,OpenMode.ForWrite);
                var styles=(DimStyleTable)tr.GetObject(DB.DimStyleTableId,OpenMode.ForRead);
                var style=styles.Has("CNM_LINEAR")?styles["CNM_LINEAR"]:DB.Dimstyle;
                foreach(var f in job.frames){
                    var fc=new FeatureControlFrame();
                    fc.SetDatabaseDefaults();fc.Layer="dim";fc.DimensionStyle=style;
                    fc.Location=Pt(f.at);fc.Text=f.text;
                    Add(tr,space,fc);
                    if(f.right){double dx=f.at[0]-Rect(fc)[2];fc.TransformBy(Matrix3d.Displacement(new Vector3d(dx,0,0)));}
                }
                if(job.rows.Length!=0){
                    var tb=new Cad14Table();
                    tb.SetDatabaseDefaults();tb.TableStyle=DB.Tablestyle;tb.Layer=job.paper==null?"fine":"BOM";
                    tb.SetSize(job.rows.Length,job.widths.Length);tb.Position=Pt(job.table);
                    double height=job.rowHeight>0?job.rowHeight:9;
                    var textStyles=(TextStyleTable)tr.GetObject(DB.TextStyleTableId,OpenMode.ForRead);
                    double tabScale=job.paper!=null&&job.scale<0.1?1.0:job.scale;
                    tb.SetRowHeight(height*tabScale);tb.SetColumnWidth(25*tabScale);
                    tb.Cells.Borders.Horizontal.Margin=0.8*tabScale;tb.Cells.Borders.Vertical.Margin=0.5*tabScale;
                    for(int j=0;j<job.widths.Length;j++)tb.Columns[j].Width=job.widths[j]*tabScale;
                    for(int i=0;i<job.rows.Length;i++){
                        for(int j=0;j<job.rows[i].Length;j++){
                            var c=tb.Cells[i,j];c.Alignment=CellAlignment.MiddleCenter;
                            double font=(i==0?4:3.5);
                            if(i>1 && job.rows[i][j].Length*3.56+3>job.widths[j])font=2.5;
                            if(job.tableFont>0)font=job.tableFont;
                            if(!String.IsNullOrEmpty(job.tableStyle))c.TextStyleId=textStyles[job.tableStyle];
                            c.TextHeight=font*tabScale;c.TextString=job.rows[i][j];
                        }
                    }
                    // Reset row heights after applying text and cell margins. The initial
                    // call may retain oversized default-style rows on enlarged sheets.
                    tb.SetRowHeight(height*tabScale);
                    tb.GenerateLayout();Add(tr,space,tb);
                    // A template can impose model-unit minimum row heights before AutoCAD
                    // computes its final cell extents. Scale the editable table around its anchor.
                    if(tabScale!=job.scale)tb.TransformBy(Matrix3d.Scaling(job.scale/tabScale,Pt(job.table)));
                }
                tr.Commit();
            }
            Ed.Regen(); Ed.WriteMessage("\nMC14_CREATE_OK\n");
        }catch(System.Exception e){Fail(e);}
    }
    [CommandMethod("MC14VERIFY")] public void Verify(){
        try{
            var result=new List<object>();var opts=Read();bool census180=opts.census180;
            using(var tr=DB.TransactionManager.StartTransaction()){
                var space=(BlockTableRecord)tr.GetObject(DB.CurrentSpaceId,OpenMode.ForRead);
                foreach(ObjectId id in space){
                    var e=tr.GetObject(id,OpenMode.ForRead) as Entity;
                    if(e==null)continue;
                    var fc=e as FeatureControlFrame;var tb=e as Cad14Table;var d=e as Dimension;var t=e as DBText;
                    var h=e.Handle.ToString();
                    if(census180){
                        var layer180=(LayerTableRecord)tr.GetObject(e.LayerId,OpenMode.ForRead);
                        result.Add(new{kind="CENSUS",id=h,entity=e.GetRXClass().DxfName,layer=e.Layer,
                            visible=e.Visible&&!layer180.IsOff&&!layer180.IsFrozen&&layer180.IsPlottable,
                            weight=(int)e.LineWeight,stroke=e.Linetype,layerWeight=(int)layer180.LineWeight});
                    }
                    var br=e as BlockReference;
                    if(br!=null&&tb==null&&br.AttributeCollection.Count>0){
                        foreach(ObjectId item in br.AttributeCollection){
                            var ar=(AttributeReference)tr.GetObject(item,OpenMode.ForRead);
                            result.Add(new{kind="ATTRIB",id=ar.Handle.ToString(),block=h,tag=ar.Tag,value=ar.TextString,
                              font=ar.TextStyleName,height=ar.Height,visible=ar.Visible&&!ar.Invisible,
                              box=String.IsNullOrEmpty(ar.TextString)?null:Rect(ar)});
                        }
                    }
                    if(fc!=null){
                        result.Add(new{kind="FCF",id=h,text=fc.Text,at=new double[]{fc.Location.X,fc.Location.Y},box=Rect(e)});
                    }else if(tb!=null){
                        var rows=new List<string[]>();
                        for(int i=0;i<tb.Rows.Count;i++){
                            var row=new string[tb.Columns.Count];
                            for(int j=0;j<row.Length;j++)row[j]=tb.Cells[i,j].TextString;
                            rows.Add(row);
                        }
                        var styleId=tb.Cells[0,0].TextStyleId;
                        string tableStyle=styleId.HasValue&&!styleId.Value.IsNull?
                            ((TextStyleTableRecord)tr.GetObject(styleId.Value,OpenMode.ForRead)).Name:"";
                        result.Add(new{kind="TABLE",id=h,rows=rows,box=Rect(tb),layer=tb.Layer,style=tableStyle,
                            heights=Enumerable.Range(0,tb.Rows.Count).Select(i=>tb.Rows[i].Height).ToArray(),
                            widths=Enumerable.Range(0,tb.Columns.Count).Select(j=>tb.Columns[j].Width).ToArray(),
                            textHeight=tb.Cells[0,0].TextHeight});
                    }else if(d!=null){
                        // Preserve the layer lock. Measurements only, transaction is aborted below.
                        if(!((LayerTableRecord)tr.GetObject(d.LayerId,OpenMode.ForRead)).IsLocked)
                            tr.GetObject(id,OpenMode.ForWrite);
                        bool absent=d.DimBlockId.IsNull;
                        if(absent&&opts.probe181)result.Add(new{kind="UNRESOLVED",id=h,reason="DIM_BLOCK_MISSING"});
                        var g=absent?null:tr.GetObject(d.DimBlockId,OpenMode.ForRead) as BlockTableRecord;
                        var boxes=new List<double[]>();var values=new List<string>();
                        if(g!=null)foreach(ObjectId c in g){
                            var text=tr.GetObject(c,OpenMode.ForRead) as MText;
                            if(text==null)continue;
                            boxes.Add(Rect(text));values.Add(text.Text);
                        }
                        result.Add(new{kind="DIM",id=h,measure=d.Measurement,precision=d.Dimdec,
                            decimalMark=d.Dimdsep.ToString(),linearFactor=d.Dimlfac,style=d.DimensionStyleName,at=new double[]{d.TextPosition.X,d.TextPosition.Y},boxes=boxes,values=values,box=absent?null:Rect(e)});
                    }else if(t!=null)result.Add(new{kind="TEXT",id=h,text=t.TextString,box=Rect(t)});
                }
                tr.Abort();
            }
            File.WriteAllText(Path.Combine(Root,"measured.json"),Json.Serialize(result),new UTF8Encoding(false));
            Ed.WriteMessage("\nMC14_VERIFY_OK\n");
        }catch(System.Exception e){Fail(e);}
    }
    // Edits are applied only to a staged DWG. The source is never opened for writing.
    [CommandMethod("MC180PATCH")] public void Patch180(){
        try{
            var job=Read();var ops=job.changes180;
            if(ops==null||ops.Length<1||ops.Length>48||!job.census180)throw new InvalidDataException("empty or oversized change");
            var layers=new[]{"V01","V02","V03","V01-HID","V02-HID","V03-HID","V04-CUT","V04-BACK"};
            if(job.managedLayers181!=null){
                if(job.managedLayers181.Length>64||job.managedLayers181.Any(x=>String.IsNullOrWhiteSpace(x)||x.Contains("|")||x.Any(Char.IsControl)))throw new InvalidDataException("unsafe layer");
                layers=job.managedLayers181;
            }
            var used=new HashSet<string>();
            using(var tr=DB.TransactionManager.StartTransaction()){
                var space=(BlockTableRecord)tr.GetObject(DB.CurrentSpaceId,OpenMode.ForWrite);
                if(space.ObjectId!=((BlockTable)tr.GetObject(DB.BlockTableId,OpenMode.ForRead))[BlockTableRecord.ModelSpace])throw new InvalidDataException("modelspace required");
                foreach(var op in ops){
                    bool line=layers.Contains(op.layer);
                      if(job.managedLayers181!=null){
                          if(!line)throw new InvalidDataException("unbound layer");
                          var lt=(LayerTable)tr.GetObject(DB.LayerTableId,OpenMode.ForRead);
                          var l=(LayerTableRecord)tr.GetObject(lt[op.layer],OpenMode.ForRead);
                          if(l.IsLocked||l.IsFrozen||l.IsOff||!l.IsPlottable||l.IsDependent)throw new InvalidDataException("protected");
                      }
                    if(op.action=="arc182"&&line&&job.probe181&&job.managedLayers181!=null){
                            var xy=op.points;
                            if(xy==null||xy.Length!=3||xy.Any(p=>p.Length!=2||p.Any(n=>double.IsNaN(n)||double.IsInfinity(n)||Math.Abs(n)>1e9))||xy[1][0]<=0)
                                throw new InvalidDataException("arc");
                            var a=new Arc(Pt(xy[0]),xy[1][0],xy[1][1],xy[2][0]);
                            a.SetDatabaseDefaults();a.Layer=op.layer;a.Linetype="ByLayer";a.ColorIndex=256;a.LineWeight=LineWeight.ByLayer;
                            Add(tr,space,a);
                        }
                        else if(op.action=="bore182"&&line&&job.probe181&&job.managedLayers181!=null){
                            var xy=op.points;
                            if(xy==null||xy.Length!=2||xy.Any(p=>p.Length!=2||p.Any(n=>double.IsNaN(n)||double.IsInfinity(n)||Math.Abs(n)>1e9))||xy[1][0]<=0)
                                throw new InvalidDataException("circle");
                            var c=new Circle(Pt(xy[0]),Vector3d.ZAxis,xy[1][0]);
                            c.SetDatabaseDefaults();c.Layer=op.layer;c.Linetype="ByLayer";c.ColorIndex=256;c.LineWeight=LineWeight.ByLayer;
                            Add(tr,space,c);
                        }
                        else if(op.action=="add"&&line){
                        var pts=op.points;
                        if(pts==null||pts.Length<2||pts.Length>20000||pts.Any(p=>p.Length!=2||p.Any(n=>double.IsInfinity(n)||double.IsNaN(n)||Math.Abs(n)>1e9)))throw new InvalidDataException("vertices");
                        Entity e;
                        if(pts.Length==2)e=new Line(Pt(pts[0]),Pt(pts[1]));
                        else {
                            var path=new Polyline(pts.Length);
                            for(int i=0;i<pts.Length;i++)path.AddVertexAt(i,new Point2d(pts[i][0],pts[i][1]),0,0,0);
                            e=path;
                        }
                        e.SetDatabaseDefaults();e.Layer=op.layer;
                        if(op.across182 && e is Polyline)((Polyline)e).Plinegen=true;
                        e.ColorIndex=256;e.Linetype="ByLayer";e.LineWeight=LineWeight.ByLayer;
                        Add(tr,space,e);
                    }else{
                        if(!used.Add(op.handle))throw new InvalidDataException("duplicate edit");
                        var id=DB.GetObjectId(false,new Handle(Convert.ToInt64(op.handle,16)),0);
                        var e=(Entity)tr.GetObject(id,OpenMode.ForWrite);
                        if(e.OwnerId!=space.ObjectId||e.Layer!=op.layer)throw new InvalidDataException("scope");
                        if(op.action=="reshape"&&line&&e is Line){
                                var pts=op.points;
                                if(pts==null||pts.Length!=2||pts.Any(p=>p.Length!=2||p.Any(n=>double.IsInfinity(n)||double.IsNaN(n)||Math.Abs(n)>1e9)))throw new InvalidDataException("replacement endpoints");
                                var entity=(Line)e;
                                if(entity.StartPoint.DistanceTo(Pt(pts[0]))>.500001||entity.EndPoint.DistanceTo(Pt(pts[1]))>.500001)throw new InvalidDataException("shift");
                                entity.StartPoint=Pt(pts[0]);entity.EndPoint=Pt(pts[1]);
                            }
                            else if(op.action=="erase"&&line&&(e is Line||e is Polyline))e.Erase();
                            #if REVIEW_FIXTURES
                            else if(op.action=="omitArcTest"&&line&&job.probe181&&e is Arc)e.Erase();
                            else if(op.action=="omitCircleTest"&&line&&job.probe181&&e is Circle)e.Erase();
                            else if(op.action=="copyTest"&&line&&job.probe181&&e is Line){
                                Entity duplicate=(Entity)e.Clone();Add(tr,space,duplicate);
                            }
                        #endif
                            else if(op.action=="clearLiteral"&&job.managedLayers181!=null&&line&&e is Dimension){
                                var dim=(Dimension)e;
                                if(dim.DimensionText!=op.oldText || !System.Text.RegularExpressions.Regex.IsMatch(op.oldText,@"^[0-9]+([.,][0-9]+)?$"))
                                    throw new InvalidDataException("dimension scope");
                                dim.DimensionText="";dim.RecomputeDimensionBlock(true);
                            }
                            else if(op.action=="text"&&e is DBText&&(op.layer=="text"||job.managedLayers181!=null)){
                            var t=(DBText)e;
                            if(t.TextString!=op.oldText||String.IsNullOrWhiteSpace(op.newText)||op.newText.Length>60||
                               op.newText.Any(c=>Char.IsControl(c))||op.newText.Contains("%"))throw new InvalidDataException("text mismatch");
                            t.TextString=op.newText;
                        }else throw new InvalidDataException("unsupported repair");
                    }
                }
                tr.Commit();
            }
            Ed.Regen();Ed.WriteMessage("\nMC180_PATCH_OK\n");
        }catch(System.Exception e){Fail(e);}
    }
    [CommandMethod("MC14PLOT")] public void Plot(){
        var old=App.GetSystemVariable("BACKGROUNDPLOT");
        var priorUcs=Ed.CurrentUserCoordinateSystem;bool resetUcs=false;
        try{
            var p=Read();var f=Path.Combine(Root,"sheet.pdf");
            if(File.Exists(f))throw new IOException("file exists");
            App.SetSystemVariable("BACKGROUNDPLOT",0);
            int[] paper=p.paper??new int[]{420,297};
            int w=paper[0],h=paper[1];
            string[] sizes={"1189x841","841x594","594x420","420x297","297x210"};
            int k=Array.IndexOf(sizes,Math.Max(w,h)+"x"+Math.Min(w,h));
            if(k<0||!(p.scale>0))throw new InvalidDataException("unknown sheet or scale");
            var media="ISO_full_bleed_A"+k+"_("+Math.Max(w,h)+".00_x_"+Math.Min(w,h)+".00_MM)";
            if(k==0||k==1){
                using(var configured=new PlotSettings(true)){
                    var validator=PlotSettingsValidator.Current;
                    validator.SetPlotConfigurationName(configured,"DWG To PDF.pc3",null);
                    validator.RefreshLists(configured);
                    var formats=validator.GetCanonicalMediaNameList(configured);
                    if(!formats.Contains(media))media="ISO_full_bleed_A"+k+"_("+Math.Min(w,h)+".00_x_"+Math.Max(w,h)+".00_MM)";
                    if(!formats.Contains(media))throw new InvalidDataException("requested full bleed format unavailable");
                }
            }
            var origin=p.plotOrigin181==null?Point3d.Origin:Pt(p.plotOrigin181);
            // The host supplied model extents in WCS. -PLOT otherwise interprets them in the active UCS.
            if(p.plotOrigin181!=null){
                if(!DB.TileMode)throw new InvalidDataException("model tab required");
                using(var v=Ed.GetCurrentView()){
                    if((v.ViewDirection.GetNormal()-Vector3d.ZAxis).Length>1e-8||Math.Abs(v.ViewTwist)>1e-8||v.PerspectiveEnabled)
                        throw new InvalidDataException("unmapped view transform");
                }
                Ed.CurrentUserCoordinateSystem=Matrix3d.Identity;resetUcs=true;
            }
            Ed.Command("_.-PLOT","_Y","","DWG To PDF.pc3",media,
                "_M",w>h?"_L":"_P","_N","_W",origin,new Point3d(origin.X+w*p.scale,origin.Y+h*p.scale,0),
                "1="+p.scale.ToString(System.Globalization.CultureInfo.InvariantCulture),"0,0","_Y","monochrome.ctb","_Y","_A",f,"_N","_Y");
            if(!File.Exists(f))throw new IOException("plot missing");
            Ed.WriteMessage("\nMC14_PLOT_OK\n");
        }catch(System.Exception e){Fail(e);}finally{try{if(resetUcs)Ed.CurrentUserCoordinateSystem=priorUcs;}finally{App.SetSystemVariable("BACKGROUNDPLOT",old);}}
    }
 }
}
