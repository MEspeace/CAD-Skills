[CmdletBinding()]
param(
 [ValidateSet('verify','build')][string]$Mode='verify',
 [string]$Result,
 [string]$InputRoot,
 [string]$WorkDir,
 [string]$Python,
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS'
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$base=Split-Path -Parent $project
if(-not $Python){
   $candidate=Join-Path $base 'CAD142/env/Scripts/python.exe'
   if(Test-Path -LiteralPath $candidate){$Python=$candidate}else{$Python='python.exe'}
}
if(-not $Result){
   if($Mode -eq 'build'){throw 'Specify a new -Result directory.'}
   $Result=Join-Path $base 'outputs/SW-156-local'
}
$Result=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Result)
$pyOld=$env:PYTHONUTF8
try{
 $env:PYTHONUTF8='1'
 if($Mode -eq 'verify'){
    & $Python -B "$PSScriptRoot/verify.py" $Result
    if($LASTEXITCODE){throw 'Offline audit did not pass.'}
    return
 }
 if(-not $InputRoot){$InputRoot=Join-Path $base 'outputs/Mechanical-155'}
 if(-not $WorkDir){$WorkDir=Join-Path $project ("runs/1.5.6/sw-"+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))}
 $WorkDir=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($WorkDir)
 if((Test-Path -LiteralPath $Result) -or (Test-Path -LiteralPath $WorkDir)){throw 'Fresh output and run paths required.'}
 if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'SOLIDWORKS already running. Existing session unchanged.'}
 $InputRoot=(Resolve-Path -LiteralPath $InputRoot).Path
 $cards=Join-Path $project 'sw/solidworks-automation/scripts/five/editions.json'
 $checks=Join-Path $PSScriptRoot 'verify.py'
 & $Python -B $checks --preflight $InputRoot
 if($LASTEXITCODE){throw 'Input did not match the qualified example set.'}
 & "$PSScriptRoot/build.ps1" -OutDir "$WorkDir/bin" -Install $Install
 $engine=Join-Path $WorkDir 'bin/Works156.exe'
 & $engine $InputRoot "$WorkDir/original" $cards > "$WorkDir/draw.log"
 if($LASTEXITCODE){throw "See $WorkDir/draw.log"}
 New-Item -Path $Result -ItemType Directory | Out-Null
 Copy-Item -LiteralPath "$InputRoot/mechanical.txt","$InputRoot/jobs.json" -Destination $Result
 & $Python -B "$PSScriptRoot/metadata.py" "$WorkDir/original" "$Result/models"
 if($LASTEXITCODE){throw 'Generated PDF/DXF metadata check failed.'}
 & $engine $Result "$WorkDir/negative" $cards --fault > "$WorkDir/negative.log"
 if($LASTEXITCODE){throw "See $WorkDir/negative.log"}
 & $engine $Result "$WorkDir/cold" $cards --reopen > "$WorkDir/cold.log"
 if($LASTEXITCODE){throw "See $WorkDir/cold.log"}
 & $Python -B $checks $Result --capture --faults "$WorkDir/negative" --cold "$WorkDir/cold"
 if($LASTEXITCODE){throw 'Native review failed.'}
 & $Python -B "$PSScriptRoot/report.py" $Result "$WorkDir/negative"
 if($LASTEXITCODE){throw 'Rendering failed.'}
 Write-Output "REVIEW $Result/index.html"
} finally { $env:PYTHONUTF8=$pyOld }
