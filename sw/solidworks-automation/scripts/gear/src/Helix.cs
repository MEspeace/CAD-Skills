using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

// Inputs and exact transverse geometry of a helical external gear. No SOLIDWORKS types, so tests can compile it alone.
// Inputs are normal values. The helix angle is held on the pitch cylinder. Lengths in mm, angles in radians unless named deg.
class Helix {
 public double mm,deg,helix,width,bore;
 public int z;
 public string hand;
 public const double MinHelix=5,MaxHelix=30,MaxTwistDeg=90;

 public double Alpha {get{return deg*Math.PI/180;}}
 public double Beta {get{return helix*Math.PI/180;}}
 public double Cos {get{return Math.Cos(Beta);}}
 public double AlphaT {get{return Math.Atan(Math.Tan(Alpha)/Cos);}}
 public double Mid {get{return .5*mm*z/Cos;}}
 public double Tip {get{return Mid+mm;}}
 public double Root {get{return Mid-1.25*mm;}}
 public double Base {get{return Mid*Math.Cos(AlphaT);}}
 public double Gap {get{return Math.PI/(2*z)-Math.Tan(AlphaT)+AlphaT;}}
 // Signed turn of the profile from z=0 to the far face, and the lead (0 for a spur gear).
 public double Twist {get{return (hand=="left"?-1:1)*width*Math.Tan(Beta)/Mid;}}
 public double Lead {get{return helix==0?0:2*Math.PI*Mid/Math.Tan(Beta);}}

 // Basic rack in the normal plane: addendum 1.25 m, tip radius 0.30 m, as in Spec.
 public double D {get{return .95*mm;}}
 public double K {get{return .30*mm;}}
 public double B {get{return mm*Math.PI/4-D*Math.Tan(Alpha)-K/Math.Cos(Alpha);}}
 public double G {get{return Math.PI/2-Alpha;}}
 public double Start {get{return Math.Tan(AlphaT)-(D+K*Math.Sin(Alpha))/(Base*Math.Sin(AlphaT));}}
 public double JoinR {get{return Base*Math.Sqrt(1+Start*Start);}}
 public double CurveEnd {get{return Math.Sqrt(Math.Pow((Tip+.25*mm)/Base,2)-1);}}

 // Root fillet. The transverse section of the rack stretches the tip circle to an ellipse (1/cos beta along
 // the pitch line). a is the angle on the normal tip circle, so this is the exact envelope, not an approximation.
 public double XY(double a,bool phase){
    double h=D+K*Math.Cos(a),x=Mid-h,y=h*Cos*Math.Tan(a);
    return phase?((B+K*Math.Sin(a))/Cos-y)/Mid+Math.Atan2(y,x):Math.Sqrt(x*x+y*y);
 }
 public double Fillet(double r){
    double a=0,b=G;
    for(int i=0;i<50;i++){double q=(a+b)/2;if(XY(q,false)<r)a=q;else b=q;}
    return XY((a+b)/2,true);
 }
 public double Inv(double r){
    double t=Math.Sqrt(Math.Max(0,r*r/(Base*Base)-1));
    return Gap+t-Math.Atan(t);
 }
 // Half angle of the tooth space at radius r, z=0. A space is centred on +X there.
 public double Half(double r){return r<JoinR?Fillet(r):Inv(r);}
 public double Area{
    get{
      double area=Math.PI*(Root*Root-bore*bore/4),rad=Root,angle=XY(0,true);
      for(int i=1;i<=16000;i++){
        bool fillet=i<=8000;
        double a=G*i/8000,r=fillet?XY(a,false):JoinR+(Tip-JoinR)*(i-8000)/8000;
        double q=fillet?XY(a,true):Inv(r);
        area+=(Math.PI-z*(angle+q)*.5)*(r*r-rad*rad);rad=r;angle=q;
      }
      return area;
    }
 }
 public double Volume {get{return Area*width;}}
 public double TipThickness {get{return 2*Tip*(Math.PI/z-Inv(Tip));}}

