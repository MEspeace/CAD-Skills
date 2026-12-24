using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 static void EdgeRel(object p,IEdge edge,string rel){
    m.ClearSelection2(true);Pick(p,false);Check(((IEntity)edge).Select4(true,null),"select edge");
    m.SketchAddConstraints("sg"+rel);m.ClearSelection2(true);
 }
 static void Seat(){
    var edges=((object[])Solid(m).GetEdges()).Cast<IEdge>().ToArray();
    var cross=edges.First(e=>{
       var a=(double[])e.GetCurveParams2();return Math.Abs(a[0]-a[3])>.07999&&Math.Abs(a[1]-.064)<1e-6&&a[2]>.0169;
    });
    var side=edges.First(e=>{
       var a=(double[])e.GetCurveParams2();return Math.Abs(a[1]-a[4])>.05599&&Math.Abs(a[0]-.040)<1e-6&&a[2]>.0169;
    });
    Begin();var boss=Circle(0,64,80);
    EdgeRel(Center(boss),cross,"ATMIDDLE");
    EdgeRel(boss,side,"TANGENT");
    End("Housing","SeatWidth",48,false,6);
    var ring=((object[])Solid(m).GetEdges()).Cast<IEdge>().First(e=>{
       var c=(ICurve)e.GetCurve();if(!c.IsCircle())return false;
       var a=(double[])c.CircleParams;return a[2]>.0239&&Math.Abs(a[6]-.04)<1e-5;
    });
    Begin();var bore=Circle(0,64,52);EdgeRel(bore,ring,"CONCENTRIC");
    Dim("SeatDia",bore,55,83);End("BearingBore",null,10,true,9);
 }

}
