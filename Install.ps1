[CmdletBinding()]
param(
    [ValidateSet('both','codex','claude')][string]$Client='both',
    [ValidateSet('install','check','rollback','prepare')][string]$Action='install',
    [string]$Project, [string]$HomeDir, [string]$Python, [string]$Wheelhouse,
    [string]$AutoCAD, [string]$SolidWorks, [string]$Poppler,
    [switch]$Offline, [switch]$Migrate, [switch]$NoNative, [switch]$NoIfc,
    [switch]$PortablePython
)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH=$null
$env:PYTHONHOME=$null
if($Project -and $HomeDir){throw 'Choose either -Project or -HomeDir.'}
if($Python -and $PortablePython){throw 'Choose either -Python or -PortablePython.'}
if(![Environment]::Is64BitOperatingSystem){throw 'Windows x64 required.'}
function Resolve-SetupPath([string]$Path){
    return $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
}
function Test-SetupPython([string]$Path){
    if(!$Path -or !(Test-Path -LiteralPath $Path -PathType Leaf) -or $Path -like '*\Microsoft\WindowsApps\*'){return $false}
    try{
        $result=& $Path -I -c "import sys,venv,ensurepip,ssl; print('OK' if sys.maxsize>2**32 and (3,11)<=sys.version_info[:2]<(3,15) else 'NO')" 2>$null
        return ($LASTEXITCODE -eq 0 -and $result -eq 'OK')
    }catch{return $false}
}
function Get-SetupPython {
    if($Python){
        $explicit=Resolve-SetupPath $Python
        if(!(Test-SetupPython $explicit)){throw 'Please specify a working 64-bit Python 3.11-3.14 with venv.'}
        return $explicit
    }
    if(!$PortablePython){
        $candidates=@()
        $launcher=Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
        foreach($ver in '3.12','3.13','3.11','3.14'){
            if($launcher){
                try{
                    $found=& $launcher.Source "-$ver" -I -c "import sys; print(sys.executable)" 2>$null
                    if($LASTEXITCODE -eq 0 -and $found){$candidates+=$found}
                }catch{}
            }
            $code=$ver.Replace('.','')
            if($env:LOCALAPPDATA){$candidates+=("$env:LOCALAPPDATA\Programs\Python\Python$code\python.exe")}
            $candidates+=("$env:ProgramFiles\Python$code\python.exe")
        }
        $candidates+=@(Get-Command python.exe -All -CommandType Application -ErrorAction SilentlyContinue|Select-Object -ExpandProperty Source)
        $candidates+=("$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe")
        foreach($path in $candidates){if(Test-SetupPython $path){return $path}}
    }
    # Private runtime. No global Python installation, registry edits or PATH changes.
    $base=if($Project){Resolve-SetupPath $Project}elseif($HomeDir){Resolve-SetupPath $HomeDir}else{$HOME}
    $parent=Join-Path $base '.cad-skills'
    $name='python.3.12.10.nupkg'
    $sha='0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8'
    $runtime=Join-Path $parent 'python-3.12.10'
    $exe=Join-Path $runtime 'tools\python.exe'
    foreach($dir in @($parent,$runtime)){
        if((Test-Path -LiteralPath $dir) -and ((Get-Item -LiteralPath $dir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)){throw "Linked installation directory: $dir"}
    }
    if(Test-SetupPython $exe){return $exe}
    if(Test-Path -LiteralPath $runtime){throw "Unexpected Python folder: $runtime"}
    if($Action -notin @('install','prepare')){throw 'Set -Python to a compatible interpreter.'}
    New-Item -ItemType Directory -Path $parent -Force |Out-Null
    $scratch=Join-Path $parent ('bootstrap-'+[guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $scratch |Out-Null
    $zip=Join-Path $scratch 'python.zip'
    if($Action -ne 'prepare' -and $Wheelhouse -and (Test-Path -LiteralPath (Join-Path $Wheelhouse $name))){
        Copy-Item -LiteralPath (Join-Path $Wheelhouse $name) -Destination $zip
    }elseif($Offline){throw "Offline installation needs $name or an existing Python 3.11-3.14."}
    else{
        Write-Host "Downloading private CPython 3.12.10 from NuGet..."
        $ProgressPreference='SilentlyContinue'
        [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri "https://api.nuget.org/v3-flatcontainer/python/3.12.10/$name" -UseBasicParsing -OutFile $zip
    }
    $hasher=[Security.Cryptography.SHA256]::Create()
    $inputFile=[IO.File]::OpenRead($zip)
    try{$actual=[BitConverter]::ToString($hasher.ComputeHash($inputFile)).Replace('-','')}finally{$inputFile.Dispose();$hasher.Dispose()}
    if($actual -ne $sha){throw 'CPython package hash mismatch.'}
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip,$runtime)
    if(!(Test-SetupPython $exe)){throw 'Private Python startup failed.'}
    Remove-Item -LiteralPath $zip
    Remove-Item -LiteralPath $scratch
    return $exe
}
$exe=Get-SetupPython
$opts=@('-I','-B','-X','utf8',"$PSScriptRoot\setup183\install.py",'--client',$Client.ToLowerInvariant(),'--action',$Action.ToLowerInvariant())
foreach($key in @('Project','HomeDir','Wheelhouse','AutoCAD','SolidWorks','Poppler')){
    $value=Get-Variable -Name $key -ValueOnly
    if($value){$opts+=@(('--'+$key.ToLowerInvariant()),(Resolve-SetupPath $value))}
}
if($Offline){$opts+='--offline'}
if($Migrate){$opts+='--migrate'}
if($NoNative){$opts+='--no-native'}
if($NoIfc){$opts+='--no-ifc'}
$previousEncoding=[Console]::OutputEncoding
try {
    [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
    & $exe @opts
    $code=$LASTEXITCODE
} finally {
    [Console]::OutputEncoding=$previousEncoding
}
exit $code
