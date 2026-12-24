using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {
 static double[] PointOnView(double[] p,IMathTransform local,IMathTransform screen){
    var a=(IMathPoint)((IMathUtility)app.GetMathUtility()).CreatePoint(p);
    if(local!=null)a=(IMathPoint)a.MultiplyTransform(local);
    return ((double[])((IMathPoint)a.MultiplyTransform(screen)).ArrayData).Take(2).Select(x=>x*1000).ToArray();
 }
 static double[] Apply(double[] point,double[] m){
   if(m==null)return point;
   return Enumerable.Range(0,3).Select(k=>m[9+k]+m[12]*(point[0]*m[k]+point[1]*m[k+3]+point[2]*m[k+6])).ToArray();
 }
 static double[][] CurveSample(ICurve pc,double start,double end,IMathTransform local,IMathTransform screen){
    var a=local==null?null:(double[])local.ArrayData;var b=(double[])screen.ArrayData;
    return Enumerable.Range(0,101).Select(i=>Apply(Apply((double[])pc.Evaluate2(start+(end-start)*i/100.0,0),a),b).Take(2).Select(x=>x*1000).ToArray()).ToArray();
 }
 static double Diff(double[] a,double[] b){return Math.Max(Math.Abs(a[0]-b[0]),Math.Abs(a[1]-b[1]));}
}
