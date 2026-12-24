param(
 [Parameter(Mandatory=$true)][ValidateSet('inspect','apply','links')][string]$Mode,
 [Parameter(Mandatory=$true)][string]$Manifest,
 [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Name,
 [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS',
 [string]$Python='python',
 [switch]$PrepareOnly
)
$ErrorActionPreference='Stop'
$here=(Get-Location).Path
$manifestPath=(Resolve-Path -LiteralPath $Manifest).Path
$compiled=Join-Path $here ($Name+'-tools')
$output=Join-Path $here $Name
if((Test-Path -LiteralPath $compiled) -or (Test-Path -LiteralPath $output)){throw 'Choose a new output name.'}
New-Item -ItemType Directory -Path $compiled | Out-Null
foreach($file in @('src','build.ps1')){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $compiled -Recurse}
& (Join-Path $compiled 'build.ps1') -Install $Install
if($PrepareOnly){Write-Output "Compiled in $compiled";return}
$jobs=Get-Content -LiteralPath $manifestPath -Encoding utf8 -Raw | ConvertFrom-Json
if($Mode -eq 'apply' -and @($jobs | Where-Object {$_.drawing}).Count -gt 0){
  & $Python -B -c "import numpy, ezdxf, shapely, OCP, PIL"
  if($LASTEXITCODE){throw 'Install the documented verification dependencies.'}
  Get-Command pdftoppm -ErrorAction Stop | Out-Null
}
if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'The batch requires a separate SOLIDWORKS session. No running document was touched.'}
$log=Join-Path $compiled 'native.log'
& (Join-Path $compiled 'run/Native.exe') $Name $manifestPath $Mode | Tee-Object -FilePath $log
if($LASTEXITCODE -or !(Select-String -LiteralPath $log -SimpleMatch 'Exited True' -Quiet)){throw 'Native checks did not complete. Keep output for diagnosis only.'}
if($Mode -eq 'apply' -and @($jobs | Where-Object {$_.drawing}).Count -gt 0){
  & $Python -B (Join-Path $PSScriptRoot 'verify.py') $output $manifestPath --repair-dxf
  if($LASTEXITCODE){throw 'Drawing verification incomplete.'}
  & $Python -B (Join-Path $PSScriptRoot 'precision.py') $output
  if($LASTEXITCODE){throw 'Model projection remained ambiguous.'}
}
Write-Output "Engineering review required. Files in $output"
