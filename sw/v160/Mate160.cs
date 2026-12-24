using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static Dictionary<int,IComponent2> components=new Dictionary<int,IComponent2>();
 static string Key(int i){return "Member"+i.ToString("00");}
 static void Import160(string source){
   for(int i=0;i<spec.count;i++){
      int err=0;string file=Path.Combine(source,Key(i)+".step");
      var seed=System.Environment.GetEnvironmentVariable("SW160_CACHE");
      IModelDoc2 doc;
      if(!String.IsNullOrEmpty(seed)){
        string copy=Path.Combine(home,Key(i)+".SLDPRT");
        File.Copy(Path.Combine(seed,Key(i)+".SLDPRT"),copy);doc=Open(copy,1);
      }else doc=(IModelDoc2)app.LoadFile4(file,"r",app.GetImportFileData(file),ref err);
      Log("import "+i+" "+err);
      Check(doc!=null&&err==0,"STEP import");
      parts.Add(Key(i),doc);
      Check(doc.GetType()==1,"need isolated part");
      Log("solid "+Solid(doc).GetFaceCount());
      Settings(doc);Force160(doc);if(String.IsNullOrEmpty(seed))Save(doc,Path.Combine(home,Key(i)+".SLDPRT"));else{doc.SetSaveFlag();Resave160(doc);}
   }
 }
 static void Shift160(IComponent2 c,double x,double y,double z){
    var data=new double[]{1,0,0,0,1,0,0,0,1,x/1000,y/1000,z/1000,1,0,0,0};
    c.Transform2=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(data);
 }
 static void Place160(int i,bool root,double dz){
    var asm=(IAssemblyDoc)mechanism;
    var doc=parts[Key(i)];
    var c=(IComponent2)asm.AddComponent5(doc.GetPathName(),0,"",true,doc.ConfigurationManager.ActiveConfiguration.Name,0,0,0);
    Check(c!=null,"member");components.Add(i,c);
    mechanism.ClearSelection2(true);
    if(c.IsFixed()){Check(c.Select4(false,null,false),"release");asm.UnfixComponent();mechanism.ClearSelection2(true);}
    Shift160(c,root?0:.45,root?0:-.31,root?0:dz);
    if(root){Check(c.Select4(false,null,false),"fix");asm.FixComponent();mechanism.ClearSelection2(true);}
    Check(c.IsFixed()==root,"placement state");
    Log("initial "+i+" "+String.Join(",",(double[])c.Transform2.ArrayData));
 }
 static IEntity Face160(int index,bool cylinder,double value,double[] center){
    var part=parts[Key(index)];var list=new List<IFace2>();
    foreach(IFace2 face in (object[])Solid(part).GetFaces()){
       var surf=(ISurface)face.GetSurface();
       if(cylinder&&surf.IsCylinder()){
          var a=(double[])surf.CylinderParams;
          if(Math.Abs(a[5])>.99999&&Math.Abs(a[6]*1000-value)<.0001&&Math.Abs(a[0]*1000-center[0])<.0001&&Math.Abs(a[1]*1000-center[1])<.0001)list.Add(face);
       }
       if(!cylinder&&surf.IsPlane()){
          var b=(double[])face.GetBox();
          if(Math.Abs(b[2]*1000-value)<.0001&&Math.Abs(b[5]*1000-value)<.0001)list.Add(face);
       }
    }
    Check(list.Count==1,"ambiguous face "+index+" "+value+" count="+list.Count);
    var selected=(IEntity)components[index].GetCorrespondingEntity(list[0]);
    Check(selected!=null,"assembly face selection");
    return selected;
 }
 static IMate2 Mate160(Pair160 m1,bool cylinder,bool conflict=false){
    if(m1.registration&&!cylinder)return Register160(m1);
    var a=Face160(m1.parent,cylinder,cylinder?m1.ra:m1.za,m1.center);
    var b=Face160(m1.child,cylinder,cylinder?m1.rb:m1.zb,m1.center);
    var asm=(IAssemblyDoc)mechanism;
    int status=0;double value=conflict?.0006:(cylinder?0:m1.gap/1000);
    int type=cylinder?1:value<1e-8?0:5;
    mechanism.ClearSelection2(true);
    var sd=(ISelectData)((ISelectionMgr)mechanism.SelectionManager).CreateSelectData();sd.Mark=1;
    Check(a.Select4(false,(SelectData)sd)&&b.Select4(true,(SelectData)sd),"pick");
    var mate=(IMate2)asm.AddMate5(type,2,type==5&&m1.zb>m1.za,value,value,value,0,0,0,0,0,false,cylinder,0,out status);
    conflictStatus=status;
    Log("MATE type="+type+" status="+status+" obj="+(mate!=null));
    mechanism.ClearSelection2(true);
    if(!conflict)Check(mate!=null&&status==1,"mate error "+status);
    return mate;
 }
 static IMate2 Register160(Pair160 edge){
    // Explicitly preserve the shared STEP origin only in the opt-in fixture study.
    mechanism.ClearSelection2(true);
    foreach(int n in new[]{edge.parent,edge.child}){
       var plane=Tree(parts[Key(n)]).First(f=>f.GetTypeName2()=="RefPlane");
       var f2=components[n].FeatureByName(plane.Name);
       Check(f2!=null&&f2.Select2(n!=edge.parent,1),"select shared datum");
    }
    int status=0;
    var result=(IMate2)((IAssemblyDoc)mechanism).AddMate5(0,2,false,0,0,0,0,0,0,0,0,false,false,0,out status);
    mechanism.ClearSelection2(true);Check(result!=null&&status==1,"datum mate "+status);return result;
 }
 static void Solve160(){
   mechanism=New("gb_assembly.asmdot");Settings(mechanism);components.Clear();
   Place160(spec.@base,true,0);
   foreach(var edge in spec.pairs){
     Place160(edge.child,false,(edge.zb-edge.za)<0?-.04:.04);
     Mate160(edge,true);var axial=Mate160(edge,false);Force160(mechanism);
     var c=components[edge.child];
     if(Math.Abs(((double[])c.Transform2.ArrayData)[11])>1e-7&&edge.gap>1e-7&&axial.CanBeFlipped){
       Log("signed axial correction");axial.Flipped=!axial.Flipped;Force160(mechanism);
     }
     Check(!c.IsFixed()&&c.GetConstrainedStatus()==3,"not solved");
     var solved=(double[])c.Transform2.ArrayData;
     Check(Math.Abs(solved[9])+Math.Abs(solved[10])+Math.Abs(solved[11])<.0000001,"signed axial drift");
     Log("SOLVED "+edge.child+" state="+c.GetConstrainedStatus()+" fixed="+c.IsFixed()+" M="+String.Join(",",(double[])c.Transform2.ArrayData));
   }
   Force160(mechanism);mechanism.ViewZoomtofit2();Save(mechanism,Path.Combine(home,spec.name+".SLDASM"));
 }
 static void RunCase(string mode){
    if(mode=="hq"){ExportProbe160();return;}
    if(mode=="cold"||mode=="conflict"||mode=="overlap"){Replay160(mode);return;}
    var source=System.Environment.GetEnvironmentVariable("SW160_SOURCE");
    Import160(source);Solve160();
    if(mode=="registered"){
       Save(mechanism,Path.Combine(home,"assembly.step"));Read160();return;
    }
    Make160();Inspect160();
 }
}
