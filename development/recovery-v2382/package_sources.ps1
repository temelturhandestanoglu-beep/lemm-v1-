param([Parameter(Mandatory=$true)][string]$SourceRoot,
      [Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference = 'Stop'
$SourceRoot = (Resolve-Path -LiteralPath $SourceRoot).Path
$directories = @('packaging/h024/overlay/installer', 'packaging/v236', 'packaging/v238', 'packaging/v2381', 'packaging/v2382')
$rows = @()
foreach ($relative in $directories) {
    $directory = Join-Path $SourceRoot $relative
    if (-not (Test-Path -LiteralPath $directory)) { continue }
    foreach ($file in (Get-ChildItem -LiteralPath $directory -Recurse -File | Where-Object { $_.Extension -in @('.ps1', '.psm1') })) {
        $tokens = $null
        $errors = $null
        $null = [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors)
        $rows += [pscustomobject]@{
            Path = [IO.Path]::GetRelativePath($SourceRoot, $file.FullName)
            SHA256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            Passed = @($errors).Count -eq 0
            Errors = @($errors | ForEach-Object { [pscustomobject]@{ Id = $_.ErrorId; Line = $_.Extent.StartLineNumber } })
        }
    }
}
if ($rows.Count -eq 0) { throw 'No installer source scripts were checked' }
$passed = @($rows | Where-Object { -not $_.Passed }).Count -eq 0
$report = [pscustomobject]@{
    schema = 1
    passed = $passed
    scripts = $rows
    scope = 'PowerShell AST parsing of exact installer sources; package contract execution is in the CPU workflow.'
    final_installer_matrix_executed = $false
    vendor_setup_executed = $false
    physical_gpu_executed = $false
}
$parent = Split-Path -Parent $Output
$null = [IO.Directory]::CreateDirectory($parent)
[IO.File]::WriteAllText($Output, ($report | ConvertTo-Json -Depth 8) + "`n", [Text.UTF8Encoding]::new($false))
$report | Select-Object schema, passed, scope | ConvertTo-Json -Depth 3
if (-not $passed) { exit 1 }
