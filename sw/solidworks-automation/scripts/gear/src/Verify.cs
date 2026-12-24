using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void CheckDoc(IModelDoc2 doc){
    var e=doc.Extension;
    Near(e.GetUserPreferenceInteger(13,0),std,"standard");
    Near(e.GetUserPreferenceInteger(263,0),us?3:5,"units");
    Near(e.GetUserPreferenceInteger(47,0),us?3:0,"linear");
    string v,q;bool a,b;
    e.get_CustomPropertyManager("").Get6("MI_Profile",false,out v,out q,out a,out b);
    Check(q==code,"profile "+q);
 }
 static double DimRead(string name,double mult=1000){
    var d=(IDimension)m.Parameter(name);Check(d!=null,"missing dimension "+name);
    return d.SystemValue*mult;
 }
 static void Validate(Spec p,string stage,int samples){
    Check(m.ForceRebuild3(false),"part rebuild "+stage);CheckDoc(m);
    var eq=m.GetEquationMgr();
    Check(eq.GetCount()==25&&eq.GetDisabledEquationCount()==0&&!eq.LinkToFile,"native equations");
    Near(eq.get_Value(0),p.mm,"mm");Near(eq.get_Value(1),p.z,"z");Near(eq.get_Value(2),p.deg,"pressure");
    Near(eq.get_Value(4),p.Base,"base");Near(eq.get_Value(6),p.Gap,"phase");
    Near(DimRead("D1@TeethArray",1),p.z,"tooth count");
    Near(DimRead("D3@TeethArray",1),2*Math.PI,"spacing");
    Near(DimRead("Outside@BlankSketch"),p.Tip*2,"outside");Near(DimRead("RootDia@BlankSketch"),p.Root*2,"root");
    Near(DimRead("Rb@Q"),p.Base,"base radius");Near(DimRead("Phase@Q")/25.4,p.Gap,"involute phase");
    Near(DimRead("FaceWidth@Blank"),24,"width");Near(DimRead("U@Q"),25.4,"inch datum",1e-10);
    Near(DimRead("Bore@PassageSketch"),24,"bore");
    var names=new[]{"Q","BlankSketch","Blank","ToothSpaceSketch","ToothSpace","TeethArray","PassageSketch","Passage"};
    var features=Tree(m).Where(f=>names.Contains(f.Name)).ToArray();
    Check(features.Select(f=>f.Name).SequenceEqual(names),"tree "+String.Join(",",features.Select(f=>f.Name)));
    foreach(var f in features){
       bool warning; int e=f.GetErrorCode2(out warning);
       Check(e==0&&!warning&&!f.IsSuppressed(),f.Name+" error "+e);
       if(f.GetTypeName2()=="ProfileFeature")Near(((ISketch)f.GetSpecificFeature2()).GetConstrainedStatus(),3,"constraint "+f.Name);
    }
    var b=Solid(m);int n=b.GetFaceCount();Near(n,p.z*6+3,"BRep faces");
    int roots=0,tips=0,holes=0;double dTip=0,dRoot=0,dBore=0,axial=0;
    foreach(IFace2 f in (object[])b.GetFaces()){
       var surface=(ISurface)f.GetSurface();if(!surface.IsCylinder())continue;
       var c=(double[])surface.CylinderParams;double r=c[6]*1000;
       Near(c[0]*1000,0,"concentric");Near(c[1]*1000,0,"concentric");Near(Math.Abs(c[5]),1,"axis");
       if(Math.Abs(r-p.Root)<.00001){roots++;dRoot=2*r;continue;}
       if(Math.Abs(r-p.Tip)<.00001){tips++;dTip=2*r;continue;}
       Near(r,12,"bore");holes++;dBore=2*r;
       var ends=((object[])f.GetEdges()).Cast<IEdge>().Select(edge=>(ICurve)edge.GetCurve()).Where(curve=>curve.IsCircle()).Select(curve=>((double[])curve.CircleParams)[2]*1000).ToArray();
       axial=ends.Max()-ends.Min();Near(ends.Min(),0,"bore start");Near(ends.Max(),24,"bore depth");
    }
    Near(roots,p.z,"roots");Near(tips,p.z,"tips");Near(holes,1,"holes");
    UnitsRow(p,stage,dTip,dRoot,dBore,axial);
    double max=Flanks(b,p,samples);
    int status;var vals=(double[])m.Extension.GetMassProperties2(2,out status,false);
    Check(status==0,"mass properties");double actual=vals[3]*1e9;
    Log("MASS "+actual+" theoretical "+p.Volume+" relative "+Math.Abs(actual/p.Volume-1));
    Near(actual,p.Volume,"volume",p.Volume*.0003);
    Log("MODEL|"+code+"|"+stage+"|"+p.mm+"|"+p.z+"|"+p.deg+"|"+DimRead("Outside@BlankSketch")+"|"+DimRead("RootDia@BlankSketch")+"|"+p.Base+"|"+n+"|"+tips+"|"+roots+"|"+(8*p.z)+"|"+samples+"|"+max+"|"+actual+"|"+p.Volume);
 }
 static string LabelValues(Spec p){return "m  "+p.mm+" mm   /   Z  "+p.z+"   /   "+p.deg+" deg";}
 static void SheetCheck(Spec p,string stage,bool save,bool export){
    var doc=Open(sheet,3);
    try{
       var dr=(IDrawingDoc)doc;Check(doc.ForceRebuild3(false),"drawing rebuild");CheckDoc(doc);
       var sh=(ISheet)dr.GetCurrentSheet();var props=(double[])sh.GetProperties2();
       Near(props[0],us?2:8,"paper");Near(props[2]/props[3],1,"scale");
       Near(props[5],W,"W");Near(props[6],H,"H");Check((props[4]!=0)==first,"angle");
       var vv=Views(dr).ToArray();Check(vv.Length==4,"four views");
       var found=new HashSet<string>();
       var values=new Dictionary<string,double>{{"Outside",2*p.Tip},{"RootDia",2*p.Root},{"Bore",24},{"FaceWidth",24}};
       for(int i=0;i<vv.Length;i++){
          var v=vv[i];var rd=(IModelDoc2)v.ReferencedDocument;
          Check(rd!=null&&String.Equals(rd.GetPathName(),part,StringComparison.OrdinalIgnoreCase),"link "+v.GetReferencedModelName());
          var box=(double[])v.GetOutline();Log("BOX "+i+" "+String.Join(",",box));
          Check(box[0]>(i==3?.304:.010)&&box[2]<(i==3?W-.010:.304)&&box[1]>(i==3?.099:.010)&&box[3]<(i==3?H-.052:H-.010),"frame "+i);
          Near(v.ScaleDecimal,i==3?.8:1,"view scale");
          foreach(IDisplayDimension dd in v.GetDisplayDimensions() as object[]??new object[0]){
             var d=(IDimension)dd.GetDimension2(0);var an=(IAnnotation)dd.GetAnnotation();if(an.Visible==3)continue;
             var name=d.Name;Check(values.ContainsKey(name)&&found.Add(name)&&!an.IsDangling(),"dimension "+name);
             Near(d.SystemValue*1000,values[name],name+" ref",1e-8);
             var data=(IDisplayData)an.GetDisplayData();
             var rendered=String.Join(" ",Enumerable.Range(0,data.GetTextCount()).Select(u=>data.GetTextAtIndex(u)));
             Log("PAPER|"+code+"|"+stage+"|"+name+"|"+d.SystemValue.ToString("R")+"|"+rendered);
          }
       }
       var a=(double[])vv[0].Position;var b=(double[])vv[1].Position;var c=(double[])vv[2].Position;
       Near(a[0],b[0],"alignment");Near(a[1],c[1],"side alignment");Check((a[1]>b[1])==first&&a[0]<c[0],"projection");
       Check(found.Count==4,"visible dimensions "+String.Join(",",found));
       var header=(IView)dr.GetFirstView();bool valid=false;
       foreach(INote nt in header.GetNotes() as object[]??new object[0]){
          if(!nt.PropertyLinkedText.Contains("ModuleMM"))continue;
          var label=nt.GetText();Log("note "+nt.PropertyLinkedText+" => "+label);
          valid=label.Replace(" ","")==LabelValues(p).Replace(" ","");
       }
       Check(valid,"live title block");
       if(stage!="Update"&&!links){m=(IModelDoc2)vv[0].ReferencedDocument;Validate(p,stage,7);}
       if(save)Commit(doc);
       if(export)Save(doc,Path.ChangeExtension(sheet,".pdf"));
       Log("SHEET|"+code+"|"+stage+"|"+standard+"|"+(us?"in":"mm")+"|"+(first?"first":"third")+"|"+W*1000+"x"+H*1000+"|4|4|0|"+LabelValues(p));
    }finally{Close(doc);}
 }

}
