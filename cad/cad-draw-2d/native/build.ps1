param([string]$CadDir = 'C:\Program Files\Autodesk\AutoCAD 2024',[string]$OutDir=(Join-Path $PSScriptRoot 'build'),[switch]$Fixtures)
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force -Path $OutDir|Out-Null
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$target=Join-Path $OutDir 'CadReview14.dll'
$flags = @()
if ($Fixtures) { $flags += '/define:REVIEW_FIXTURES' }
& $compiler @flags /nologo /codepage:65001 /utf8output /platform:x64 /target:library "/out:$target" /r:System.Web.Extensions.dll "/r:$CadDir\accoremgd.dll" "/r:$CadDir\acdbmgd.dll" "/r:$CadDir\acmgd.dll" (Join-Path $PSScriptRoot 'Native.cs')
if($LASTEXITCODE){throw 'AutoCAD .NET build failed'}
Write-Output $target
