# For the ephemeral WARP install only. No production INI or default is changed.
param([Parameter(Mandatory=$true)][string]$Ini)
$ErrorActionPreference = 'Stop'
$path = [IO.Path]::GetFullPath($Ini)
if ($env:GITHUB_ACTIONS -ne 'true' -or $path -ne [IO.Path]::GetFullPath("$env:RUNNER_TEMP\oyun\OptiScaler.ini")) {
    throw 'Expected an isolated WARP client'
}
$keys = [ordered]@{
    Enabled='true'
    NrBackend='mochizuki'
    RunBeforeSR='true'
    PresentWithoutUpscaler='true'
    MochizukiAco='true'
    MochizukiOriginalModel='true'
    MochizukiInt4='true'
    MochizukiOptimizedLayers='0'
    MochizukiExperimental='false'
    MochizukiApplyModel='true'
    MochizukiRenoPassesMode='1'
    MochizukiRenoFastVariant='0'
    MochizukiRenoFastUseExtrapolation='false'
    MochizukiRenoFastStrength='2.00'
    LemmyGuardHalo='true'
}
$before = [IO.File]::ReadAllLines($path)
$section = ''
$count = 0
$foundFG = 0
$after = foreach ($line in $before) {
    if ($line -match '^\s*\[([^\]]+)\]') {
        $section=$Matches[1]
        if ($section -eq 'DlssNr') {
            ++$count
            $line
            foreach ($k in $keys.Keys) {
                "$k=$($keys[$k])"
                Write-Host "REQUESTED $k=$($keys[$k])"
            }
            continue
        }
    }
    if ($section -eq 'DlssNr' -and $line -match '^\s*(\w+)\s*=' -and $keys.Contains($Matches[1])) { continue }
    if ($section -eq 'FrameGen' -and $line -match '^\s*Enabled\s*=') {
        ++$foundFG
        'Enabled=false'
        continue
    }
    $line
}
if ($count -ne 1 -or $foundFG -ne 1) { throw 'Incorrect section or FG key count' }
[IO.File]::WriteAllLines($path,[string[]]$after,[Text.UTF8Encoding]::new($false))
$section = ''
$saved = foreach ($line in [IO.File]::ReadAllLines($path)) {
    if ($line -match '^\s*\[([^\]]+)\]') { $section=$Matches[1] }
    if ($section -eq 'DlssNr') { $line }
}
foreach ($k in $keys.Keys) {
    $matchesSaved = @($saved | Where-Object { $_ -match ("^\s*" + [regex]::Escape($k) + "\s*=") })
    if ($matchesSaved.Count -ne 1 -or $matchesSaved[0] -cne "$k=$($keys[$k])") { throw "Unverified setting $k" }
}
Write-Host "TEST_INI_SHA256 $((Get-FileHash $path).Hash)"
