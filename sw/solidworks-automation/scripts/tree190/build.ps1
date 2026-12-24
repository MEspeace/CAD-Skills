param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
foreach($lib in 'SolidWorks.Interop.sldworks.dll','SolidWorks.Interop.swconst.dll'){
 Copy-Item -LiteralPath (Join-Path $Install $lib) -Destination $OutDir -Force
}
$homeRoot=(Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$src=@(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*.cs' | Select-Object -ExpandProperty FullName)
$src+=@(Get-ChildItem -LiteralPath "$homeRoot/native" -File -Filter '*.cs'|Select-Object -ExpandProperty FullName)
$src+="$PSScriptRoot/../five/src/Ops.cs"
$src+="$homeRoot/sw/v170/Bridge.cs"
$src+="$homeRoot/sw/v157/Rebuild.cs"
$src=@($src|ForEach-Object {(Resolve-Path -LiteralPath $_).Path})
& $csc /nologo /main:Run190 /platform:x64 /codepage:65001 /utf8output "/out:$OutDir\Tree190.exe" /r:System.Web.Extensions.dll /r:System.Windows.Forms.dll "/r:$OutDir\SolidWorks.Interop.sldworks.dll" "/r:$OutDir\SolidWorks.Interop.swconst.dll" $src
if($LASTEXITCODE){throw 'STEP tree compile failed'}
& "$PSScriptRoot/../engineering-tokens/build.ps1" -OutDir $OutDir -Install $Install
