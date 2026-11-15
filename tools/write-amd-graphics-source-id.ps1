# Generate the AMD log identity for ordinary MSBuild/Visual Studio/CI builds.
# This identifies host and repository-vendored source, not external SDKs, build
# options, runtime/model payloads, or the DLL itself.
param(
    [Parameter(Mandatory = $true)][string]$ProjectDirectory,
    [Parameter(Mandatory = $true)][string]$OutputPath
)

$ErrorActionPreference = 'Stop'
function Get-SourceHash([string]$Path) {
    # Use .NET directly: MSBuild can inherit a PowerShell 7 PSModulePath that
    # prevents Windows PowerShell from auto-loading Get-FileHash's module.
    $stream = [System.IO.File]::OpenRead($Path)
    $hasher = [System.Security.Cryptography.SHA256]::Create()
    try {
        return [System.BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
    } finally {
        $hasher.Dispose()
        $stream.Dispose()
    }
}
$projectRoot = (Resolve-Path -LiteralPath $ProjectDirectory).Path.TrimEnd('\', '/')
$outputFile = [System.IO.Path]::GetFullPath($OutputPath)
$revision = 'unknown'
try {
    $git = Get-Command git -ErrorAction SilentlyContinue
    if ($git) {
        $candidate = & $git.Source -C $projectRoot rev-parse --short=12 HEAD 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -match '^[0-9a-f]{12,40}$') {
            $revision = $candidate.Trim()
        }
    }
} catch {
    # Source archives and machines without Git still receive a content identity.
    $revision = 'unknown'
}

# Identity contract (also used by rebuild/verify-h024-build.py): conservatively
# include every recognized source input below the host and repository-vendored
# trees. This covers direct AND transitive includes, without a fragile per-header
# allowlist. external/ remains separately pinned SDK input. Vendored binary/model
# payloads are bound by the release snapshot, not by this host-source identity.
# Keys are repository-relative, preserving case and using '/' on every platform;
# qualifying both roots prevents OptiScaler/third_party/... from aliasing a vendor.
# Hash raw file bytes, then ordinal-sort path:sha256 lines joined by LF (no final
# LF), and hash their UTF-8 bytes. Generated/intermediate files stay excluded.
$extensions = @('.c', '.cc', '.cpp', '.h', '.hpp', '.inl', '.inc', '.hlsl', '.hlsli',
                '.vcxproj', '.props', '.targets', '.rc', '.def', '.cso', '.spv')
$excluded = New-Object System.Text.RegularExpressions.Regex(
    '(^|/)(x64|Win32|obj|Release|Debug|ReleaseDebug|\.vs|\.git|\.superpowers|__pycache__|\.pytest_cache)(/|$)',
    ([System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor
     [System.Text.RegularExpressions.RegexOptions]::CultureInvariant))
$repositoryRoot = [System.IO.Directory]::GetParent($projectRoot).FullName
$roots = @(
    @{ Path = $projectRoot; Prefix = 'OptiScaler/' },
    @{ Path = (Join-Path $repositoryRoot 'third_party'); Prefix = 'third_party/' }
)
$manifest = New-Object 'System.Collections.Generic.List[string]'
foreach ($root in $roots) {
    if (-not (Test-Path -LiteralPath $root.Path)) { continue }
    $rootItem = Get-Item -LiteralPath $root.Path -Force
    if ($rootItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
        throw ('Source link/reparse point is not supported: ' + $rootItem.FullName)
    }
    if (-not $rootItem.PSIsContainer) { throw ('Source root is not a directory: ' + $root.Path) }
    $pending = New-Object 'System.Collections.Generic.Stack[string]'
    $pending.Push($root.Path)
    while ($pending.Count -gt 0) {
        foreach ($item in Get-ChildItem -LiteralPath $pending.Pop() -Force) {
            $relative = $item.FullName.Substring($root.Path.Length + 1).Replace('\', '/')
            if ($excluded.IsMatch($relative)) { continue }
            # Do not silently omit a linked subtree or hash bytes outside the
            # snapshotted roots. This also rejects Windows directory junctions.
            if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
                throw ('Source link/reparse point is not supported: ' + $item.FullName)
            }
            if ($item.PSIsContainer) {
                $pending.Push($item.FullName)
            } elseif ($item.Extension.ToLowerInvariant() -in $extensions -and
                      -not $item.Name.ToLowerInvariant().StartsWith('resource_build_') -and
                      $item.FullName -ne $outputFile) {
                $manifest.Add($root.Prefix + $relative + ':' + (Get-SourceHash $item.FullName))
            }
        }
    }
}
$scriptHash = Get-SourceHash $PSCommandPath
$manifest.Add('tools/write-amd-graphics-source-id.ps1:' + $scriptHash)
$manifest.Sort([System.StringComparer]::Ordinal)
$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes([string]::Join("`n", $manifest))
    $contentHash = [System.BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
} finally {
    $sha.Dispose()
}

$sourceId = $revision + '+host-src-' + $contentHash
$header = "// Generated by tools/write-amd-graphics-source-id.ps1; do not edit.`r`n" +
          "#pragma once`r`n#ifndef AMD_GRAPHICS_SOURCE_ID`r`n" +
          '#define AMD_GRAPHICS_SOURCE_ID "' + $sourceId + "`"`r`n#endif`r`n"
# Preserve the timestamp when content is identical, so incremental builds do not
# compile AmdPreSr.cpp again just because the identity target ran.
if (-not (Test-Path -LiteralPath $outputFile) -or
    [System.IO.File]::ReadAllText($outputFile) -ne $header) {
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($outputFile)) | Out-Null
    [System.IO.File]::WriteAllText($outputFile, $header, [System.Text.Encoding]::ASCII)
}
Write-Output ('AMD graphics source: ' + $sourceId)
