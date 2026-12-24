param(
  [ValidateSet('repair','variant','update','assemble')][string]$Mode='repair',
  [Parameter(Mandatory=$true)][string]$Manifest,
  [string]$Python='python',
  [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS',
  [string]$Prefix=('trial_'+(Get-Date -Format 'yyyyMMdd_HHmmss'))
)
$ErrorActionPreference='Stop'
if($Prefix -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid working directory name'}
$file=(Resolve-Path -LiteralPath $Manifest).Path
if(Test-Path -LiteralPath $Python){$Python=(Resolve-Path -LiteralPath $Python).Path}
if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'An existing SOLIDWORKS session will not be used. Save and close it before retrying.'}
function Invoke-VerifiedStep([string]$Program,[string[]]$Arguments){
  & $Program @Arguments
  if($LASTEXITCODE -ne 0){throw "Failed $Program, outputs are unverified"}
}
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try{
  if((Test-Path $Prefix) -or (Test-Path ($Prefix+'_input')) -or (Test-Path ($Prefix+'_plan.json'))){throw 'Use a new prefix'}
  & "$PSScriptRoot/build.ps1" -Install $Install
  $native="$PSScriptRoot/run/Native.exe"
  if($Mode -eq 'repair'){
   $source=$Prefix+'_input'
   $plan=$Prefix+'_plan.json'
   Invoke-VerifiedStep $native @($source,'source',$file)
   Invoke-VerifiedStep $Python @('-B',"$PSScriptRoot/native_gap.py",'plan',$source,$file,$plan)
   Invoke-VerifiedStep $native @($Prefix,'repair',$plan)
   Invoke-VerifiedStep $Python @('-B',"$PSScriptRoot/native_gap.py",'check',$Prefix,$plan,$source)
  }else{
   Invoke-VerifiedStep $native @($Prefix,$Mode,$file)
   Invoke-VerifiedStep $Python @('-B',"$PSScriptRoot/audit.py",$Mode,$file,$Prefix)
  }
  Write-Host "Results saved in $((Resolve-Path $Prefix).Path)"
}finally{Pop-Location}
