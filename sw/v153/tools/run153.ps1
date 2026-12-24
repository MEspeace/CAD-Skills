param(
 [Parameter(Mandatory=$true)][ValidateSet('cycle','follow','load','curves')][string]$Mode,
 [string]$Name='Gear-CN-M',[string]$Python='python',
 [string]$Prefix=('study_'+(Get-Date -Format 'yyyyMMdd_HHmmss')),
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS',
 [switch]$Once,[switch]$Refresh
)
$ErrorActionPreference='Stop'
if($Prefix -notmatch '^[A-Za-z0-9_-]+$' -or $Name -notmatch '^[A-Za-z0-9_-]+$'){throw 'Bad name'}
if(Test-Path -LiteralPath $Python){$Python=(Resolve-Path -LiteralPath $Python).Path}else{$Python=(Get-Command $Python -CommandType Application|Select-Object -First 1).Source}
function Invoke-Review153([string]$File,[string[]]$Arguments){
 & $File @Arguments
 if($LASTEXITCODE -ne 0){throw 'Verification stopped, do not use incomplete output.'}
}
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try{
 if((Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue) -and $Mode -ne 'follow'){throw 'Existing SOLIDWORKS session is reserved for its owner'}
 & "$PSScriptRoot/build.ps1" -Install $Install
 $native="$PSScriptRoot/run/Native.exe"
 if($Mode -eq 'follow'){
   $arglist=@('-B',"$PSScriptRoot/follow.py",'series.json',$Name)
   if($Once){$arglist+='--once'}
   if($Refresh){$arglist+='--refresh'}
   Invoke-Review153 $Python $arglist
   return
 }
 if(Test-Path -LiteralPath $Prefix){throw 'Choose a new folder'}
 if($Mode -eq 'cycle'){
  Invoke-Review153 $native @($Prefix,'cycle','series.json',$Python,"$PSScriptRoot/worker.py",$Name)
  Invoke-Review153 $Python @('-B',"$PSScriptRoot/report_cycle.py",$Prefix,'series.json')
 }elseif($Mode -eq 'load'){
  Invoke-Review153 $native @($Prefix,'load153','assembly.json','input')
 }else{
  $plan=$Prefix+'_projection.json'
  Invoke-Review153 $Python @('-B',"$PSScriptRoot/plan.py",'input/Twin',$plan)
  Invoke-Review153 $native @($Prefix,'curves','input/Twin',$plan)
  Invoke-Review153 $Python @('-B',"$PSScriptRoot/audit_curve.py",'input/Twin',$Prefix,$plan)
 }
}finally{Pop-Location}
