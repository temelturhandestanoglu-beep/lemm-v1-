$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$m = Get-Content -Raw manifest.json | ConvertFrom-Json
foreach($entry in $m.inputs) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $entry.path).Hash.ToLowerInvariant() -ne $entry.sha256) { throw "Input hash mismatch $($entry.path)" }
}
& cl /nologo /EHsc /std:c++20 /IOptiScaler /IOptiScaler/include depth_warp.cpp OptiScaler/library/detours/detours.lib d3d12.lib dxgi.lib d3dcompiler.lib /Fe:depth_warp.exe > build.log 2>&1
if ($LASTEXITCODE -ne 0) { Get-Content build.log; exit 1 }
$results = @()
foreach ($case in 'd16','d24s8','d32','d32s8','lifecycle','conditions','unknown-miss','ownership','guide-overlap','signal-faults') {
    $process=Start-Process -FilePath "$PWD/depth_warp.exe" -ArgumentList $case -PassThru -NoNewWindow -RedirectStandardOutput "$PWD/$case.out" -RedirectStandardError "$PWD/$case.err"
    if (!$process.WaitForExit(90000)) { $process.Kill(); throw "Timeout $case" }
    $process.WaitForExit()
    $out=Get-Content -Raw "$case.out"
    Get-Content "$case.out"
    Get-Content "$case.err"
    $passed=($process.ExitCode -eq 0 -and $out -match "(?m)^PASS $case\r?$" -and $out -match "(?m)^debug-errors=0\r?$")
    $results += [pscustomobject]@{case=$case; exit=$process.ExitCode; passed=$passed; output=$out}
}
$results | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 results.json
if (($results | Where-Object {!$_.passed}).Count) { exit 1 }
& python verify_native.py --root "$PWD"
if ($LASTEXITCODE -ne 0) { exit 1 }
if (Test-Path native_hooks.cpp) {
    & "$PSScriptRoot/run_hooks.ps1"
    if ($LASTEXITCODE -ne 0) { exit 1 }
}
