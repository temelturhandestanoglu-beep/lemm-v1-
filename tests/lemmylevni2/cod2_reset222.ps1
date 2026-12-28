# Windows PowerShell, x86 MSVC environment. The application and host come from separate architectures.
# The default checks real Present/Reset with NR/FG off. Hardware runs save logs for independent NR analysis.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Package,
    [string]$Warp,
    [switch]$Hardware,
    [ValidateSet('off','xefg','openfg')][string]$FG = 'off',
    [ValidateSet(0,1)][int]$Flow = 0,
    [ValidateRange(3,1200)][int]$Frames = 8,
    [ValidateRange(1,100)][int]$Rounds = 1,
    [string]$NvngxDlssg
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Package = (Resolve-Path -LiteralPath $Package).ProviderPath
if (!$Hardware -and (!$Warp -or $FG -ne 'off')) { throw 'Specify -Warp, or -Hardware for NR and optional FG' }
if ($FG -eq 'openfg' -and !$NvngxDlssg) { throw 'OpenFG requires an authorized local -NvngxDlssg path' }
$testDir = Join-Path ([IO.Path]::GetTempPath()) ('cod2-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($testDir)
Write-Host "DX9 application, timings and logs at $testDir"
$client = Join-Path $testDir 'CoD2SP_s.exe'
& cl /nologo /std:c++20 /utf-8 /EHsc /O2 /MT /W4 (Join-Path $PSScriptRoot '../installed222/cod2_reset222.cpp') "/Fe:$client" "/Fo:$testDir\cod2.obj" /link user32.lib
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
    if (!$proc.WaitForExit([int](150000 + 1000 * $Frames * $Rounds))) {
        $proc.Kill()
        throw "D3D9 $case test timeout"
    }
    $proc.WaitForExit()
    Get-Content -LiteralPath $out,$err
    $proxyLog = Join-Path $hostDir 'dx9-x86.log'
    $hostLog = Join-Path $hostDir 'dx9-host.log'
    foreach ($log in $proxyLog,$hostLog) {
        if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 30 }
    }
    if ($proc.ExitCode -ne 0) { throw "D3D9 $case failed with code $($proc.ExitCode)" }
    $proxy = @(Get-Content -LiteralPath $proxyLog)
    $helper = @(Get-Content -LiteralPath $hostLog)
    if (@($helper -match "host \d+ for game $($proc.Id), OptiScaler\.dll loaded").Count -ne 1) { throw 'Wrong host identity' }
    if (@($helper -match 'frame 1 presented \(1 so far\) at interval 0, Present 00000000').Count -ne 1) { throw 'First Present failed' }
    if (($proxy + $helper) -match 'host lost|ResizeBuffers failed|: refused|device lost|no valid answer') { throw 'DX9 bridge failed' }
    $posted = @($proxy -match 'stage \d+: \d+x\d+ D3D9 format \d+ through .*: ready')
    $built = @($helper -match 'stage \d+: \d+x\d+ format 87 through ')
    if ($posted.Count -ne 9 * $Rounds -or $posted.Count -ne $built.Count) { throw 'Unexpected surface generations' }
    for ($i = 0; $i -lt $posted.Count; $i++) {
        $id = $i + 1
        if ($posted[$i] -notmatch "stage ${id}: (\d+x\d+) D3D9 format (21|22) through (.*): ready") { throw 'Proxy order' }
        $dims = $Matches[1]
        $transport = $Matches[3]
        if ($case -eq 'classic' -and $transport -ne 'shared memory') { throw 'Wrong CoD2 transport' }
        if ($built[$i] -notmatch "stage ${id}: $dims format 87 through $transport") { throw 'Unmatched host generation' }
    }
    if ($case -eq 'ex' -and !($posted -match 'a shared texture')) {
        Write-Host 'D3D9Ex used the memory fallback. No shared texture result on this adapter.'
    }
    if ($Hardware) { Write-Host "NR and FG need separate runtime evidence. Inspect $hostDir" }
}
