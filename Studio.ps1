[CmdletBinding()]
param(
 [ValidateSet('plan','build','verify','route','section')][string]$Mode='plan',
 [string]$InputPath=(Join-Path $PSScriptRoot 'examples/mechanical.txt'),
 [string]$OutDir,
 [string]$Python,
 [string]$SwInstall,
 [string]$CadInstall,
 [ValidateSet('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M')][string]$Profile,
 [ValidateSet('first','third')][string]$Projection,
 [ValidateRange(2,6)][int]$Legs=3,
 [ValidateRange(0,5)][int]$Variant=0,
 [string]$Route,
 [string]$Title='OFFSET REVIEW',
 [switch]$Probe,
 [switch]$Occlusion,
 [switch]$InstalledBridge
)
$ErrorActionPreference='Stop'
if (-not $Python) {
 $projectPython=Join-Path (Split-Path $PSScriptRoot -Parent) 'CAD142/env/Scripts/python.exe'
 if (Test-Path -LiteralPath $projectPython -PathType Leaf) { $Python=$projectPython }
 else { $Python=(Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source }
}
$entry=Join-Path $PSScriptRoot 'tools/studio.py'
$oldCore=$env:AUTOCAD_CORE
if ($Mode -in @('route','section')) {
 if (-not $Profile -or -not $Projection -or -not $PSBoundParameters.ContainsKey('InputPath')) { throw 'Specify -InputPath, -Profile and -Projection.' }
 $draw=Join-Path $PSScriptRoot 'cad/cad-draw-2d'
 $stamp=[guid]::NewGuid().ToString('N').Substring(0,10)
 if (-not $OutDir) { $OutDir=Join-Path $PSScriptRoot ('runs/1.5.7/'+$Mode+'-'+$stamp) }
 if (Test-Path -LiteralPath $OutDir) { throw 'Choose a new output directory.' }
 $entry=Join-Path $draw 'scripts/draft157.py'
 $callArgs=@('-B',$entry,$InputPath,'--out',$OutDir,'--profile',$Profile,'--projection',$Projection,'--title',$Title,'--legs',$Legs,'--variant',$Variant)
 if ($Route) { $callArgs+=@('--route',$Route) }
 if ($Probe) { $callArgs+=@('--probe') }
 if ($Occlusion) { $callArgs+=@('--occlusion') }
 if ($Mode -eq 'route') { $callArgs+='--plan-only' }
 else {
   if ($InstalledBridge) {
     $bin=Join-Path $draw 'native/build'
   } else {
     $bin=Join-Path $PSScriptRoot ('runs/1.5.7/compiler-'+$stamp)
     $options=@{OutDir=$bin}
     if ($CadInstall) { $options.CadDir=$CadInstall }
     & (Join-Path $draw 'native/build.ps1') @options
   }
   $callArgs+=@('--dll',(Join-Path $bin 'CadReview14.dll'))
 }
 Write-Output "Output $OutDir"
} elseif ($Mode -eq 'verify') {
 if (-not $PSBoundParameters.ContainsKey('InputPath')) { $InputPath=Join-Path (Split-Path $PSScriptRoot -Parent) 'outputs/Mechanical-156/controlled' }
 $callArgs=@('-B',$entry,'verify',$InputPath)
} else {
 if (-not $OutDir) { $OutDir=Join-Path $PSScriptRoot ("runs/1.5.6/"+$Mode+'-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')) }
 Write-Output "Output $OutDir"
 $callArgs=@('-B',$entry,$Mode,$InputPath,'--out',$OutDir)
 if ($Mode -eq 'build') {
   if ($InstalledBridge) { $callArgs+='--installed-bridge' }
   if ($SwInstall) { $callArgs+=@('--sw-install',$SwInstall) }
   if ($CadInstall) { $callArgs+=@('--cad-install',$CadInstall) }
 }
}
$oldUtf8=$env:PYTHONUTF8
$oldPath=$env:PYTHONPATH
try {
 if ($CadInstall -and $Mode -eq 'section') { $env:AUTOCAD_CORE=Join-Path $CadInstall 'accoreconsole.exe' }
 $env:PYTHONUTF8='1'
 $env:PYTHONPATH=$null
 & $Python @callArgs
 $result=$LASTEXITCODE
} finally {
 $env:PYTHONUTF8=$oldUtf8
 $env:PYTHONPATH=$oldPath
 $env:AUTOCAD_CORE=$oldCore
}
if ($Mode -eq 'section' -and $result -eq 2) {
 $status=Get-Content -LiteralPath (Join-Path $OutDir 'status.json') -Raw -Encoding utf8 | ConvertFrom-Json
 if ($status.status -ne 'NATIVE_REVIEW') { throw 'Missing native verification' }
 Write-Output "REVIEW (program checks) $OutDir/audit.json"
}
if ($Mode -eq 'build' -and $result -eq 2) {
 $status=Get-Content -LiteralPath (Join-Path $OutDir 'status.json') -Raw -Encoding utf8 | ConvertFrom-Json
 if ($status.stage -eq 'REVIEW') { Write-Output "REVIEW (program checks) $OutDir/index.html" }
 else { throw 'Build did not reach review.' }
}
exit $result
