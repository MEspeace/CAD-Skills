using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
internal partial class Native {

 [System.Runtime.InteropServices.DllImport("ole32.dll")] static extern int GetRunningObjectTable(int reserved,out System.Runtime.InteropServices.ComTypes.IRunningObjectTable rot);
 [System.Runtime.InteropServices.DllImport("ole32.dll")] static extern int CreateBindCtx(int reserved,out System.Runtime.InteropServices.ComTypes.IBindCtx ctx);
 static ISldWorks Launch(){
    string path=File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"solidworks-path.txt")).Trim();
    Check(File.Exists(path)&&Path.GetFileName(path).Equals("SLDWORKS.exe",StringComparison.OrdinalIgnoreCase),"rerun build.ps1 with the SOLIDWORKS installation folder");
    var info=new System.Diagnostics.ProcessStartInfo(path,"/r");
    info.UseShellExecute=false;info.CreateNoWindow=true;info.WindowStyle=System.Diagnostics.ProcessWindowStyle.Hidden;
    var process=System.Diagnostics.Process.Start(info);
    string tag="SolidWorks_PID_"+process.Id;Log("launch "+tag);
    for(int i=0;i<90;i++){
       System.Threading.Thread.Sleep(600);
       System.Runtime.InteropServices.ComTypes.IRunningObjectTable rot;
       System.Runtime.InteropServices.ComTypes.IBindCtx ctx;
       System.Runtime.InteropServices.ComTypes.IEnumMoniker all;
       GetRunningObjectTable(0,out rot);CreateBindCtx(0,out ctx);
       rot.EnumRunning(out all);all.Reset();
       var a=new System.Runtime.InteropServices.ComTypes.IMoniker[1];
       while(all.Next(1,a,IntPtr.Zero)==0){
          string name;try{a[0].GetDisplayName(ctx,null,out name);}catch{continue;}
          if(!name.Equals(tag,StringComparison.OrdinalIgnoreCase))continue;
          object obj;rot.GetObject(a[0],out obj);var sw=(ISldWorks)obj;
          if(sw.GetProcessID()!=process.Id)continue;
          System.Threading.Thread.Sleep(2500);return sw;
       }
    }
    throw new TimeoutException(tag);
 }

}