 public static void Need(bool ok,string what){if(!ok)throw new ArgumentException("Refused: "+what);}
 public Helix Checked(){
    foreach(double v in new[]{mm,deg,helix,width,bore})Need(!Double.IsNaN(v)&&!Double.IsInfinity(v),"inputs must be finite numbers");
    Need(mm>0&&width>0&&bore>0,"module, width and bore must be positive");
    Need(z>=6&&z<=200,"teeth must be 6 to 200");
    Need(hand=="left"||hand=="right","hand must be left or right");
    Need(deg>=14.5&&deg<=25,"normal pressure angle must be 14.5 to 25 deg");
    Need(helix==0||helix>=MinHelix&&helix<=MaxHelix,"helix angle must be 0 or "+MinHelix+" to "+MaxHelix+" deg");
    Need(Math.Abs(Twist)*180/Math.PI<=MaxTwistDeg,"the teeth turn more than "+MaxTwistDeg+" deg over the width");
    Need(B>0,"the rack tip has no flat left");
    Need(Start>0,"undercut, use more teeth or a larger helix angle");
    Need(TipThickness>=.2*mm,"tooth tip thinner than 0.2 module");
    double outer=Tip+.25*mm,q=Inv(outer);
    Need(q<Math.PI/z&&outer*Math.Cos(q)>Tip,"the cutting profile does not close outside the tip circle");
    Need(bore<=2*Root-2*mm,"bore larger than root diameter minus 2 modules");
    return this;
 }
 public Helix Mate(int teeth,double hole){
    var g=(Helix)MemberwiseClone();g.z=teeth;g.bore=hole;g.hand=hand=="left"?"right":"left";return g.Checked();
 }
 static string N(double v){return v.ToString("R",CultureInfo.InvariantCulture);}
 public string Name {get{return "Gear-M"+N(mm)+"-Z"+z+"-B"+N(helix)+(helix==0?"":"-"+hand);}}
 public override string ToString(){return "teeth="+z+" module_mm="+N(mm)+" pressure_deg="+N(deg)+" helix_deg="+N(helix)+" hand="+hand+" width_mm="+N(width)+" bore_mm="+N(bore);}

 // cad-skills-ops/1, the same three operations the other part records use.
 public string Record(){
    return "{\"schema\":\"cad-skills-ops/1\",\"units\":\"mm\",\"calls\":[\n"+
      "  {\"op\":\"Start\",\"args\":[]},\n"+
      "  {\"op\":\"Gear\",\"args\":[{\"teeth\":"+z+",\"module_mm\":"+N(mm)+",\"pressure_deg\":"+N(deg)+",\"helix_deg\":"+N(helix)+",\"hand\":\""+hand+"\",\"width_mm\":"+N(width)+"}]},\n"+
      "  {\"op\":\"Round\",\"args\":[\"Passage\",\"Bore\","+N(bore)+",null,10,0,0,null,null]}\n]}\n";
 }
 // A spur gear has no hand, so the record form cannot describe it.
 public string WriteRecord(string folder){
    if(helix==0)return null;
    string file=Path.Combine(folder,Name+".calls.json");
    using(var s=new FileStream(file,FileMode.CreateNew))using(var w=new StreamWriter(s))w.Write(Record());
    return file;
 }

 // key=value inputs. Unknown, repeated or missing keys stop before anything is written or started.
 public static Dictionary<string,string> Fields(IEnumerable<string> args,params string[] optional){
    var known=new[]{"teeth","module_mm","pressure_deg","helix_deg","hand","width_mm","bore_mm"};
    var d=new Dictionary<string,string>();
    foreach(string a in args){
       int i=a.IndexOf('=');string k=i<0?a:a.Substring(0,i);
       Need(i>0&&(known.Contains(k)||optional.Contains(k)),"unknown input "+a);
       Need(!d.ContainsKey(k),"repeated input "+k);d[k]=a.Substring(i+1);
    }
    if(!d.ContainsKey("pressure_deg"))d["pressure_deg"]="20";
    if(!d.ContainsKey("hand")&&d.ContainsKey("helix_deg")&&Num(d,"helix_deg")==0)d["hand"]="right";
    foreach(string k in known)Need(d.ContainsKey(k),"missing input "+k);
    return d;
 }
 public static double Num(Dictionary<string,string> d,string k){
    double v;Need(Double.TryParse(d[k],NumberStyles.Float,CultureInfo.InvariantCulture,out v),k+" is not a number");return v;
 }
 public static int Int(Dictionary<string,string> d,string k){
    int v;Need(Int32.TryParse(d[k],NumberStyles.None,CultureInfo.InvariantCulture,out v),k+" is not a whole number");return v;
 }
 public static Helix Parse(Dictionary<string,string> d){
    return new Helix{mm=Num(d,"module_mm"),z=Int(d,"teeth"),deg=Num(d,"pressure_deg"),helix=Num(d,"helix_deg"),
      hand=d["hand"],width=Num(d,"width_mm"),bore=Num(d,"bore_mm")}.Checked();
 }
}
