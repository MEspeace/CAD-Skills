[CmdletBinding()]
param(
 [ValidateSet('plan','test','watch','online','verify')][string]$Mode='plan',
 [Parameter(Mandatory=$true)][string]$InputRoot,
 [string[]]$Cases=@(),
 [string]$WorkDir,
 [string]$Result,
 [string]$Python,
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS'
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$base=Split-Path -Parent $project
$InputRoot=(Resolve-Path -LiteralPath $InputRoot).Path
if(-not $Python){
 $candidate=Join-Path $base 'CAD142/env/Scripts/python.exe'
 if(Test-Path -LiteralPath $candidate){$Python=$candidate}else{$Python=(Get-Command python.exe -CommandType Application -ErrorAction Stop|Select-Object -First 1).Source}
}
if(-not $Result){$Result=Join-Path $base 'outputs/SW-158-local'}
if(-not $WorkDir){$WorkDir=Join-Path $project ('runs/1.5.8/sw/probe-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))}
$oldUtf8=$env:PYTHONUTF8
$oldModules=$env:PYTHONPATH
$oldPy=$env:SW157_PYTHON
$oldCheck=$env:SW157_CHECK
try {
  $env:PYTHONUTF8='1';$env:PYTHONPATH=$null
  if($Mode -eq 'verify'){
    & $Python -B "$PSScriptRoot/matrix.py" $InputRoot $Result
    if($LASTEXITCODE){throw 'Verification failed'}
    return
  }
  if(-not $Cases -or ($Mode -eq 'watch' -and $Cases.Count -ne 1)){throw 'Pass one name=profile per case. Watch mode takes one.'}
  if(Test-Path -LiteralPath $WorkDir){throw 'Use a new working directory.'}
  if($Mode -eq 'test' -and (Test-Path -LiteralPath $Result)){throw 'Use a new result directory.'}
  & $Python -B "$PSScriptRoot/sw_plan158.py" $InputRoot "$WorkDir/plan" @Cases
  if($LASTEXITCODE){throw 'The source cannot be reconstructed with this feature subset.'}
  Write-Output "Plan $WorkDir/plan/jobs.json"
  if($Mode -eq 'plan'){return}
  if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'SOLIDWORKS is running. No user session modified.'}
  & "$PSScriptRoot/build.ps1" -OutDir "$WorkDir/bin" -Install $Install
  $exe=Join-Path $WorkDir 'bin/Works158.exe'
  $cards=Join-Path $project 'sw/solidworks-automation/scripts/five/editions.json'
  $env:SW157_PYTHON=(Resolve-Path -LiteralPath $Python).Path
  $env:SW157_CHECK=Join-Path $PSScriptRoot 'livecheck.py'
  if($Mode -in @('watch','online')){
    & $exe "$WorkDir/plan" "$WorkDir/trial" $cards $Mode
    if($LASTEXITCODE){throw 'No new valid revision. Inspect evidence.'}
    return
  }
  & $exe "$WorkDir/plan" "$WorkDir/trial" $cards test > "$WorkDir/trial.log"
  if($LASTEXITCODE){throw "See $WorkDir/trial.log"}
  & $Python -B "$PSScriptRoot/../v157/relocate.py" "$WorkDir/plan" "$WorkDir/trial" "$WorkDir/move"
  if($LASTEXITCODE){throw 'Could not transfer generated files'}
  foreach($phase in @('cold','fault')){
    & $exe "$WorkDir/move" "$WorkDir/$phase" $cards $phase > "$WorkDir/$phase.log"
    if($LASTEXITCODE){throw "See $WorkDir/$phase.log"}
  }
  & $Python -B "$PSScriptRoot/matrix.py" "$WorkDir/plan" $Result $WorkDir
  if($LASTEXITCODE){throw 'Audit failed'}
  & $Python -B "$PSScriptRoot/report.py" $Result
  if($LASTEXITCODE){throw 'Rendering failed'}
  Write-Output "REVIEW $Result/index.html"
} finally {
 $env:PYTHONUTF8=$oldUtf8;$env:PYTHONPATH=$oldModules;$env:SW157_PYTHON=$oldPy;$env:SW157_CHECK=$oldCheck
}
