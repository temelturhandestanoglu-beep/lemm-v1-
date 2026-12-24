# Run the real packaging entry point in the Windows build, BEFORE making the good ZIP.
# Corrupt a single staged input. Restore the original export even if the test fails.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$source = Join-Path $root 'exports/mochizuki-runtime/dlssnr-amd/shaders/renodx/renodx_il_sade.spv'
$good = [IO.File]::ReadAllBytes($source)
$bad = $good.Clone()
$bad[-1] = $bad[-1] -bxor 1
$out = 'dist/test-' + [guid]::NewGuid().ToString('N')
$dest = Join-Path $root $out
try {
    [IO.File]::WriteAllBytes($source, $bad)
    $rejected = $false
    try {
        & (Join-Path $root 'tools/PACKAGE_RELEASE.ps1') -Version '2.1.18-lemmylevni' -Name 'broken' -OutDir $out
    } catch {
        if ($_.Exception.Message -ne '2.1.18-lemmylevni RenoDX shader verification failed') { throw }
        $rejected = $true
    }
    if (-not $rejected -or (Test-Path -LiteralPath (Join-Path $dest 'broken.zip'))) {
        throw 'PACKAGE_RELEASE.ps1 accepted a damaged Sade shader'
    }
} finally {
    [IO.File]::WriteAllBytes($source, $good)
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
}
Write-Host 'PASS 2.1.18 PACKAGE_RELEASE.ps1 rejected a one-bit Sade mutation before writing a ZIP'
exit 0
