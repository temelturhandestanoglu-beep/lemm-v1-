param([Parameter(Mandatory=$true)] [string]$Script)
$ErrorActionPreference = 'Stop'
$errors = $tokens = $null
$tree=[System.Management.Automation.Language.Parser]::ParseFile($Script,[ref]$tokens,[ref]$errors)
if ($errors.Count) { throw ($errors -join ',') }
$raw=[IO.File]::ReadAllText($Script)
$base=[IO.Path]::GetDirectoryName($Script)
$hash=(Get-FileHash -LiteralPath (Join-Path $base 'package.json') -Algorithm SHA256).Hash.ToLowerInvariant()
if (-not $raw.Contains($hash)) { throw 'pin missing' }
$meta=Get-Content -LiteralPath (Join-Path $base 'package.json') -Encoding UTF8 -Raw | ConvertFrom-Json
foreach ($p in $meta.files.psobject.Properties) {
    $data=Get-FileHash -LiteralPath (Join-Path $base $p.Name) -Algorithm SHA256
    if ($data.Hash.ToLowerInvariant() -ne $p.Value) { throw 'content mismatch' }
}
$actions=$tree.ParamBlock.Parameters[0].Attributes[1].PositionalArguments | ForEach-Object Value
if ($actions.Count -ne 9) { throw 'wrong actions' }
$actions -join ' '
"PS parser and file hashes passed " + $hash
