# Upgrades from the withdrawn releases. Their installers live only in temporary copies (tools/installer_artifact.py).
# A copy that no longer exists leaves its test NOT RUN: said in the log, as a warning and in the run's summary, never counted
# as a pass. Every other failure stops the job. The upgrades from 2.1.20 use its permanent release and always run elsewhere.
param([Parameter(Mandatory=$true)][string]$Package, [Parameter(Mandatory=$true)][string]$Work)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath

function Report([string]$line) {
    Write-Host $line
    if ($env:GITHUB_STEP_SUMMARY) { [IO.File]::AppendAllText($env:GITHUB_STEP_SUMMARY, "- $line`n", [Text.UTF8Encoding]::new($false)) }
}
function Run([string]$script, [hashtable]$with) {
    $list = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot $script))
    foreach ($key in $with.Keys) { $list += "-$key", $with[$key] }
    & powershell.exe @list | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$script failed with $LASTEXITCODE" }
}

$ran = 0
foreach ($version in '2.1.19', '2.1.21', '2.1.22') {
    $zip = Join-Path $Work "gecmis$version.zip"
    & python -X utf8 -IB (Join-Path $root 'tools/installer_artifact.py') $version $zip | Out-Host
    $code = $LASTEXITCODE
    if ($code -eq 3) {
        Write-Host "::warning::$version yükseltme sınavı ÇALIŞTIRILAMADI: kurulum dosyasının geçici kopyası artık yok"
        Report "ÇALIŞTIRILAMADI: $version yükseltme sınavı. Kurulum dosyasının geçici kopyası artık yok."
        continue
    }
    if ($code -ne 0) { throw "$version installer could not be verified ($code)" }
    if ($version -eq '2.1.19') {
        # Its install record predates architecture and proxy_sha256. No later release writes such a record.
        $old = Join-Path $Work 'gecmis219'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $old)
        Run 'upgrade219_220.ps1' @{ OldRoot = $old; NewRoot = $Package }
        Remove-Item -LiteralPath $old -Recurse -Force
    } else {
        Run 'upgrade220_221.ps1' @{ PreviousZip = $zip; From = $version; Package = $Package }
        if ($version -eq '2.1.22') { Run 'upgrade222.ps1' @{ PreviousZip = $zip; From = $version; NewRoot = $Package } }
    }
    Remove-Item -LiteralPath $zip -Force
    $ran++
    Report "GEÇTİ: $version kurulumundan yükseltme ve kaldırma (x86 ve x64, Windows PowerShell 5.1)."
}
Write-Host "HISTORICAL $ran of 3 ran"
