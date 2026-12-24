using System;
using System.IO;
using System.Linq;
using SolidWorks.Interop.sldworks;

internal partial class Native {
 // Only the temporary, private pair in this test job may be changed.
 static void Fault156(string name){
    string file=Path.ChangeExtension(path,".SLDDRW");
    Check(Path.GetDirectoryName(path)==home&&Path.GetDirectoryName(file)==home,"unsafe test target");
    var part=Open(path,1);var title=part.GetTitle();
    try{
      var doc=Open(file,3);
      try{
         Check(doc.ForceRebuild3(false),"test rebuild");
         var vf=Views((IDrawingDoc)doc).First();
         var linked=(IModelDoc2)vf.ReferencedDocument;
         Check(linked!=null&&String.Equals(linked.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"wrong copied part");
         var dd=((object[])vf.GetDisplayDimensions()).Cast<IDisplayDimension>().Single(d=>d.GetDimension2(0).Name=="CentralDia");
         var ann=(IAnnotation)dd.GetAnnotation();Check(ann.Visible==1,"not initially visible");
         ann.Visible=3;Check(doc.ForceRebuild3(false)&&ann.Visible==3,"not hidden");Resave(doc);
      }finally{Close(doc);}
    }finally{if(app.GetDocumentCount()>0)app.CloseDoc(title);}
    var bad=Open(file,3);
    try{
       var front=Views((IDrawingDoc)bad).First();
       Check(bad.ForceRebuild3(false)&&String.Equals(((IModelDoc2)front.ReferencedDocument).GetPathName(),path,StringComparison.OrdinalIgnoreCase),"test reload");
       var dims0=((object[])front.GetDisplayDimensions()).Cast<IDisplayDimension>();
       Check(!dims0.Any(d=>d.GetDimension2(0).Name=="CentralDia"&&((IAnnotation)d.GetAnnotation()).Visible==1),"corruption not persistent");
       Save(bad,Path.Combine(home,"wrong.dxf"));Save(bad,Path.Combine(home,"wrong.pdf"));
    }finally{Close(bad);if(app.GetDocumentCount()>0)app.CloseDoc(title);}
 }
}
