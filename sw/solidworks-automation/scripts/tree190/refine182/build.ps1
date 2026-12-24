param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
foreach($lib in 'SolidWorks.Interop.sldworks.dll','SolidWorks.Interop.swconst.dll'){Copy-Item -LiteralPath (Join-Path $Install $lib) -Destination $OutDir -Force}
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$src=@(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*.cs' | Select-Object -ExpandProperty FullName)
foreach($entry in 'NativeRead','Restore182'){
    if(!(Test-Path -LiteralPath "$PSScriptRoot/$entry.cs")){continue}
    & $csc /nologo "/main:$entry" /platform:x64 /utf8output /codepage:65001 "/out:$OutDir/$entry.exe" /r:System.Web.Extensions.dll "/r:$OutDir/SolidWorks.Interop.sldworks.dll" "/r:$OutDir/SolidWorks.Interop.swconst.dll" $src
    if($LASTEXITCODE){throw "compile $entry"}
}
& "$PSScriptRoot/../../engineering-tokens/build.ps1" -OutDir $OutDir -Install $Install
