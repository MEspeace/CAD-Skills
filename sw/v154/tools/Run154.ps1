param(
 [ValidateSet('monitor_test','watch154','live154','verify')][string]$Mode='verify',
 [ValidateSet('Head','Fan','SmallFan','Guide','Limit','Rail')][string]$Case='Rail',
 [string]$Out='Session154',
 [string]$Python='python.exe',
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS'
)
$ErrorActionPreference='Stop'
$base=Split-Path -Parent $PSScriptRoot
$exe=(Get-Command $Python -CommandType Application -ErrorAction Stop|Select-Object -First 1).Source
if($Mode -eq 'verify'){
  & $exe -B "$PSScriptRoot/verify154.py"
  if($LASTEXITCODE){throw 'Verification failed'}
  return
}
if($Out -notmatch '^[A-Za-z0-9_-]+$' -or (Test-Path -LiteralPath $Out)){throw 'Please use a new, empty output name'}
if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'Existing SOLIDWORKS session. Preserve it and use a new session when available.'}
& "$PSScriptRoot/build.ps1" -Install $Install
$source=Join-Path $base input
$tail=@()
if($Mode -eq 'live154'){$tail=@($Case+':2')}else{$source=Join-Path $source $Case}
& "$PSScriptRoot/run/Native.exe" $Out $Mode $source $exe "$PSScriptRoot/live.py" @tail
if($LASTEXITCODE){throw 'Session stopped. Inspect status before using output.'}
if($Mode -eq 'live154' -and -not (Test-Path -LiteralPath (Join-Path $Out "$Case/trace.json"))){throw 'Case held'}
