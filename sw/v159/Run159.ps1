[CmdletBinding()]
param([ValidateSet('plan','test','verify')][string]$Mode='plan',[string]$WorkDir,[string]$Result,[string]$Python,
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
$studio=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if(-not $Python){$Python=Join-Path $studio '../CAD142/env/Scripts/python.exe'}
if(-not $Result){$Result=Join-Path $studio '../outputs/SW-159-local'}
if(-not $WorkDir){$WorkDir=Join-Path $studio ('runs/1.5.9/sw/replay-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))}
$utf=$env:PYTHONUTF8;$modules=$env:PYTHONPATH;$source=$env:SW159_SOURCE;$seed=$env:SW159_SEED
try{
 $env:PYTHONUTF8='1';$env:PYTHONPATH=$null;$env:SW159_SEED=$null
 if($Mode -eq 'verify'){
   & $Python -B "$PSScriptRoot/assemble159.py" $Result
   if($LASTEXITCODE){throw 'Audit failed'}
   return
 }
 if(Test-Path -LiteralPath $WorkDir){throw 'Use a new work folder'}
 if(($Mode -eq 'test') -and (Test-Path -LiteralPath $Result)){throw 'Use a new result folder'}
 New-Item -Path $WorkDir -ItemType Directory|Out-Null
 & $Python -B "$PSScriptRoot/sw_prepare159.py" "$WorkDir/jobs.json"
 if($LASTEXITCODE){throw 'Invalid input'}
 Write-Output "Plan $WorkDir/jobs.json"
 if($Mode -eq 'plan'){return}
 if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'SOLIDWORKS is already open'}
 & "$PSScriptRoot/build.ps1" -OutDir "$WorkDir/bin" -Install $Install
 $jobs=Get-Content "$WorkDir/jobs.json" -Raw -Encoding UTF8 | ConvertFrom-Json
 $control=ConvertTo-Json -InputObject @($jobs[0]) -Depth 15
 [IO.File]::WriteAllText("$WorkDir/fault.json",$control)
 $env:SW159_SOURCE=Join-Path $WorkDir 'delta/run'
 $card=Join-Path $studio 'sw/solidworks-automation/scripts/five/editions.json'
 foreach($phase in 'delta','cold','fault'){
   $modeArg=if($phase -eq 'delta'){'sample'}else{$phase}
   $file=if($phase -eq 'fault'){'fault.json'}else{'jobs.json'}
   & "$WorkDir/bin/Works159.exe" "$WorkDir/$file" "$WorkDir/$phase/run" $card $modeArg > "$WorkDir/$phase.log"
   if($LASTEXITCODE){throw "Native $phase failed. See $WorkDir/$phase.log"}
 }
 & $Python -B "$PSScriptRoot/assemble159.py" $Result $WorkDir
 if($LASTEXITCODE){throw 'Final check failed'}
 Write-Output "REVIEW $Result/index.html"
}finally{
 $env:PYTHONUTF8=$utf;$env:PYTHONPATH=$modules;$env:SW159_SOURCE=$source;$env:SW159_SEED=$seed
}
