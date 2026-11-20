[CmdletBinding()]
param([string]$RootDir,[string]$EvidenceDir)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$false
$PSStyle.OutputRendering='PlainText'
$root=$RootDir
$OutDir=$EvidenceDir
if(Test-Path -LiteralPath $OutDir){throw 'fresh output required'}
[IO.Directory]::CreateDirectory($OutDir) | Out-Null
$utf8=[Text.UTF8Encoding]::new($false)
function Write-Text([string]$Path,[string]$Content){[IO.File]::WriteAllText($Path,$Content,$utf8)}
function Write-Json([string]$Path,$Value){Write-Text $Path ($Value | ConvertTo-Json -Depth 30)}
$summary=[ordered]@{source_hashes_verified=$false; native_windows_executed=$false}
function Invoke-GitDiagnostic([string[]]$Arguments) {
    $output = @(& git -C $root @Arguments 2>&1)
    $code = $LASTEXITCODE
    return [ordered]@{ arguments = $Arguments; exit_code = $code; output = (($output | ForEach-Object { $_.ToString() }) -join "`n") }
}
try {
    $sourceManifestPath = Join-Path $root 'source-manifest.json'
    $sourceManifest = Get-Content -LiteralPath $sourceManifestPath -Raw | ConvertFrom-Json
    if ($sourceManifest.source_commit -notmatch '^[0-9a-f]{40}$' -or $sourceManifest.source_tree -notmatch '^[0-9a-f]{40}$') {
        throw 'A frozen source commit and tree are required.'
    }
    $summary['source_commit'] = $sourceManifest.source_commit
    $summary['source_tree'] = $sourceManifest.source_tree
    $checkoutDiagnostics = [ordered]@{
        core_autocrlf = Invoke-GitDiagnostic -Arguments @('config', '--show-origin', '--get', 'core.autocrlf')
        core_eol = Invoke-GitDiagnostic -Arguments @('config', '--show-origin', '--get', 'core.eol')
        files = @()
    }
    $checkoutDiagnosticsPath = Join-Path $OutDir 'checkout-source-diagnostics.json'
    Write-Json $checkoutDiagnosticsPath $checkoutDiagnostics
    $verified = @()
    foreach ($file in @($sourceManifest.source_files) + @($sourceManifest.harness_files)) {
        if ($file.package_path -match '(^|[/\\])\.\.([/\\]|$)' -or [IO.Path]::IsPathRooted($file.package_path)) { throw 'Manifest path escaped source package.' }
        $path = Join-Path $root $file.package_path
        $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        $actualBytes = (Get-Item -LiteralPath $path).Length
        $raw = [IO.File]::ReadAllBytes($path)
        $lf = 0; $crlf = 0
        for ($i = 0; $i -lt $raw.Length; $i++) {
            if ($raw[$i] -eq 10) { $lf++; if ($i -gt 0 -and $raw[$i - 1] -eq 13) { $crlf++ } }
        }
        $repoPath = 'ci/storage-roots-native/' + $file.package_path.Replace('\', '/')
        $checkoutDiagnostics.files += [ordered]@{
            path = $file.package_path
            expected_sha256 = $file.sha256; actual_sha256 = $actual
            expected_bytes = $file.bytes; actual_bytes = $actualBytes
            lf_count = $lf; crlf_count = $crlf
            committed_blob = Invoke-GitDiagnostic -Arguments @('rev-parse', '--verify', ('HEAD:' + $repoPath))
            raw_worktree_blob = Invoke-GitDiagnostic -Arguments @('hash-object', '--no-filters', '--', $path)
            git_eol = Invoke-GitDiagnostic -Arguments @('ls-files', '--eol', '--', $path)
            attributes = Invoke-GitDiagnostic -Arguments @('check-attr', 'text', 'eol', 'filter', 'working-tree-encoding', '--', $path)
        }
        Write-Json $checkoutDiagnosticsPath $checkoutDiagnostics
        if ($actual -ne $file.sha256 -or $actualBytes -ne $file.bytes) {
            throw "Pinned input differs: $($file.package_path); expected bytes=$($file.bytes) sha256=$($file.sha256); actual bytes=$actualBytes sha256=$actual"
        }
        $verified += [ordered]@{ path = $file.package_path; sha256 = $actual; bytes = $file.bytes }
    }
    if (@($sourceManifest.source_files).Count -ne 1 -or $sourceManifest.source_files[0].source_path -ne 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h') {
        throw 'This probe accepts exactly the unchanged Mochi storage helper header.'
    }
    $summary.source_hashes_verified = $true
    Copy-Item -LiteralPath $sourceManifestPath -Destination (Join-Path $OutDir 'source-manifest.json')
    Write-Json (Join-Path $OutDir 'verified-source-files.json') $verified

Write-Json (Join-Path $OutDir 'verification-result.json') ([ordered]@{pass=$true;source_hashes_verified=$summary.source_hashes_verified;native_windows_executed=$false})
exit 0
} catch {
Write-Json (Join-Path $OutDir 'verification-result.json') ([ordered]@{pass=$false;source_hashes_verified=$summary.source_hashes_verified;native_windows_executed=$false;error=$_.Exception.Message})
exit 17
}
