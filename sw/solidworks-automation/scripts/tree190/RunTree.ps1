param(
    [Parameter(Mandatory=$true)][string]$Source,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z][A-Za-z0-9]{0,15}$')][string]$Name,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [Parameter(Mandatory=$true)][ValidateSet('CN-M','ISO-M','EN-M','DE-M','UK-M','US-M','JP-M')][string]$Profile,
    [Parameter(Mandatory=$true)][ValidateSet('first','third')][string]$Projection,
    [string]$Python='python',
    [string]$Install='D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS',
    [string]$EngineeringTokens='',
    [switch]$Review,
    [switch]$HumanReview,
    [string]$Claude,
    [switch]$InstalledBridge
)
$ErrorActionPreference='Stop'
function Assert-TreeExit([string]$StepName){
    if($LASTEXITCODE -ne 0){throw "HOLD $StepName, native exit $LASTEXITCODE"}
}
$base=(Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$inputPath=(Resolve-Path -LiteralPath $Source).Path
if([IO.Path]::GetExtension($inputPath) -notin '.stp','.step'){throw 'STEP input required'}
if([string]::IsNullOrEmpty($EngineeringTokens)){
    if(Test-Path -LiteralPath "$base/shared/engtokens/template.json"){$EngineeringTokens=(Resolve-Path "$base/shared").Path}
    else{$EngineeringTokens=(Resolve-Path "$base/../EngineeringTokens").Path}
}
if(!(Test-Path -LiteralPath "$EngineeringTokens/engtokens/template.json")){throw 'ET library required'}
if(Test-Path -LiteralPath $OutDir){throw 'Fresh output directory required'}
if(Get-Process -Name SLDWORKS -ErrorAction SilentlyContinue){throw 'Existing SOLIDWORKS session left untouched'}
$rootPath=(New-Item -ItemType Directory -Path $OutDir).FullName
$envBefore=$env:PYTHONPATH
try{
    $env:PYTHONPATH="$EngineeringTokens;$base/cad/cad-draw-2d/scripts;$envBefore"
    & $Python -B "$PSScriptRoot/plan190.py" $inputPath $Name "$rootPath/plan.json" $Profile $Projection
    Assert-TreeExit 'feature recovery'
    if($InstalledBridge){
        $bin=Join-Path $base 'bin/tree'
    }else{
        $bin=Join-Path $rootPath 'bin'
        & "$PSScriptRoot/build.ps1" -OutDir $bin -Install $Install
    }
    & "$bin/Tree190.exe" "$rootPath/plan.json" $inputPath "$rootPath/native" "$PSScriptRoot/../five/editions.json" all
    Assert-TreeExit 'native build'
    & $Python -B "$PSScriptRoot/verify190.py" $inputPath "$rootPath/plan.json" "$rootPath/native"
    Assert-TreeExit 'solid comparison'
    $models=@(Get-ChildItem "$rootPath/native" -File|Where-Object {$_.Extension -in '.SLDPRT','.SLDASM'}|Sort-Object Extension -Descending|Select-Object -ExpandProperty FullName)
    & $Python -B "$PSScriptRoot/../engineering-tokens/capture.py" --reader "$bin/ReadEt.exe" --out "$rootPath/et" @models
    Assert-TreeExit 'ET re-open'
    & $Python -B "$PSScriptRoot/hierarchy190.py" $inputPath "$rootPath/plan.json" "$rootPath/native" "$rootPath/et"
    Assert-TreeExit 'tree obligations'
    $reviewArgs=@('sw','--folder',"$rootPath/native",'--et',"$rootPath/et",'--out',"$rootPath/review181")
    if($HumanReview){$reviewArgs+='--human-review'}
    if($Claude){$reviewArgs+=@('--claude',$Claude)}
    & $Python -B "$base/cad/cad-draw-2d/scripts/review181.py" @reviewArgs
    if($LASTEXITCODE -ne 0){Write-Warning 'HOLD - see review181 for unresolved drawing and tree checks.'}
    Get-Content "$rootPath/native/hierarchy.json" -Raw -Encoding UTF8|ConvertFrom-Json|Select-Object status,approved,drivers,features,underdefined,flags
}finally{
    $env:PYTHONPATH=$envBefore
}
