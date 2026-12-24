using System;
using System.IO;
using System.Linq;
using SolidWorks.Interop.sldworks;
internal partial class Native{
 static void Cold(string[] args){
   foreach(var j in js.Deserialize<Assemblage[]>(File.ReadAllText(args[2]))){
    Check(j.name==Path.GetFileName(j.name)&&!j.name.Contains(".."),"job");
    home=Path.Combine(outdir,j.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
    foreach(var f in Directory.GetFiles(Path.Combine(args[3],j.name),"*.SLD*")){
     var actual=f;
     if(args.Length>4&&j.name=="Twin"&&f.ToUpperInvariant().EndsWith(".SLDDRW"))actual=Path.Combine(args[4],Path.GetFileName(f));
     File.Copy(actual,Path.Combine(home,Path.GetFileName(f)));
    }
    var file=Path.Combine(home,j.name+".SLDASM");
    int e=0,w=0,start=-1;
    var m=(IModelDoc2)app.OpenDoc6(file,2,65,"",ref e,ref w);
    try{
     Check(m!=null&&e==0&&(w==0||w==32),"open failed");
     Local(m,file);start=m.Extension.NeedsRebuild2;Log("COLD "+j.name+" warning="+w+" initial="+start);
     CheckAsm(m,j,"confirmed");Report("cold",new{e,w,start,after=m.Extension.NeedsRebuild2,pref=app.GetUserPreferenceIntegerValue(81)});
    }finally{if(m!=null)Close(m);}
    Check(app.GetDocumentCount()==0,"still open");
    var sheet=Open(Path.ChangeExtension(file,".SLDDRW"),3);
    try{
      Rebuild(sheet);Report("drawing",ReadDrawing(sheet,file));var v=Views((IDrawingDoc)sheet).Skip(1).First();
      var count=Arr(((ISketch)v.GetSketch()).GetSketchSegments()).Cast<ISketchSegment>().Where(t=>t.Layer==DrawLayer).Count();
      Log("MANAGED "+j.name+" "+count+" hidden "+v.GetHiddenEdgeCount());Check(count==v.GetHiddenEdgeCount(),"lost managed edges");
      if(args.Length>4&&j.name=="Twin")Check(count==48,"missing profile replacements");
      Save(sheet,Path.Combine(home,"drawing.dxf"));Save(sheet,Path.Combine(home,"drawing.pdf"));
    }finally{Close(sheet);}
    Check(app.GetDocumentCount()==0,"still open");
   }
 }
}
