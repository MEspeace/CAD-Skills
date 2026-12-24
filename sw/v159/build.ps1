param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
New-Item -Type Directory -Path $OutDir -Force | Out-Null
foreach($lib in 'SolidWorks.Interop.sldworks.dll','SolidWorks.Interop.swconst.dll'){
 Copy-Item -LiteralPath (Join-Path $Install $lib) -Destination $OutDir -Force
}
$src=@(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*.cs' | Select-Object -ExpandProperty FullName)
$src+=@(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot '../../native') -File -Filter '*.cs'|Select-Object -ExpandProperty FullName)
$src+=Join-Path $PSScriptRoot '../solidworks-automation/scripts/five/src/Ops.cs'
& $csc /nologo /main:Run159 /platform:x64 /codepage:65001 /utf8output "/out:$OutDir\Works159.exe" /r:System.Web.Extensions.dll /r:System.Windows.Forms.dll "/r:$OutDir\SolidWorks.Interop.sldworks.dll" "/r:$OutDir\SolidWorks.Interop.swconst.dll" $src
if($LASTEXITCODE){throw '1.5.9 compile failed'}
