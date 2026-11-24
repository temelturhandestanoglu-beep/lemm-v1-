param([Parameter(Mandatory=$true)][string]$ReferencePackage,
      [Parameter(Mandatory=$true)][string]$ReferenceHost,
      [Parameter(Mandatory=$true)][string]$ReferenceManager,
      [Parameter(Mandatory=$true)][string]$ReferenceLegacyHost,
      [Parameter(Mandatory=$true)][string]$ReferenceLegacyManager)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'neuralhub_prereq.ps1')
function Check($value,$message) { if (-not $value) { throw $message } }
function Reject([scriptblock]$call,[string]$message) {
    $errorText=$null
    try { & $call | Out-Null } catch { $errorText=$_.Exception.Message }
    Check ($errorText -like "*$message*") "Expected '$message', received '$errorText'"
}
$base=Join-Path ([IO.Path]::GetTempPath()) ('neuralhub prereq '+[guid]::NewGuid().ToString('N'))
$game=Join-Path $base 'game'
$fixtureRuntime=Join-Path $base 'vendor runtime'
$managerDir=Join-Path $base 'vendor manager'
$script:observed=[Collections.Generic.List[string]]::new()
$script:registry=[pscustomobject]@{RuntimePath='';StorePath='';InstallLocation=''}
[IO.Directory]::CreateDirectory($game) | Out-Null
try {
    if (-not (Get-PSProvider -PSProvider Registry -ErrorAction SilentlyContinue)) {
        $native = H238-NeuralHubRegistration
        Check (-not ($native.RuntimePath -or $native.StorePath -or $native.InstallLocation)) 'Unexpected registry state on provider-less system'
        $originalLocal = $env:LOCALAPPDATA
        try {
            $env:LOCALAPPDATA = Join-Path $base 'user local'
            $local = Join-Path $env:LOCALAPPDATA 'Danielblnc/NeuralHub/runtime/v0.10.0-pre.1'
            [IO.Directory]::CreateDirectory($local) | Out-Null
            [IO.File]::Copy($ReferenceHost,(Join-Path $local 'neuralhub_host.dll'))
            Check ((H238-EnsureNeuralHub $ReferencePackage $game) -eq $local) 'Verified preinstalled host requires a registry provider'
            [IO.File]::WriteAllText((Join-Path $local 'neuralhub_host.dll'),'not an official host')
            Check (-not (H238-FindNeuralHubRuntime $native $game)) 'Provider-less host verification was bypassed'
        } finally { $env:LOCALAPPDATA = $originalLocal }
    }
    function H238-NeuralHubRegistration { $script:registry }
    function H238-RunNeuralHubProcess([string]$Path,[string]$Argument) {
        $script:observed.Add($Argument)
        if ($Argument -ceq '/S') {
            Check ((Get-FileHash -LiteralPath $Path).Hash -eq 'C18F28F5AD39A6CAB7AC42A0AFDD1E31465A69D61FCE7E7C9F9144D68C29301F') 'Wrong setup image'
            [IO.Directory]::CreateDirectory($managerDir) | Out-Null
            Copy-Item -LiteralPath $ReferenceManager -Destination (Join-Path $managerDir 'neuralhub.exe')
            $script:registry.InstallLocation='"'+$managerDir+'"'
        } elseif ($Argument -ceq '--deploy-runtime') {
            Check ((Get-FileHash -LiteralPath $Path).Hash -eq '51F979967ECF308C8E49F1703FDC8762640BD0159698A64B8556756B4D98B860') 'Wrong manager image'
            [IO.Directory]::CreateDirectory($fixtureRuntime) | Out-Null
            Copy-Item -LiteralPath $ReferenceHost -Destination (Join-Path $fixtureRuntime 'neuralhub_host.dll')
            $script:registry.RuntimePath=$fixtureRuntime
        } else { throw "Unexpected vendor argument $Argument" }
    }
    Check ((H238-EnsureNeuralHub $ReferencePackage $game) -eq $fixtureRuntime) 'Initial deployment'
    Check (($script:observed -join ',') -ceq '/S,--deploy-runtime') 'Vendor command order'
    Check ((H238-EnsureNeuralHub $ReferencePackage $game) -eq $fixtureRuntime) 'Reuse existing registered host'
    Check ((H238-EnsureNeuralHub $ReferencePackage $game $fixtureRuntime) -eq $fixtureRuntime) 'Reuse explicit valid host'
    Check ($script:observed.Count -eq 2) 'Existing host must not launch processes'
    $customLibrary=Join-Path $base 'custom lib'
    $customRuntime=Join-Path $customLibrary 'DanielMFG/runtime'
    $adjacentRuntime=Join-Path $game 'DanielMFG/runtime'
    foreach($dir in @($customRuntime,$adjacentRuntime)) {
        [IO.Directory]::CreateDirectory($dir)|Out-Null
        [IO.File]::Copy($ReferenceHost,(Join-Path $dir 'neuralhub_host.dll'))
    }
    Check ((H238-EnsureNeuralHub $ReferencePackage $game '' $customLibrary) -eq $adjacentRuntime) 'Adjacent host precedes custom library'
    [IO.Directory]::Delete($adjacentRuntime,$true)
    Check ((H238-EnsureNeuralHub $ReferencePackage $game '' $customLibrary) -eq $customRuntime) 'Absolute custom library precedes registry'
    Check ((H238-EnsureNeuralHub $ReferencePackage $game '' '../custom lib') -eq $customRuntime) 'Relative custom library resolution'
    Check ($script:observed.Count -eq 2) 'Verified library host launched a process'
    [IO.Directory]::Delete($customRuntime,$true)
    $legacyDir = Join-Path $base 'legacy FG-only host'
    [IO.Directory]::CreateDirectory($legacyDir) | Out-Null
    [IO.File]::Copy($ReferenceLegacyHost,(Join-Path $legacyDir 'neuralhub_host.dll'))
    Check (-not (H238-NeuralHubRuntime $legacyDir)) 'Automatic host selection accepted the FG-only version'
    Check ((H238-EnsureNeuralHub $ReferencePackage $game $legacyDir) -eq $legacyDir) 'Explicit supported FG-only host rejected'
    Reject { H238-EnsureNeuralHub $ReferencePackage $game $managerDir } 'RuntimePath'
    Check ($script:observed.Count -eq 2) 'Invalid explicit path caused global setup'
    $script:registry.RuntimePath=''
    Remove-Item -LiteralPath (Join-Path $fixtureRuntime 'neuralhub_host.dll')
    Check ((H238-EnsureNeuralHub $ReferencePackage $game) -eq $fixtureRuntime) 'Existing manager repaired runtime'
    Check (($script:observed -join ',') -ceq '/S,--deploy-runtime,--deploy-runtime') 'Installed manager should skip setup'
    $script:registry.RuntimePath=''
    Remove-Item -LiteralPath (Join-Path $fixtureRuntime 'neuralhub_host.dll')
    [IO.File]::WriteAllText((Join-Path $managerDir 'neuralhub.exe'),'unrecognized vendor version')
    Reject { H238-EnsureNeuralHub $ReferencePackage $game } 'neuralhub.exe'
    Check ($script:observed.Count -eq 3) 'Foreign manager launched or replaced'
    [IO.File]::Copy($ReferenceLegacyManager,(Join-Path $managerDir 'neuralhub.exe'),$true)
    Check (-not (H238-DeployNeuralHubManager $script:registry)) 'Legacy manager selected for pre.1 deployment'
    Check ($script:observed.Count -eq 3) 'Old manager executed'
    $script:registry.InstallLocation=''
    $badPkg=Join-Path $base 'bad package'
    $extras=Join-Path $badPkg 'Ekler'
    [IO.Directory]::CreateDirectory($extras)|Out-Null
    [IO.File]::WriteAllText((Join-Path $extras 'NeuralHub_v0.10.0-pre.1.zip'),'broken')
    Reject { H238-EnsureNeuralHub $badPkg $game } 'NeuralHub_v0.10.0-pre.1.zip'
    Check ($script:observed.Count -eq 3) 'Corrupt ZIP launched a process'
    $zipName='NeuralHub_v0.10.0-pre.1.zip'
    $badZip=Join-Path $extras $zipName
    [IO.File]::Copy((Join-Path $ReferencePackage ('Ekler/'+$zipName)),$badZip,$true)
    $file=[IO.File]::OpenWrite($badZip)
    try { $file.WriteByte(0) } finally { $file.Dispose() }
    Reject { H238-EnsureNeuralHub $badPkg $game } 'SHA-256'
    Check ($script:observed.Count -eq 3) 'Same-sized modified ZIP launched a process'

    function H238-RunNeuralHubProcess([string]$Path,[string]$Argument) {
        $script:observed.Add($Argument)
        if ($Argument -ceq '/S') { $script:lastSetup=$Path }
    }
    Reject { H238-EnsureNeuralHub $ReferencePackage $game } 'without a verified runtime'
    Check (($script:observed -join ',') -ceq '/S,--deploy-runtime,--deploy-runtime,/S') 'Empty setup result retried unsafely'
    Check (-not [IO.File]::Exists($script:lastSetup)) 'Temporary setup retained after failure'
    [IO.File]::Copy($ReferenceManager,(Join-Path $managerDir 'neuralhub.exe'),$true)
    $script:registry.InstallLocation=$managerDir
    Reject { H238-EnsureNeuralHub $ReferencePackage $game } 'without the required'
    Check ($script:observed[$script:observed.Count-1] -ceq '--deploy-runtime') 'Manager result not checked'
    $script:registry.InstallLocation=''
    function H238-RunNeuralHubProcess([string]$Path,[string]$Argument) { throw 'vendor test process failed' }
    Reject { H238-EnsureNeuralHub $ReferencePackage $game } 'vendor test process failed'
    'PASS: actual original ZIP, installer, manager and host bytes with controlled process and registry boundaries'
} finally { [IO.Directory]::Delete($base,$true) }
