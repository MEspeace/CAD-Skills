using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static void ReopenSheet(){
    Check(app.GetDocumentCount()==0,"drawings must reopen from disk");
    var doc=Open(sheet,3);
    try{
       Check(doc.ForceRebuild3(false),"drawing rebuild");
       VerifySettings(doc);
       var dr=(IDrawingDoc)doc;
       var props=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
       Near(props[0],us?2:8,"paper");Near(props[2]/props[3],1,"scale");
       Check((props[4]!=0)==first,"projection");Near(props[5],W,"paper W");Near(props[6],H,"paper H");
       var vv=Views(dr).ToArray();Check(vv.Length==4,"4 views");
       var seen=new HashSet<string>();
       for(int i=0;i<4;i++){
          var v=vv[i];
          var refdoc=(IModelDoc2)v.ReferencedDocument;
          Check(refdoc!=null&&String.Equals(refdoc.GetPathName(),part,StringComparison.OrdinalIgnoreCase),"wrong link "+v.GetReferencedModelName());
          Near(v.ScaleDecimal,i==3?.5:1,"view scale");
          double[] box=(double[])v.GetOutline();
          Check(box[0]>(i==3?.304:.01)&&box[2]<(i==3?W-.010:.304)&&box[1]>(i==3?.099:.010)&&box[3]<(i==3?H-.052:H-.010),"out of frame "+i+" "+String.Join(",",box));
          var ds=v.GetDisplayDimensions() as object[];
          if(ds==null)continue;
          foreach(IDisplayDimension dd in ds){
             var d=(IDimension)dd.GetDimension2(0);
             int index=Array.FindIndex(names,s=>s.Split('@')[0]==d.Name);
             Check(index>=0&&seen.Add(d.Name)&&!((IAnnotation)dd.GetAnnotation()).IsDangling(),"missing or detached dim "+d.Name);
             Near(d.SystemValue*1000,original[index],d.Name);
             if(d.Name=="HoleDia"){Log("storedPrefix "+dd.GetText(1));Check(dd.GetText(1)==(us?"4X ":"4-")+"<MOD-DIAM>","hole prefix");}
          }
       }
       Check(seen.Count==6,"6 linked dimensions");
       var front=(double[])vv[0].Position;var top=(double[])vv[1].Position;var side=(double[])vv[2].Position;
       Near(front[0],top[0],"top aligned");Near(front[1],side[1],"side aligned");
       Check((top[1]<front[1])==first&&side[0]>front[0],"view arrangement");
       Log("SHEET PASS "+code+" base="+standard+" units="+(us?"in":"mm")+" angle="+(first?"first":"third")+" paper_mm="+(W*1000)+"x"+(H*1000)+" resolvedViews=4 linkedDims=6 dangling=0");
       if(!audit)Save(doc,Path.ChangeExtension(sheet,".pdf"));
    }finally{Close(doc);}
 }
}
