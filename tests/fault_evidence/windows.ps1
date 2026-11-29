# Run with x64 MSVC cl, Python 3 and this repository. Uses only a new TEMP subtree.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('lmvd-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $tmp | Out-Null
$priorTemp=$env:TEMP; $priorTmp=$env:TMP
Push-Location $tmp
try {
    & cl /nologo /EHsc /MT /std:c++20 (Join-Path $PSScriptRoot 'native.cpp') /Fe:native.exe
    if($LASTEXITCODE){throw 'native compile failed'}
    & .\native.exe stop
    if($LASTEXITCODE){throw 'early Stop failed'}
    $env:TEMP=$tmp; $env:TMP=$tmp
    [IO.File]::WriteAllText((Join-Path $tmp 'Tani'),'')
    [IO.File]::WriteAllText((Join-Path $tmp 'Lemmylevni-Tani'),'')
    & .\native.exe unavailable
    if($LASTEXITCODE){throw 'unavailable failed'}
    Remove-Item (Join-Path $tmp 'Tani'),(Join-Path $tmp 'Lemmylevni-Tani')
    foreach($dir in @('Tani','Lemmylevni-Tani')) { New-Item -ItemType Directory $dir|Out-Null }
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    try {
        foreach($dir in @('Tani','Lemmylevni-Tani')){
            & icacls $dir /deny ("*"+$sid+':(WD)')
            if($LASTEXITCODE){throw 'fixture ACL setup failed'}
        }
        & .\native.exe denied
        if($LASTEXITCODE){throw 'real directory access denial failed'}
    } finally {
        foreach($dir in @('Tani','Lemmylevni-Tani')) { & icacls $dir /remove:d ("*"+$sid) | Out-Null }
    }
    foreach($mode in @('section-failure','init-fault','guard-fault','retention')){
        & .\native.exe $mode
        if($LASTEXITCODE){throw ("native negative mode failed: "+$mode)}
    }
    & .\native.exe normal
    if($LASTEXITCODE){throw 'direct x64 failed'}
    $pi=New-Object Diagnostics.ProcessStartInfo
    $pi.FileName=(Join-Path $tmp 'native.exe');$pi.Arguments='kill'
    $pi.UseShellExecute=$false;$pi.RedirectStandardOutput=$true
    $proc=[Diagnostics.Process]::Start($pi)
    try {
        $line=$proc.StandardOutput.ReadLineAsync()
        if(!$line.Wait(15000) -or !$line.Result){throw 'no capture ready'}
        $path=$line.Result
        $proc.Kill(); if(!$proc.WaitForExit(10000)){throw 'termination timed out'}
        & python (Join-Path $repo 'tools/read-fault-evidence.py') $path --out $tmp
        if($LASTEXITCODE){throw 'terminated native file failed to decode'}
        $report=Get-Content -Raw (Join-Path $tmp 'Rapor.json')|ConvertFrom-Json
        if($report.open.Count -ne 1 -or !$report.open[0].incomplete_update -or $report.header.pid -ne $proc.Id){throw 'no committed matching open scope'}
    } finally { if(!$proc.HasExited){$proc.Kill()};$proc.Dispose() }
    Write-Output 'PASS physical Windows x64 process termination, no explicit flush'
} finally {
    Pop-Location
    $env:TEMP=$priorTemp;$env:TMP=$priorTmp
    Remove-Item -Recurse -Force $tmp
}
