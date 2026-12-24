using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void Pair(string path,bool edit){
    string drpath=Path.ChangeExtension(path,".SLDDRW");
    string title=Path.GetFileName(path);
    if(!links){
       var model=Open(path,1);title=model.GetTitle();
       Verify(model,edit);
    }
    var doc=Open(drpath,3);
    try{
       var dr=(IDrawingDoc)doc;
       Check(doc.ForceRebuild3(false),"sheet rebuild");CheckSettings(doc);
       var prop=(double[])((ISheet)dr.GetCurrentSheet()).GetProperties2();
       Near(prop[0],us?2:8,"paper");Near(prop[2]/prop[3],1,"sheet scale");
       Near(prop[5],W,"W");Near(prop[6],H,"H");Check((prop[4]!=0)==first,"projection");
       var vv=Views(dr).ToArray();Check(vv.Length==4,"view count");
       var found=new HashSet<string>();
       for(int i=0;i<vv.Length;i++){
          var v=vv[i];var rd=(IModelDoc2)v.ReferencedDocument;
          Check(rd!=null&&String.Equals(rd.GetPathName(),path,StringComparison.OrdinalIgnoreCase),"reference "+v.GetReferencedModelName());
          var box=(double[])v.GetOutline();
          Log("VIEW "+i+" "+String.Join(",",box));
          Check(box[0]>(i==3?.304:.010)&&box[2]<(i==3?W-.010:.304)&&box[1]>(i==3?.099:.010)&&box[3]<(i==3?H-.052:H-.010),"outside frame "+i);
          Near(v.ScaleDecimal,i==3?(kind=="Case"?1.0/3:kind=="Gear"?.8:.5):1,"view scale");
          foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
             var d=(IDimension)dd.GetDimension2(0);var an=(IAnnotation)dd.GetAnnotation();
             if(an.Visible==3)continue;
             string n=d.Name;var p=pp.FirstOrDefault(u=>u.name==n);
             Check(p!=null&&found.Add(n)&&!an.IsDangling(),"dimension "+n);
             Near(d.SystemValue*1000,p.Value(edit),n+" linked");
             if(n=="MountDia"||n=="BoltDia")Check(dd.GetText(1).StartsWith(n=="BoltDia"?"6":"4"),"multiplicity");
          }
       }
       var a=(double[])vv[0].Position;var b=(double[])vv[1].Position;var c=(double[])vv[2].Position;
       Near(a[0],b[0],"front alignment");Near(a[1],c[1],"side alignment");
       Check((a[1]>b[1])==first&&a[0]<c[0],"orientation");
       Log("DETAIL "+String.Join(" ",found));Check(found.Count==pp.Count,"dimension count "+found.Count);
       Log("DRAWING|"+id+"|"+(edit?"edited":"original")+"|"+standard+"|"+(us?"in":"mm")+"|"+(first?"first":"third")+"|"+W*1000+"x"+H*1000+"|4|"+found.Count+"|0");
       if(!edit&&!audit)Save(doc,Path.ChangeExtension(path,".pdf"));
    }finally{Close(doc);if(app.GetDocumentCount()>0)app.CloseDoc(title);}
 }
 static void Run(){
    Plan();id=kind+"-"+code;
    Log("START "+id+" "+DateTime.Now);
    var dir=Path.Combine(outdir,code);var test=Path.Combine(outdir,"edits",code);
    part=Path.Combine(dir,id+".SLDPRT");sheet=Path.ChangeExtension(part,".SLDDRW");
    string copy=Path.Combine(test,id+".SLDPRT");
    if(!audit){
       Directory.CreateDirectory(dir);Directory.CreateDirectory(test);
       m=New("gb_part.prtdot");try{Build();Settings(m);}catch{Close(m);throw;}m.ForceRebuild3(false);Save(m,part);
       string title=m.GetTitle();
       Draw();if(app.GetDocumentCount()>0)app.CloseDoc(title);
    }
    Pair(part,false);
    if(!audit){
       File.Copy(part,copy);File.Copy(sheet,Path.ChangeExtension(copy,".SLDDRW"));
       m=Open(copy,1);Drive(m);
       int e=0,w=0;Check(m.Save3(1,ref e,ref w)&&e==0&&w==0,"save edit "+e+" "+w);Close(m);
    }
    if(!links)Pair(copy,true);Check(app.GetDocumentCount()==0,"close docs");
    Log("PASS "+id+" "+DateTime.Now);
 }
 static void Execute(string[] args){
    var rows=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string,ProfileRow>>(File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"editions.json")));
    string[] filters=args.Skip(1).ToArray();
    Check(filters.All(k=>rows.ContainsKey(k)||types.Contains(k)),"unknown profile or family");
    int errors=0;
    foreach(var kv in rows){
       if(filters.Any(k=>rows.ContainsKey(k))&&!filters.Contains(kv.Key))continue;
       code=kv.Key;Check(System.Text.RegularExpressions.Regex.IsMatch(code,@"^[A-Z]{2,3}-M$"),"profile path");
       std=kv.Value.@enum;standard=kv.Value.swBase;first=kv.Value.view=="first";us=kv.Value.unit=="in";W=us?.4318:.42;H=us?.2794:.297;
       foreach(var k in types){
          if(filters.Any(x=>types.Contains(x))&&!filters.Contains(k))continue;
          kind=k;
          try{Run();}catch(Exception e){
             Log("FAILED "+id+" "+e);errors++;
             if(app.GetDocumentCount()>0)app.CloseDoc(Path.GetFileName(sheet));
             if(app.GetDocumentCount()>0)app.CloseDoc(Path.GetFileName(part));
             Check(app.GetDocumentCount()==0,"remaining doc");
          }
       }
    }
    Check(errors==0,"failures "+errors);
 }

}
