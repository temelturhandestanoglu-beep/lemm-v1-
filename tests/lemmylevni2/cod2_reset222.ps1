# Windows PowerShell, x86 MSVC environment. The application and host come from separate architectures.
# The default checks real Present/Reset with NR/FG off. Hardware runs save logs for independent NR analysis.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Package,
    [string]$Warp,
    [switch]$Hardware,
    [switch]$Counters,
    [ValidateSet('off','xefg','openfg')][string]$FG = 'off',
    [ValidateSet(0,1)][int]$Flow = 0,
    [ValidateRange(3,1200)][int]$Frames = 8,
    [ValidateRange(1,100)][int]$Rounds = 1,
    [string]$NvngxDlssg
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'cod2_reader222.ps1')
$Package = (Resolve-Path -LiteralPath $Package).ProviderPath
if (!$Hardware -and (!$Warp -or $FG -ne 'off')) { throw 'Specify -Warp, or -Hardware for NR and optional FG' }
if ($FG -eq 'openfg' -and !$NvngxDlssg) { throw 'OpenFG requires an authorized local -NvngxDlssg path' }
$testDir = Join-Path ([IO.Path]::GetTempPath()) ('cod2-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($testDir)
$timeline = if ($env:DX9_TIMELINE) { $env:DX9_TIMELINE } else { Join-Path $testDir 'timeline.jsonl' }
Write-Host "DX9 application, timings and logs at $testDir"
$client = Join-Path $testDir 'CoD2SP_s.exe'
$defines = @()
if ($Counters) { $defines += '/DDX9_TEST_COUNTERS' }
& cl @defines /nologo /std:c++20 /utf-8 /EHsc /O2 /MT /W4 (Join-Path $PSScriptRoot '../installed222/cod2_reset222.cpp') "/Fe:$client" "/Fo:$testDir\cod2.obj" /link user32.lib
if ($LASTEXITCODE -ne 0) { throw 'x86 build failed' }

function Verify-Installed([string]$Source,[string]$Destination) {
    if ((Get-FileHash -LiteralPath (Join-Path $Package $Source)).Hash -ne (Get-FileHash -LiteralPath $Destination).Hash) {
        throw "Installed file differs from ZIP: $Destination"
    }
}

function Set-Option([string]$Section,[string]$Key,[string]$Value) {
    $raw = [IO.File]::ReadAllText($ini)
    $header = '(?m)^\[' + [regex]::Escape($Section) + '\][ \t]*\r?$'
    if ($raw -notmatch $header) { $raw += [Environment]::NewLine + "[$Section]" + [Environment]::NewLine }
    $matchesFound = [regex]::Matches($raw, $header)
    if ($matchesFound.Count -ne 1) { throw "Ambiguous INI section $Section" }
    $from = $matchesFound[0].Index
    $part = $raw.Substring($from)
    $next = [regex]::Match($part.Substring(1), '(?m)^\[')
    if ($next.Success) { $part = $part.Substring(0, 1 + $next.Index) }
    $pattern = [regex]('(?im)^\s*' + [regex]::Escape($Key) + '[ \t]*=.*$')
    if ($pattern.Matches($part).Count -gt 1) { throw "Duplicate option $Section/$Key" }
    $valueLine = "$Key=$Value"
    $replacement = if ($pattern.IsMatch($part)) { $pattern.Replace($part, $valueLine) } else {
        $part + [Environment]::NewLine + $valueLine + [Environment]::NewLine
    }
    [IO.File]::WriteAllText($ini, $raw.Remove($from, $part.Length).Insert($from, $replacement))
}

foreach ($case in 'classic','ex') {
    $game = Join-Path $testDir $case
    [void][IO.Directory]::CreateDirectory($game)
    $app = Join-Path $game 'CoD2SP_s.exe'
    Copy-Item -LiteralPath $client -Destination $app
    $extra = @()
    if ($NvngxDlssg) { $extra = @('-NvngxDlssg',$NvngxDlssg) }
    & (Join-Path $Package 'KUR.bat') -OyunKlasoru $game -Exe CoD2SP_s.exe -Api d3d9 -Motor mochizuki -Sessiz @extra | Select-Object -Last 12
    if ($LASTEXITCODE -ne 0) { throw 'KUR.bat failed' }
    $hostDir = Join-Path $game 'OptiScaler64'
    Verify-Installed 'x86\d3d9.dll' (Join-Path $game 'd3d9.dll')
    Verify-Installed 'x86\OptiScalerDx9Host.exe' (Join-Path $hostDir 'OptiScalerDx9Host.exe')
    Verify-Installed 'OptiScaler.dll' (Join-Path $hostDir 'OptiScaler.dll')
    Verify-Installed 'MochizukiNrRuntime.dll' (Join-Path $hostDir 'MochizukiNrRuntime.dll')
    $dll = Join-Path $hostDir 'OptiScaler.dll'
    if ($env:DX9_VERSION -eq 'K2') {
        if ($Hardware -or !$env:DX9_CANDIDATE -or $env:GITHUB_ACTIONS -ne 'true') { throw 'K2 needs a local CI test build' }
        $digest = (Get-FileHash -LiteralPath $env:DX9_CANDIDATE).Hash
        if ($digest -eq (Get-FileHash -LiteralPath $dll).Hash) { throw 'Unchanged module' }
        Copy-Item -LiteralPath $env:DX9_CANDIDATE -Destination $dll -Force
        if ($digest -ne (Get-FileHash -LiteralPath $dll).Hash) { throw 'Incorrect module' }
    }
    Write-Host "MEASURED_MODULE_SHA256 $((Get-FileHash -LiteralPath $dll).Hash)"
    if (!$Hardware) {
        Copy-Item -LiteralPath (Join-Path $Warp 'win32\d3d10warp.dll') -Destination $game
        Copy-Item -LiteralPath (Join-Path $Warp 'x64\d3d10warp.dll') -Destination $hostDir
    }
    $ini = Join-Path $hostDir 'OptiScaler.ini'
    Set-Option 'Dx9X86' 'Enabled' 'true'
    Set-Option 'Dx9X86' 'ForceWindowed' 'true'
    Set-Option 'Dx9X86' 'SharedMemory' ($case -eq 'classic').ToString().ToLowerInvariant()
    Set-Option 'Dx9X86' 'Pipelined' ($case -eq 'ex').ToString().ToLowerInvariant()
    Set-Option 'DlssNr' 'Enabled' $Hardware.IsPresent.ToString().ToLowerInvariant()
    Set-Option 'DlssNr' 'LegacyFlowEngine' $Flow
    Set-Option 'FrameGen' 'Enabled' ($FG -ne 'off').ToString().ToLowerInvariant()
    if ($FG -ne 'off') { Set-Option 'FrameGen' 'FGOutput' $FG }
    if ($FG -eq 'xefg') { Set-Option 'XeFG' 'InterpolationCount' '1' }
    if ($FG -eq 'openfg') { Set-Option 'FrameGen' 'OpenFGMultiplier' '2' }

    $out = Join-Path $game 'result.txt'
    $err = Join-Path $game 'errors.txt'
    $proc = Start-Process -WorkingDirectory $game -FilePath $app -PassThru -ArgumentList @($case,$Frames,$Rounds) -RedirectStandardOutput $out -RedirectStandardError $err
    [void]$proc.Handle  # Keep the process handle until PS 5.1 has read the exit code.
    $child = $null
    $hostExe = Join-Path $hostDir 'OptiScalerDx9Host.exe'
    try {
        Write-Dx9Event 'client-start' @{pid=$proc.Id; frames=$Frames; rounds=$Rounds} $proc.StartTime
        $child = Get-Dx9Child $proc $hostExe
        Write-Dx9Event 'helper-start' @{pid=$child.Id; parent=$proc.Id} $child.StartTime
        $limit = [int](150000 + 1000 * $Frames * $Rounds)
        if ($Counters) {
            # Nine resets per round can dominate WARP even with few frames.
            # Retain a hard bound and stop a stalled run earlier on lack of progress.
            $limit += 9000 * $Rounds
            $clock = [Diagnostics.Stopwatch]::StartNew()
            $activity = 0
            $bytes = 0
            $counterFile = Join-Path $game 'process.csv'
            while (!$proc.WaitForExit(1000)) {
                $elapsed = $clock.ElapsedMilliseconds
                $file = [IO.FileInfo]::new($counterFile)
                if ($file.Exists -and $file.Length -gt $bytes) {
                    $bytes = $file.Length
                    $activity = $elapsed
                }
                if ($elapsed -ge $limit -or ($elapsed - $activity) -ge 120000) {
                    Write-Dx9Event 'client-timeout' @{pid=$proc.Id; elapsed_ms=$elapsed; last_progress_ms=$activity; bytes=$bytes}
                    throw "D3D9 $case counter run timeout"
                }
            }
        } elseif (!$proc.WaitForExit($limit)) {
            Write-Dx9Event 'client-timeout' @{pid=$proc.Id}
            throw "D3D9 $case test timeout"
        }
        $hostLog = Join-Path $hostDir 'dx9-host.log'
        $observed = [datetime]::UtcNow
        $readable = $false
        try {
            # Probe only. A successful open during shutdown is NOT the snapshot.
            $probe = [IO.File]::Open($hostLog,'Open','Read','ReadWrite')
            $probe.Dispose()
            $readable = $true
        } catch [IO.IOException] { $readable = $false }
        try {
            Wait-Dx9Child $child
        } finally {
            Write-Dx9Event 'client-exit' @{pid=$proc.Id; code=$proc.ExitCode} $proc.ExitTime
            Write-Dx9Event 'host-log-probe' @{readable=$readable} $observed
            if ($child.HasExited) { Write-Dx9Event 'helper-exit' @{pid=$child.Id; code=$child.ExitCode} $child.ExitTime }
        }
        if ($null -eq $proc.ExitCode -or $proc.ExitCode -ne 0) {
            Get-Content -LiteralPath $err
            throw "D3D9 $case failed with code $($proc.ExitCode)"
        }
        $remaining = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($proc.Id) AND Name='OptiScalerDx9Host.exe'" -OperationTimeoutSec 3 |
            Where-Object { $_.ExecutablePath -eq $hostExe })
        Write-Dx9Event 'residual-processes' @{clients=[int](!$proc.HasExited); helpers=$remaining.Count}
        if ($remaining.Count) { throw 'DX9 helper still running' }
        $result = @(Read-Dx9Record $out)
        $proxy = @(Read-Dx9Record (Join-Path $hostDir 'dx9-x86.log'))
        $helper = @(Read-Dx9Record $hostLog)
        if ($Counters) {
            $records = @(Read-Dx9Record (Join-Path $game 'process.csv'))
            if ($records.Count -ne 2*($Rounds+1)) { throw 'Incomplete counter file' }
            for ($i=0; $i -lt $records.Count; $i++) {
                $id = if ($i%2) { $child.Id } else { $proc.Id }
                $cycle = [int][math]::Floor($i/2)
                if ($records[$i] -notmatch "^${cycle},[1-9][0-9]*,${id},[1-9][0-9]*,[1-9][0-9]*,[1-9][0-9]*$") { throw 'Counter identity mismatch' }
                Write-Host "RAM $case $($records[$i])"
            }
            $result | Select-Object -Last 3
        } else { $result }
        $proxy | Select-Object -Last 30
        $helper | Select-Object -Last 30
        Get-Content -LiteralPath $err
        $summary = Confirm-Dx9Record $result $proxy $helper $proc.Id $child.Id $proc.ExitCode $child.ExitCode $case $Rounds $Frames ($FG -eq 'off')
        Write-Dx9Event 'last-ack' @{pid=$proc.Id; total=$summary.acks; test_frames=(9*$Rounds*$Frames)} $summary.last
        Write-Dx9Event 'client-shutdown-request' @{pid=$proc.Id} $summary.shutdown
        if ($summary.last -lt $child.StartTime.ToUniversalTime() -or $summary.shutdown -gt $proc.ExitTime.ToUniversalTime() -or
            $summary.shutdown -gt $child.ExitTime.ToUniversalTime()) { throw 'DX9 lifecycle order mismatch' }
        Write-Dx9Event 'verified' @{pid=$proc.Id; helper=$child.Id; generations=$summary.generations; present_samples=$summary.samples;
            host_trailer=$summary.trailer; frames=(9*$Rounds*$Frames)}
        if ($Hardware) { Write-Host "NR and FG need separate runtime evidence. Inspect $hostDir" }
    } finally {
        # No broad process-name cleanup. Bound even failure-path waits.
        foreach ($owned in $proc,$child) {
            if ($null -eq $owned) { continue }
            try {
                if (!$owned.HasExited) {
                    Write-Dx9Event 'test-cleanup' @{pid=$owned.Id}
                    $owned.Kill()
                    if (!$owned.WaitForExit(5000)) { throw 'DX9 test cleanup timeout' }
                }
            } finally { $owned.Dispose() }
        }
        if ($Counters -and (Test-Path -LiteralPath (Join-Path $game 'process.csv'))) {
            Copy-Item (Join-Path $game 'process.csv') (Join-Path (Split-Path -Parent $timeline) "$case.csv")
        }
    }
}
