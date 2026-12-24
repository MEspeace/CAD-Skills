param([string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
  New-Item -Type Directory -Path run -Force | Out-Null
  if(Test-Path -LiteralPath 'Master.SLDPRT'){Copy-Item -LiteralPath 'Master.SLDPRT' -Destination 'run' -Force}
  $dlls=@('SolidWorks.Interop.sldworks.dll','SolidWorks.Interop.swconst.dll')
  foreach($d in $dlls){Copy-Item -LiteralPath (Join-Path $Install $d) -Destination 'run' -Force}
  Copy-Item -LiteralPath 'editions.json' -Destination 'run' -Force
  $src=Get-ChildItem -LiteralPath 'src' -File -Filter '*.cs'|Select-Object -ExpandProperty FullName
  & "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /r:System.Web.Extensions.dll /codepage:65001 /utf8output /platform:x64 /out:run\Native.exe /r:run\SolidWorks.Interop.sldworks.dll /r:run\SolidWorks.Interop.swconst.dll $src
  if($LASTEXITCODE){throw 'Compilation failed'}
} finally {Pop-Location}
