using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void UnitsRow(Spec p,string stage,params double[] solid){
    bool inch=m.Extension.GetUserPreferenceInteger(47,0)==3;
    var paths=new[]{"Outside@BlankSketch","RootDia@BlankSketch","Bore@PassageSketch","FaceWidth@Blank"};
    var expected=new[]{2*p.Tip,2*p.Root,24.0,24.0};
    for(int i=0;i<paths.Length;i++){
       var d=(IDimension)m.Parameter(paths[i]);
       double mm=d.SystemValue*1000,shown=d.GetUserValueIn(m),converted=shown*(inch?25.4:1);
       Log(String.Join("|",new[]{"UNITS",code,stage,inch?"in":"mm",paths[i],expected[i].ToString("R"),mm.ToString("R"),shown.ToString("R"),converted.ToString("R"),solid[i].ToString("R")}));
       Near(mm,expected[i],paths[i]+" mm",1e-8);Near(converted,expected[i],paths[i]+" conversion",1e-7);Near(solid[i],expected[i],paths[i]+" topology",1e-6);
    }
 }
 static void Cycles(Spec p,string stage,int rounds){
    for(int i=0;i<rounds;i++)foreach(bool inch in new[]{false,true}){
       Check(m.Extension.SetUserPreferenceInteger(263,0,inch?3:5),"change unit");Check(m.ForceRebuild3(false),"unit rebuild");
       var b=Solid(m);double dt=0,dr=0,db=0;int tips=0,roots=0;
       foreach(IFace2 f in (object[])b.GetFaces()){
         var s=(ISurface)f.GetSurface();if(!s.IsCylinder())continue;
         var d=((double[])s.CylinderParams)[6]*2000;
         if(Math.Abs(d-2*p.Tip)<.0001){dt=d;tips++;}else if(Math.Abs(d-2*p.Root)<.0001){dr=d;roots++;}else db=d;
       }
       Near(tips,p.z,"count tip");Near(roots,p.z,"count root");
       double x,y,z;Check(b.GetExtremePoint(0,0,1,out x,out y,out z),"width");
       UnitsRow(p,stage+(i+1),dt,dr,db,z*1000);
    }
 }

}
