using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public partial class Restore182 {
 public class AssemblyPlan{
    public string id{get;set;} public string source{get;set;} public string units{get;set;}
    public Member[] parts{get;set;}
 }
 public class Member{
    public string id{get;set;} public string kind{get;set;} public string anchor{get;set;}
    public double height{get;set;} public double d{get;set;} public double other{get;set;} public double head{get;set;}
    public double[] offset{get;set;}
 }
 static AssemblyPlan recipe;
 static Member root;
 static Dictionary<string,IComponent2> parts;
 static Member Sleeve(Member pin){return recipe.parts.Single(m=>m.kind=="sleeve"&&m.anchor==pin.anchor);}
 static Member Pin(Member sleeve){return recipe.parts.Single(m=>m.kind=="pin"&&m.anchor==sleeve.anchor);}
 static bool Eq(double x,double y){return Math.Abs(x-y)<.00001;}
 static void BindComponents(IModelDoc2 doc){
    var asm=(IAssemblyDoc)doc;parts=new Dictionary<string,IComponent2>();
    foreach(IComponent2 c in Values(asm.GetComponents(true))){
       var file=Path.GetFullPath(c.GetPathName());var name=Path.GetFileNameWithoutExtension(file);
       Need(Path.GetDirectoryName(file).Equals(folder,StringComparison.OrdinalIgnoreCase)&&!c.IsSuppressed()&&c.GetModelDoc2()!=null,"external member "+file);
       parts.Add(name,c);
    }
    Need(recipe.parts.Length==parts.Count&&recipe.parts.All(p=>parts.ContainsKey(p.id)),"occurrence count");
 }
 static void Pose(Member m,double[] state,double[] expected,bool fixedRoot){
    Need(state.Length==16&&Eq(state[8],1)&&Eq(state[12],1),"flipped or scaled "+m.id);
    Need(Math.Abs(state[2])+Math.Abs(state[5])+Math.Abs(state[6])+Math.Abs(state[7])<1e-7,"tilted axis");
    for(int j=0;j<3;j++)Need(Eq(state[j+9]*1000,expected[j]),"translation "+m.id+" axis "+j+" actual="+state[j+9]*1000+" expected="+expected[j]);
    if(fixedRoot)Need(Eq(state[0],1)&&Eq(state[4],1),"root rotation");
 }
 static IEntity Contact(Member m,bool cylindrical,double value,double x=0,double y=0){
    var comp=parts[m.id];var doc=(IModelDoc2)comp.GetModelDoc2();var bodies=Values(((IPartDoc)doc).GetBodies2(0,false));
    Need(bodies.Length==1,"single body required");
    var hits=new List<IFace2>();
    foreach(IFace2 f in Values(((IBody2)bodies[0]).GetFaces())){
       var s=(ISurface)f.GetSurface();
       if(cylindrical&&s.IsCylinder()){
           var q=(double[])s.CylinderParams;
           if(Eq(Math.Abs(q[5]),1)&&Eq(q[0]*1000,x)&&Eq(q[1]*1000,y)&&Eq(q[6]*2000,value))hits.Add(f);
       }else if(!cylindrical&&s.IsPlane()){
           var b=(double[])f.GetBox();
           if(Eq(b[2]*1000,value)&&Eq(b[5]*1000,value))hits.Add(f);
       }
    }
    Need(hits.Count==1,"nonunique face "+m.id+" "+value+" hits="+hits.Count);
    var selected=(IEntity)comp.GetCorrespondingEntity(hits.Single());
    Need(selected!=null,"missing corresponding entity");
    return selected;
 }
 static void AddMate(IModelDoc2 doc,IEntity first,IEntity second,bool axis){
    int status=0;doc.ClearSelection2(true);
    var sel=(ISelectData)((ISelectionMgr)doc.SelectionManager).CreateSelectData();sel.Mark=1;
    Need(first.Select4(false,(SelectData)sel)&&second.Select4(true,(SelectData)sel),"select contact");
    var m=(IMate2)((IAssemblyDoc)doc).AddMate5(axis?1:0,2,false,0,0,0,0,0,0,0,0,false,false,0,out status);
    Log("mate kind="+(axis?"axis":"plane")+" result="+status);
    doc.ClearSelection2(true);Need(m!=null&&status==1&&m.GetMateEntityCount()==2,"mate failure "+status);
 }
 static void Release(IModelDoc2 doc,Member m){
    var c=parts[m.id];doc.ClearSelection2(true);
    Need(c.IsFixed()&&c.Select4(false,null,false),"nonfixed source member");
    ((IAssemblyDoc)doc).UnfixComponent();doc.ClearSelection2(true);Need(!c.IsFixed(),"could not unfix");
 }
 static void Mate(IModelDoc2 doc,bool swap=false){
    BindComponents(doc);
    Need(parts[root.id].IsFixed(),"unfixed base");
    foreach(var m in recipe.parts)Pose(m,(double[])parts[m.id].Transform2.ArrayData,m.offset,m==root);
    foreach(var pin in recipe.parts.Where(p=>p.kind=="pin")){
       var sleeve=Sleeve(pin);var x=pin.offset[0];var y=pin.offset[1];
       Need(Eq(sleeve.other,pin.d)&&Eq(sleeve.offset[0],x)&&Eq(sleeve.offset[1],y),"concentric mismatch");
       Need(Eq(sleeve.offset[2]-sleeve.height,root.offset[2])&&Eq(pin.offset[2]-pin.head,sleeve.offset[2]),"non-contact stack");
       Release(doc,sleeve);Release(doc,pin);
       AddMate(doc,Contact(root,false,0),Contact(sleeve,false,-sleeve.height),false);
       AddMate(doc,Contact(sleeve,false,0),Contact(pin,false,-pin.head),false);
       if(swap){
           var wrong=recipe.parts.Single(q=>q.kind=="pin"&&q!=pin&&Eq(q.d,pin.d));
           x=wrong.offset[0];y=wrong.offset[1];
       }
       AddMate(doc,Contact(root,true,pin.d,x,y),Contact(pin,true,pin.d),true);
       AddMate(doc,Contact(pin,true,pin.d),Contact(sleeve,true,sleeve.other),true);
       Rebuild(doc);
       if(swap)continue;
       Pose(pin,(double[])parts[pin.id].Transform2.ArrayData,pin.offset,false);
       Pose(sleeve,(double[])parts[sleeve.id].Transform2.ArrayData,sleeve.offset,false);
    }
    Rebuild(doc);
 }
 static void InspectAssembly(IModelDoc2 doc,string id,double shift){
    BindComponents(doc);Rebuild(doc);int relations=0;var rows=new List<object>();
    var test=recipe.parts.First(p=>p.kind=="sleeve");
    foreach(var model in recipe.parts){
        var c=parts[model.id];var trans=(double[])c.Transform2.ArrayData;
        var expected=(double[])model.offset.Clone();
        if(model==test||model==Pin(test))expected[2]+=shift;
        Pose(model,trans,expected,model==root);
        Need(c.IsFixed()==(model==root),"only root may be fixed");
        var pairs=new List<object>();int axial=0,planes=0;
        foreach(IMate2 m in Values(c.GetMates())){
            Need(m.GetMateEntityCount()==2,"arity");
            var owners=Enumerable.Range(0,2).Select(j=>Path.GetFileNameWithoutExtension(m.MateEntity(j).ReferenceComponent.GetPathName())).ToList();
            Need(owners.Contains(model.id),"foreign mate");
            if(m.Type==1)axial++;else if(m.Type==0)planes++;else throw new Exception("unexpected relation");
            pairs.Add(new{kind=m.Type,alignment=m.Alignment,owners});
            relations++;
        }
        int wantPlanes=model==root?(parts.Count-1)/2:model.kind=="sleeve"?2:1;
        int wantAxes=model==root?(parts.Count-1)/2:model.kind=="sleeve"?1:2;
        Need(wantAxes==axial&&wantPlanes==planes,"mate count "+model.id);
        Log("pose "+model.id+" fixed="+c.IsFixed()+" status="+c.GetConstrainedStatus()+" pairs="+pairs.Count);
        rows.Add(new{id=model.id,transform=trans,expected,constrained=c.GetConstrainedStatus(),fixedPlacement=c.IsFixed(),pairs});
    }
    Need(relations==4*(parts.Count-1),"mate incidence mismatch");
    SaveJson(id+"-mates",new{approved=false,assembly=recipe.id,shift_mm=shift,instances=rows,mateCount=relations/2,axialRotation="unconstrained"});
    Export(doc,Local(id,"step"));
 }
 static void WrongStation(string id){
    LoadRecipe(id);Need(id=="Pair","isolated test fixture required");
    var file=Local(id,"SLDASM");
    var doc=Open(file,2);
    try{Mate(doc,true);Save(doc);}finally{Close(doc);}
    doc=Open(file,2);
    try{
       Rebuild(doc);BindComponents(doc);
       var rows=new List<object>();int drift=0;
       foreach(var x in recipe.parts){
          var t=(double[])parts[x.id].Transform2.ArrayData;
          double dx=t[9]*1000-x.offset[0];
          if(Math.Abs(dx)>1e-5)drift++;
          rows.Add(new{id=x.id,transform=t,expected=x.offset,dx});
       }
       Need(drift==4,"wrong fixture not applied");
       SaveJson(id+"-fault",new{status="HOLD",approved=false,rows});
       Export(doc,Local(id,"step"));
    }finally{Close(doc);}
 }
 static void RecoverMates(string id){
    LoadRecipe(id);
    var file=Local(id,"SLDASM");
    var doc=Open(file,2);
    try{Mate(doc);Save(doc);}finally{Close(doc);}
    doc=Open(file,2);
    try{InspectAssembly(doc,id,0);}finally{Close(doc);}
 }
}
