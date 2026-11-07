[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$PresentMonSource,
    [Parameter(Mandatory = $true)][string]$BuildDirectory,
    [string]$Generator = 'Visual Studio 17 2022',
    [ValidateSet('x64', 'Win32')][string]$Architecture = 'x64',
    [ValidateSet('Release', 'Debug')][string]$Configuration = 'Release',
    [string]$OutputDirectory = '',
    [string[]]$ExtraCMakeArgs = @()
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$observerSource = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$presentMonRoot = (Resolve-Path -LiteralPath $PresentMonSource).Path
$observerBuild = [System.IO.Path]::GetFullPath($BuildDirectory)
$lock = Get-Content -LiteralPath (Join-Path $observerSource 'upstream.lock.json') -Raw | ConvertFrom-Json
$revision = (& git -C $presentMonRoot rev-parse HEAD | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $revision -ne $lock.commit) {
    throw "PresentMon checkout sabitlenmiş commit ile eşleşmiyor: $($lock.commit)"
}
$configure = @('-S', $presentMonRoot, '-B', $observerBuild, '-G', $Generator, '-A', $Architecture,
    '-DPMON_BUILD_SCOPE=CONSOLE', '-DPMON_BUILD_TESTS=OFF',
    "-DCMAKE_PROJECT_PresentMon_INCLUDE=$(Join-Path $observerSource 'Attach.cmake')")
& cmake @configure @ExtraCMakeArgs
if ($LASTEXITCODE -ne 0) { throw 'Gözlemci yapılandırılamadı; CMake bağımlılık ve araç zinciri tanısını inceleyin.' }
& cmake --build $observerBuild --config $Configuration --target LemmylevniPresentationObserver
if ($LASTEXITCODE -ne 0) { throw 'Gözlemci derlemesi başarısız oldu; çalıştırılabilir dosya hazır sayılmadı.' }
$binaryDirectory = Join-Path $observerBuild "lemmylevni-observer/bin/$Configuration"
$binary = Join-Path $binaryDirectory 'LemmylevniPresentationObserver.exe'
if (-not (Test-Path -LiteralPath $binary -PathType Leaf)) { throw 'Derleme çıktısı bulunamadı.' }
$provenance = [ordered]@{
    presentmon_repository = $lock.repository
    presentmon_commit = $revision
    protocol_version = $lock.protocol_version
    architecture = $Architecture
    configuration = $Configuration
    generator = $Generator
    binary_sha256 = (Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash.ToLowerInvariant()
    windows_build_completed = $true
    live_etw_gpu_validated = $false
}
$provenance | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $binaryDirectory 'observer-build.json') -Encoding utf8
if ($OutputDirectory) {
    $packageDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
    New-Item -ItemType Directory -Path $packageDirectory -Force | Out-Null
    foreach ($name in @('LemmylevniPresentationObserver.exe', 'PresentMon-LICENSE.txt', 'observer-build.json')) {
        Copy-Item -LiteralPath (Join-Path $binaryDirectory $name) -Destination (Join-Path $packageDirectory $name) -Force
    }
    Write-Output "Gözlemci çıktıları: $packageDirectory"
} else {
    Write-Output "Gözlemci çıktıları: $binaryDirectory"
}
