param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
foreach($lib in 'SolidWorks.Interop.sldworks.dll','SolidWorks.Interop.swconst.dll'){
 Copy-Item -LiteralPath (Join-Path $Install $lib) -Destination $OutDir -Force
}
$src=@(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*.cs' |Select-Object -ExpandProperty FullName)
$src+=@(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot '../../native') -File -Filter '*.cs' | Select-Object -ExpandProperty FullName)
$src+=Join-Path $PSScriptRoot '../solidworks-automation/scripts/five/src/Ops.cs'
& $compiler /nologo /main:Start156 /platform:x64 /utf8output /codepage:65001 "/out:$OutDir\Works156.exe" /r:System.Web.Extensions.dll "/r:$OutDir\SolidWorks.Interop.sldworks.dll" "/r:$OutDir\SolidWorks.Interop.swconst.dll" $src
if($LASTEXITCODE){throw 'Native build failed'}
