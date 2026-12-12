param([Parameter(Mandatory=$true)][string]$Package)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
function Digest($p) { return (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash }
function Require($ok, $what) { if (-not $ok) { throw "H1 failed $what" } }
function Run-H1($dir, [switch]$Undo, [switch]$Reject, [switch]$Fresh) {
    $argv = @('-Sessiz', '-OyunKlasoru', $dir)
    if ($Undo) { $argv += '-GeriAl' }
    if ($Fresh) { $argv += @('-Exe','game.exe','-Api','d3d9') }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Package\Hareket.ps1" @argv
    Require (($LASTEXITCODE -ne 0) -eq [bool]$Reject) "switch rc=$LASTEXITCODE"
}
function Snapshot($dir) {
    $values = Get-ChildItem -LiteralPath $dir -Recurse -File |
        Where-Object { $_.FullName -ine "$dir\OptiScaler64\OptiScaler.dll" } |
        Sort-Object FullName | ForEach-Object { $_.FullName + ' ' + (Digest $_.FullName) }
    return ($values -join '|')
}
$base = Join-Path $env:RUNNER_TEMP 'Hareket deneme'
New-Item -Path $base -ItemType Directory | Out-Null
foreach ($variant in 'normal','e4') {
    $install = if ($variant -eq 'e4') { 'XeFG-E4.ps1' } else { 'Kur.ps1' }
    $dll = if ($variant -eq 'e4') { 'H1-E4' } else { 'H1' }
    foreach ($api in 'd3d9','dxgi','opengl32') {
        $dir = "$base\$variant-$api"
        New-Item -Path $dir -ItemType Directory | Out-Null
        Copy-Item "$Package\x86\dxgi.dll" "$dir\game.exe"
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Package\$install" -OyunKlasoru $dir -Api $api -Exe game.exe -Motor koru -Sessiz
        Require ($LASTEXITCODE -eq 0) "base $variant $api"
        $core = "$dir\OptiScaler64\OptiScaler.dll"
        $ini = "$dir\OptiScaler64\OptiScaler.ini"
        Add-Content -LiteralPath $ini -Value "`r`n; preserve H1 $variant $api"
        $original = Digest $core
        $all = Snapshot $dir
        Run-H1 $dir
        Require ((Digest $core) -eq (Digest "$Package\$dll\OptiScaler.dll")) 'correct core selected'
        Run-H1 $dir
        Require ((Snapshot $dir) -ceq $all) 'only core changed'
        Run-H1 $dir -Undo
        Run-H1 $dir -Undo
        Require ((Digest $core) -eq $original -and (Snapshot $dir) -ceq $all) 'bit exact rollback'
        if ($api -eq 'd3d9') {
            $lock = [IO.File]::Open($core,'Open','Read','Read')
            try { Run-H1 $dir -Reject } finally { $lock.Dispose() }
            Require ((Digest $core) -eq $original -and (Snapshot $dir) -ceq $all) 'locked file refusal'
            [IO.File]::WriteAllBytes($core, [byte[]](1,2,3))
            $unknown = Digest $core
            Run-H1 $dir -Reject
            Require ((Digest $core) -eq $unknown) 'foreign core refusal'
        }
        Write-Host "PASS H1 $variant $api upgrade, repeat, unchanged INI and rollback"
        Remove-Item -LiteralPath $dir -Recurse -Force
    }
}
$dir = "$base\fresh"
New-Item -Path $dir -ItemType Directory | Out-Null
Copy-Item "$Package\OptiScaler.dll" "$dir\game.exe"
Run-H1 $dir -Fresh -Reject
Require (-not (Test-Path "$dir\OptiScaler64")) 'x64 refusal'
Copy-Item "$Package\x86\dxgi.dll" "$dir\game.exe" -Force
Run-H1 $dir -Fresh
Require ((Digest "$dir\OptiScaler64\OptiScaler.dll") -eq (Digest "$Package\H1\OptiScaler.dll")) 'fresh 32-bit'
Run-H1 $dir -Undo
Require ((Digest "$dir\OptiScaler64\OptiScaler.dll") -eq (Digest "$Package\OptiScaler.dll")) 'fresh rollback'
Copy-Item "$Package\XeFG-E4\d3d9.dll" "$dir\d3d9.dll" -Force
$before = Snapshot $dir
Run-H1 $dir -Reject
Require ((Snapshot $dir) -ceq $before) 'mixed proxy refusal'
Require ((Digest "$dir\OptiScaler64\OptiScaler.dll") -eq (Digest "$Package\OptiScaler.dll")) 'unchanged core'
Write-Host 'PASS H1 fresh, x64 refusal, locked and foreign DLLs, mixed proxy refusal'
