param([Parameter(Mandatory=$true)][string]$Source,
      [Parameter(Mandatory=$true)][string]$CaseRoot)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/modern.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/common.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/assets.ps1')

# Private material boundary only. The production asset preparation, model
# policy, filesystem validation, copying and failure branches run unchanged.
# Promote exact fixture digests only under this test's own directory. A
# damaged fixture keeps its actual SHA, so identity checks remain meaningful.
$script:PrivateRoot=[IO.Path]::GetFullPath($CaseRoot).TrimEnd('/','\')
$script:PrivatePins=@{}
foreach($pin in (Get-Content -LiteralPath (Join-Path $CaseRoot 'material-pins.json') -Raw|ConvertFrom-Json)){
    $script:PrivatePins[$pin.actual]=$pin.pinned
}
function H024-Hash([string]$Path){
    $actual=(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    $full=[IO.Path]::GetFullPath($Path)
    if($full.StartsWith($script:PrivateRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::Ordinal) -and
       $script:PrivatePins.ContainsKey($actual)){return $script:PrivatePins[$actual]}
    return $actual
}

$spec=Get-Content -LiteralPath (Join-Path $CaseRoot 'case.json') -Raw|ConvertFrom-Json
$stageRoot=Join-Path $CaseRoot 'stage'
$game=Join-Path $CaseRoot 'game'
$runtimeStage=if($spec.x86){Join-Path $stageRoot 'OptiScaler64'}else{$stageRoot}
$runtimeGame=if($spec.x86){Join-Path $game 'OptiScaler64'}else{$game}
try{
    $ready=Prepare-H024Assets -Package (Join-Path $CaseRoot 'package') -Stage $runtimeStage `
        -Game $game -Engine mochizuki -Models (Join-Path $CaseRoot 'models') `
        -ModelDll '' -Binding '' -RuntimeGame $runtimeGame -StageRoot $stageRoot
    $result=@{success=$true;ready=$ready;error_code='';message=''}
}catch{
    $code=if($_.Exception.Data.Contains('H024Code')){[string]$_.Exception.Data['H024Code']}else{''}
    $result=@{success=$false;ready=$null;error_code=$code;message=$_.Exception.Message}
}
[IO.File]::WriteAllText((Join-Path $CaseRoot 'observed.json'),(ConvertTo-Json -InputObject $result -Depth 12))
if(-not $result.success){exit 1}
