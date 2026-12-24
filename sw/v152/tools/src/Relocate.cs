using System;
using System.IO;
using System.Linq;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 // Fresh copies are used so a test in this process does not mark a delivered file dirty.
 static void Relocate(string[] args){
   var root=Path.GetFullPath(args[2]);var config=Path.Combine(root,"assembly.json");
   if(File.Exists(config))foreach(var t in js.Deserialize<Assemblage[]>(File.ReadAllText(config))){
    if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
    Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[a-zA-Z0-9_-]+$"),"job");
    var path=Path.Combine(root,"assemblies",t.name);
    home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
    foreach(var p in Directory.GetFiles(path,"*.SLD*"))File.Copy(p,Path.Combine(home,Path.GetFileName(p)));
    var sheet=Open(Path.Combine(home,t.name+".SLDDRW"),3);
    try{
     Rebuild(sheet);var file=Path.Combine(home,t.name+".SLDASM");
     var model=Views((IDrawingDoc)sheet).Skip(1).First().ReferencedDocument;
     Local(model,file);CheckAsm(model,t,"fresh");Report("sheet",ReadDrawing(sheet,file));
    }finally{Close(sheet);}
    Check(app.GetDocumentCount()==0,"assembly still loaded");Log("RELOCATED "+t.name);
   }
   foreach(var t in js.Deserialize<Target[]>(File.ReadAllText(Path.Combine(root,"repair.json")))){
    if(args.Length>3&&!args.Skip(3).Contains(t.name))continue;
    Check(System.Text.RegularExpressions.Regex.IsMatch(t.name,@"^[a-zA-Z0-9_-]+$"),"job");
    var path=Path.Combine(root,"patched",t.name);
    home=Path.Combine(outdir,t.name);Directory.CreateDirectory(home);app.SetCurrentWorkingDirectory(home);
    foreach(var p in Directory.GetFiles(path,"*.SLD*"))File.Copy(p,Path.Combine(home,Path.GetFileName(p)));
    string part=Path.Combine(home,Path.GetFileName(t.file));Check(Hash(part)==t.part_hash,"revision change");
    var sheet=Open(Path.ChangeExtension(part,".SLDDRW"),3);
    try{Rebuild(sheet);Report("sheet",ReadDrawing(sheet,part));ValidatePatch(sheet,t);}
    finally{Close(sheet);}
    Check(app.GetDocumentCount()==0,"drawing still loaded");Log("RELOCATED "+t.name);
   }
 }
}
